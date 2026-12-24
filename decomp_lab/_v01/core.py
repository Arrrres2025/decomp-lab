"""Small public method interface. No model client or evaluation data passes to a flow."""
from __future__ import annotations

import ast
import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from typing import Any


def canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def identifier(value: str) -> str:
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,79}", value):
        raise ValueError(f"Invalid identifier {value!r}")
    return value


@dataclass(frozen=True)
class Stage:
    label: str
    instruction: str
    output: str
    tool: dict | None = None
    detail: dict[str, str] | None = None


@dataclass(frozen=True)
class Step:
    role: str
    history: tuple[tuple[str, str], ...] = ()
    question: str | None = None
    design: str | None = None
    plan_first: bool = False


@dataclass(frozen=True)
class Method:
    id: str
    name: str
    version: str
    family: str
    summary: str
    mechanism: dict[str, str]
    graph: tuple[str, ...]
    sources: tuple[str, ...]
    changes: str
    flow: Callable
    stages: dict[str, Stage] = field(default_factory=dict)
    extras: dict[str, str] = field(default_factory=dict)

    def __post_init__(self):
        identifier(self.id)
        if set(self.mechanism) != {"规划", "委派", "信息传递", "停止", "组合"}:
            raise ValueError("Describe all five mechanism dimensions")
        if set(self.stages) & {"answer", "deliver", "run"}:
            raise ValueError("Shared stages cannot be overridden")
        if not self.version or not callable(self.flow):
            raise ValueError("Each method needs a version and a flow")
        for role in self.stages:
            identifier(role)

    def manifest(self):
        data = asdict(self)
        del data["flow"]
        return data


@dataclass(frozen=True)
class Policy:
    """Policy is owned by the comparison, never by an individual method."""
    max_tokens: int = 4096
    max_delegations: int = 15
    max_build_calls: int = 32

    def __post_init__(self):
        for val in (self.max_tokens, self.max_delegations, self.max_build_calls):
            if type(val) is not int or val < 1:
                raise ValueError("Positive integer budgets required")

    def options(self):
        return dict(model="qwen4", reasoning_effort="none", temperature=0.0, top_p=1.0,
                    n=1, stream=False, max_tokens=self.max_tokens)

    def manifest(self):
        return dict(**self.options(), max_delegations=self.max_delegations,
                    max_build_calls=self.max_build_calls, few_shot=0, extra_strategy="",
                    working_notes="optional", test_feedback=False, search=False,
                    retries=0, post_score_regeneration=False, submission="notes-and-solution-v2")


def function_node(source: str):
    tree = ast.parse(source)
    if len(tree.body) != 1 or type(tree.body[0]) is not ast.FunctionDef:
        raise ValueError("Expected one Python function")
    fn = tree.body[0]
    if fn.decorator_list:
        raise ValueError("Decorators are not allowed")
    return fn


@dataclass(frozen=True)
class Task:
    id: str
    title: str
    kind: str
    public: dict

    def __post_init__(self):
        identifier(self.id)
        fields = {"task_description", "expected_output"}
        if self.kind == "text":
            fields.add("inputs")
        elif self.kind == "python":
            fields.update(("function_header", "module_preamble"))
        else:
            raise ValueError("Expected text or python")
        if fields != set(self.public):
            raise ValueError(f"Only public fields permitted: {sorted(fields)}")
        for name, val in self.public.items():
            if name == "inputs":
                if not isinstance(val, dict) or len(val) != 1 or not all(
                    isinstance(k, str) and k.isidentifier() and isinstance(v, str) and v.strip()
                    for k, v in val.items()
                ):
                    raise ValueError("One named textual input required")
            elif not isinstance(val, str) or (not val.strip() and name != "module_preamble"):
                raise ValueError(f"Invalid {name}")
        if self.kind == "python":
            fn = function_node(self.public["function_header"] + "\n    pass")
            if len(fn.body) != 1 or type(fn.body[0]) is not ast.Pass:
                raise ValueError("Invalid Python header")

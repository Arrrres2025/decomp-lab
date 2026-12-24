"""Deterministic request rendering and the common submission boundary."""
from __future__ import annotations

import ast
import json
import re
from copy import deepcopy
from pathlib import Path

from .core import Method, Policy, Step, Task, function_node, sha

PROMPTS = {p.stem: p.read_text(encoding="utf-8").strip()
           for p in sorted(Path(__file__).with_name("prompts").glob("*.txt"))}


def render(task: Task, method: Method, step: Step, policy: Policy) -> dict:
    data = deepcopy(task.public)
    kind = task.kind
    history = [dict(question=q, answer=a) for q, a in step.history]
    blocks, options = [], policy.options()

    def add(name, text, scope="shared"):
        if not text.strip():
            raise ValueError("Empty prompt block")
        blocks.append(dict(name=name, scope=scope, text=text))

    if step.role == "deliver":
        label = "整体交付"
        add("求解职责", PROMPTS["deliver"])
        add("任务适配", PROMPTS[kind + ".task"])
        if step.plan_first:
            add("先规划再执行", method.extras["plan"], "method")
            label = "规划并交付"
        if step.design is not None:
            data.update(mlr_graph=step.design, mlr_instruction=method.extras[kind])
        if history:
            data.update(history=history, history_instruction=PROMPTS["history"])
        add("工作草稿与提交分界", PROMPTS["submission"])
        add("交付要求", PROMPTS[kind + ".delivery"])
    elif step.role == "answer":
        label = "求解子问题"
        add("子问题求解职责", PROMPTS["answer"])
        add("任务适配", PROMPTS[kind + ".intermediate"])
        add("回复要求", PROMPTS["answer_output"])
        data.update(history=history, current_subproblem=step.question)
    else:
        stage = method.stages[step.role]
        label = stage.label
        add("方法职责", stage.instruction, "method")
        add("任务适配", PROMPTS[kind + ".intermediate"])
        if stage.detail:
            add("中间产物表示", stage.detail[kind], "method")
        add("方法要求与格式", stage.output, "method")
        if stage.tool:
            options.update(tools=[deepcopy(stage.tool)], tool_choice="required")
        if step.role == "route" or history:
            data["history"] = history
    system = "\n\n".join(block["text"] for block in blocks)
    user = json.dumps(data, ensure_ascii=False, indent=2)
    options["messages"] = [dict(role="system", content=system), dict(role="user", content=user)]
    return dict(role=step.role, label=label, phase="build", blocks=blocks, request=options,
                method_fields=[k for k in data if k not in task.public])


def runtime_request(prompt: str, text: str, policy: Policy):
    messages = [dict(role="system", content=prompt), dict(role="user", content=text)]
    return dict(role="run", label="冻结后答题", phase="run", method_fields=[],
                blocks=[dict(name="封存提示词", scope="method", text=prompt)],
                request=dict(policy.options(), messages=messages))


def _unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return dict(pairs)


def decode(response: dict, tool: dict | None):
    """Validate the small object/array/string subset used by registered planners."""
    choice, = response["choices"]
    msg, reason = choice["message"], choice["finish_reason"]
    if reason not in ("stop", "tool_calls") or msg.get("refusal"):
        raise ValueError(f"Incomplete response ({reason})")
    actions = msg.get("tool_calls") or []
    if tool is None:
        value = msg.get("content")
        if actions or reason != "stop" or not isinstance(value, str) or not value.strip():
            raise ValueError("Expected a nonempty text response")
        return value
    if len(actions) != 1 or actions[0]["type"] != "function":
        raise ValueError("Expected one routing decision")
    fn, schema = actions[0]["function"], tool["function"]
    if fn["name"] != schema["name"]:
        raise ValueError("Unexpected planner tool")
    obj = json.loads(fn["arguments"], object_pairs_hook=_unique)
    params = schema["parameters"]
    if not isinstance(obj, dict) or set(obj) != set(params["required"]):
        raise ValueError("Unexpected planner fields")
    for name, val in obj.items():
        rule = params["properties"][name]
        if rule["type"] == "array":
            if (not isinstance(val, list) or not val
                    or not all(isinstance(v, str) and v.strip() for v in val)):
                raise ValueError("Expected nonempty question list")
        elif rule["type"] != "string" or not isinstance(val, str) or val not in rule.get("enum", [val]):
            raise ValueError("Invalid planner action")
    return obj


def package(task: Task, raw: str):
    """Identical parser for every method. Do not run or repair generated code."""
    markers = list(re.finditer(r"(?m)^[ \t]*\[Solution\]", raw))
    if len(markers) != 1:
        raise ValueError("Expected one [Solution] boundary")
    marker, = markers
    draft = raw[:marker.start()].strip().removeprefix("[Working Notes]").strip()
    output = raw[marker.end():].strip()
    if not output:
        raise ValueError("Empty submission")
    if task.kind == "python":
        fence = re.fullmatch(r"```(?:python|py)?[ \t]*\r?\n(.*?)\r?\n```", output, re.I | re.S)
        if fence:
            output = fence[1].strip()
        pre = task.public["module_preamble"]
        if pre and output.startswith(pre):
            output = output[len(pre):].lstrip()
        required = function_node(task.public["function_header"] + "\n    pass")
        fn = function_node(output)
        fn.body = [ast.Pass()]
        if ast.dump(fn) != ast.dump(required):
            raise ValueError("Entry signature differs from the public specification")
        output = (pre.rstrip() + "\n\n" if pre.strip() else "") + output
        compile(output, "<submission>", "exec", dont_inherit=True)
    return dict(artifact=output, seal=sha(output), has_notes=bool(draft))

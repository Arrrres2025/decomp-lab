"""Controlled local implementations. Flows select steps, the interpreter owns data.

One graph per artifact. Only the entry and the graph planner see the public
task. Implementations and test feedback never enter the next build request.
"""
from __future__ import annotations

import json
import keyword
import re
from dataclasses import dataclass, replace

from .core import Method, Policy, Step, Task, canonical, sha
from .engine import ContractError
from .modular_python import Functions, header_name
from .protocol import PROMPTS, _unique, parse_python_submission, python_body, split_submission


@dataclass(frozen=True)
class Spec:
    name: str
    description: str
    header: str = ""
    requires: tuple[str, ...] = ()
    sites: tuple[str, ...] = ()

    def interface(self):
        obj = {"description": self.description}
        if self.header:
            obj["header"] = self.header
        return obj


def _name(value):
    if (not isinstance(value, str) or not value.isidentifier() or not value.isascii()
            or keyword.iskeyword(value) or value.startswith("__") or value == "original_input"):
        raise ValueError("Invalid module name")
    return value


def _string(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Expected nonempty module definition")
    return value


def _fields(value, fields):
    if not isinstance(value, dict) or set(value) != set(fields):
        raise ValueError(f"Expected exactly these module fields: {', '.join(sorted(fields))}")
    return value


def _deps(value):
    if not isinstance(value, list):
        raise ValueError("Expected an ordered dependency list")
    names = tuple(map(_name, value))
    if len(names) != len(set(names)):
        raise ValueError("Duplicate dependency")
    return names


def _object(text, format_policy):
    fence = re.fullmatch(r"```(?:json)?[ \t]*\r?\n(.*?)\r?\n```", text, re.I | re.S)
    wrapped = format_policy == "compatible" and fence is not None
    data = json.loads(fence[1] if wrapped else text, object_pairs_hook=_unique)
    return data, "single_fence" if wrapped else "raw", not wrapped


def _order(edges, entry, policy=None):
    """Postorder and longest path on an acyclic graph, including shared children."""
    if policy and len(edges) - 1 > policy.max_delegations:
        raise ValueError("delegation_limit")
    active, heights = set(), {}

    def visit(node):
        if node in active:
            raise ValueError("Module dependency cycle")
        if node not in edges:
            raise ValueError("Undeclared module")
        if node not in heights:
            active.add(node)
            heights[node] = max((1 + visit(child) for child in edges[node]), default=0)
            active.remove(node)
        return heights[node]

    depth = visit(entry)
    if len(heights) != len(edges):
        raise ValueError("Unreachable module in plan")
    if policy and depth > policy.max_depth:
        raise ValueError("depth_limit")
    return tuple(heights)


def _plan(obj, entry, python):
    _fields(obj, ("modules", "requires"))
    if not isinstance(obj["modules"], dict):
        raise ValueError("Expected named module declarations")
    specs = {entry.name: replace(entry, requires=_deps(obj["requires"]))}
    for name, decl in obj["modules"].items():
        if _name(name) == entry.name:
            raise ValueError("Entry redeclared in plan")
        _fields(decl, ("description", "requires", "header") if python else ("description", "requires"))
        header = decl.get("header", "")
        if python and header_name(header) != name:
            raise ValueError("Declared name does not match Python header")
        specs[name] = Spec(name, _string(decl["description"]), header, _deps(decl["requires"]))
    return specs


_TEXT_IO = """[Module Interface]
At run time a module with no dependencies receives the original input as
plain text. A module with dependencies receives the original text under
[original_input] followed by each direct dependency's result under its
name in square brackets. The final answer is the entry module's output."""
_DEPENDENCIES = """[Module Interface]
A dependency is an external function. Call it by name and leave its
implementation to the separate generator. Only utilities private to
this module belong inside its body. A leaf can be implemented directly."""


def _render(task, method, policy, role, spec, specs, entry):
    """Project the call's view from authoritative specs, never from flow-supplied messages."""
    stage = method.stages[role]
    is_entry = spec.name == entry
    planning = role == "plan_modules"
    kind, blocks = task.kind, []

    def add(name, text, scope="shared"):
        blocks.append(dict(name=name, text=text, scope=scope))

    if is_entry:
        data = dict(task.public)
        origin = "public"
    else:
        origin = "spec" if method.timing == "static" else "callsite"
        data = dict(module_name=spec.name, task_description=spec.description)
        if kind == "python":
            data["module_preamble"] = task.public["module_preamble"]
            if spec.header:
                data["function_header"] = spec.header
            if spec.sites:
                data["call_sites"] = list(spec.sites)
        else:
            data["inputs"] = task.public["inputs"]
    if planning:
        add("方法职责", stage.instruction, "method")
    else:
        add("求解职责", PROMPTS["deliver"])
        if spec.requires:
            data["interfaces"] = {child: specs[child].interface() for child in spec.requires}
        if kind == "text":
            add("文本模块接口", _TEXT_IO)
        add("模块分工", stage.instruction, "method")
    if planning:
        add("规划任务适配", PROMPTS[kind + ".intermediate"] if kind == "python" else _TEXT_IO)
    elif spec.sites:
        add("调用点接口", "Implement one Python function matching module_name and all listed call_sites. "
            "The given module preamble is already available.")
    else:
        add("任务适配", PROMPTS[kind + ".task"])
    if not planning and kind == "python":
        add("函数模块接口", _DEPENDENCIES)
    if stage.detail:
        add("接口约束", stage.detail[kind], "method")
    if not planning:
        add("展开规则", stage.output, "method")
    add("工作草稿与提交分界", PROMPTS["submission"])
    if planning:
        add("规划交付格式", stage.output, "method")
    elif spec.sites:
        add("函数交付要求", "Return only the complete function definition. "
            "Omit the preamble, tests, Markdown and explanatory text.")
    else:
        if kind == "text" and method.timing == "dynamic":
            add("命名调用表示", method.extras["text_calls"], "method")
        add("交付要求", PROMPTS[kind + ".delivery"])
    system = "\n\n".join(b["text"] for b in blocks)
    messages = [dict(role="system", content=system),
                dict(role="user", content=json.dumps(data, ensure_ascii=False, indent=2))]
    return dict(role=role, label=f"{stage.label} · {spec.name}", phase="build",
                blocks=blocks, node=spec.name, request=dict(policy.options(), messages=messages),
                scope=dict(full_task=is_entry, origin=origin, interfaces=list(spec.requires), history=0),
                method_fields=[k for k, v in data.items() if task.public.get(k) != v])


def _python(task, spec, source, functions, policy, dynamic):
    fmt = policy.format_policy
    if spec.header:
        local = replace(task, public=dict(task.public, function_header=spec.header))
        body, mode, strict = python_body(local, source, format_policy=fmt)
    else:
        body, mode, strict = parse_python_submission(source, task.public["module_preamble"], format_policy=fmt)
    sites, free = functions.inspect(spec.name, body)
    required = set(sites) if dynamic else set(spec.requires)
    if free - required:
        raise ValueError("Unbound or undeclared Python dependency")
    helpers = [Spec(_name(name), "Implement the named function for the supplied call sites.",
                    sites=tuple(values)) for name, values in sites.items()] if dynamic else []
    return body, mode, strict, helpers, sorted(free)


def _text(spec, source, policy, dynamic):
    if not dynamic:
        return source, "raw", True, [], list(spec.requires)
    obj, mode, strict = _object(source, policy.format_policy)
    _fields(obj, ("prompt", "calls"))
    if not isinstance(obj["calls"], dict):
        raise ValueError("Expected named unresolved calls")
    helpers = [Spec(_name(k), _string(v)) for k, v in obj["calls"].items()]
    return _string(obj["prompt"]), mode, strict, helpers, [h.name for h in helpers]


def _combine(specs, modules, root, functions, policy):
    edges = {n: list(s.requires) for n, s in specs.items()}
    order = _order(edges, root, policy)
    impls = {n: modules[n]["implementation"] for n in order}
    if functions is not None:
        artifact = functions.bind(edges, order, impls)
    else:
        artifact = canonical(dict(version=1, entry=root, nodes=[
            dict(name=n, prompt=impls[n], dependencies=edges[n]) for n in order]))
    reached = {root}
    for n in reversed(order):
        if n in reached:
            reached.update(modules[n]["references"])
    bindings = dict(entry=root, order=list(order), edges=edges, expanded=len(reached) > 1,
                    unused=sorted(set(order) - reached))
    return artifact, bindings


def construct(task: Task, method: Method, policy: Policy, ask):
    """Each 'solve_module' consumes one opportunity. 'compose' is deterministic."""
    python = task.kind == "python"
    dynamic = method.timing == "dynamic"
    header = task.public.get("function_header", "")
    root = header_name(header) if python else "main"
    functions = Functions(task.public["module_preamble"]) if python else None
    entry = Spec(root, task.public["task_description"], header)
    specs, modules = {root: entry}, {}
    flow = method.flow()
    modes, call_count, has_notes = [], 0, False

    def expect(step, result=None):
        try:
            actual = flow.send(result)
        except StopIteration as exc:
            raise ContractError("A modular flow stopped before composition") from exc
        if actual != step:
            raise ContractError(f"Invalid modular flow, expected {step}")

    def dispatch(role, spec):
        nonlocal call_count, has_notes
        value = ask(_render(task, method, policy, role, spec, specs, root))
        call_count += 1
        draft, output = split_submission(value)
        has_notes |= bool(draft)
        return output

    if dynamic:
        pending, feedback = [root], None
    else:
        expect(Step("plan_modules"))
        plan, mode, _ = _object(dispatch("plan_modules", entry), policy.format_policy)
        modes.append(mode)
        specs = _plan(plan, entry, python)
        feedback = _order({n: s.requires for n, s in specs.items()}, root, policy)
        pending = list(reversed(feedback))

    while pending:
        name = pending.pop()
        spec = specs[name]
        expect(Step("solve_module", question=None if dynamic and name == root else name), feedback)
        source = dispatch("solve_module", spec)
        if python:
            body, mode, strict, helpers, refs = _python(task, spec, source, functions, policy, dynamic)
        else:
            body, mode, strict, helpers, refs = _text(spec, source, policy, dynamic)
        modes.append(mode)
        feedback = None
        if dynamic:
            specs[name] = spec = replace(spec, requires=tuple(h.name for h in helpers))
            new = []
            for h in helpers:
                if h.name not in specs:
                    specs[h.name] = h
                    new.append(h.name)
                elif not python and h.description != specs[h.name].description:
                    raise ValueError("Conflicting text module definitions")
            _order({n: s.requires for n, s in specs.items()}, root, policy)
            pending.extend(reversed(new))
            feedback = tuple(new)
        modules[name] = dict(name=name, dependencies=list(spec.requires), references=refs,
                             implementation=body, sha256=sha(body), call_index=call_count - 1,
                             format_mode=mode, strict_format=strict)

    expect(Step("compose"), feedback)
    end = object()
    if next(flow, end) is not end:
        raise ContractError("A modular flow must end with one composition")
    artifact, bindings = _combine(specs, modules, root, functions, policy)
    formats = sorted(set(modes) - {"raw"})
    return dict(artifact=artifact, modules=list(modules.values()), bindings=bindings,
                has_notes=has_notes, format_mode="+".join(formats) or "raw", strict_format=not formats)


def run_text(artifact, text, invoke):
    """Run a finite text DAG. Only input strings and direct dependency results flow."""
    doc = _fields(json.loads(artifact, object_pairs_hook=_unique), ("version", "entry", "nodes"))
    if doc["version"] != 1 or doc["entry"] != "main" or not isinstance(doc["nodes"], list):
        raise ValueError("Invalid text graph")
    nodes, edges = {}, {}
    for raw in doc["nodes"]:
        item = _fields(raw, ("name", "prompt", "dependencies"))
        name = _name(item["name"])
        if name in nodes:
            raise ValueError("Duplicate module")
        nodes[name] = _string(item["prompt"])
        edges[name] = _deps(item["dependencies"])
    order = _order(edges, doc["entry"])
    values = {}
    for name in order:
        x = text
        if edges[name]:
            parts = [f"[original_input]\n{text}"] + [f"[{n}]\n{values[n]}" for n in edges[name]]
            x = "\n\n".join(parts)
        values[name] = _string(invoke(nodes[name], x, name))
    return values[doc["entry"]]


def fixture(method, task):
    """Two bound implementations per demo problem. No hidden cases or live requests."""
    from .demo import Script

    if task.kind == "text":
        name = "unique_codes"
        helper = "Return distinct uppercase codes separated by spaces."
        root = "Sort the codes in [unique_codes] alphabetically and join with a vertical bar."
        interface = dict(description=helper, requires=[])
    elif task.id == "span":
        name = "bounds"
        helper = "def bounds(values):\n    return min(values), max(values)"
        root = "def span(values):\n    low, high = bounds(values)\n    return high - low"
        interface = dict(description="Return the minimum and maximum of the input list.",
                         header="def bounds(values):", requires=[])
    elif task.id == "streak":
        name = "qualifies"
        helper = "def qualifies(x, threshold):\n    return x is not None and x >= threshold"
        root = ("def longest_streak(readings, threshold):\n    best = run = 0\n"
                "    for x in readings:\n        run = run + 1 if qualifies(x, threshold) else 0\n"
                "        best = max(run, best)\n    return best")
        interface = dict(description="Return whether x is present and at least the threshold.",
                         header="def qualifies(x, threshold):", requires=[])
    else:
        raise ValueError("Unknown demo task")
    if method.timing == "static":
        replies = [canonical(dict(modules={name: interface}, requires=[name])), helper, root]
    elif task.kind == "text":
        replies = [canonical(dict(prompt=root, calls={name: helper})), canonical(dict(prompt=helper, calls={}))]
    else:
        replies = [root, helper]
    return Script("[Working Notes]\nMock working notes.\n[Solution]\n" + body for body in replies)

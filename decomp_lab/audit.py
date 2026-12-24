"""Reconstruct actual calls with sealed responses. No inference or submitted code runs."""
from __future__ import annotations

from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import asdict
import json

from .core import Policy, digest, sha
from .engine import build, answer, ContractError
from .provider import ProviderError
from .protocol import PROMPTS


def check(label, ok, detail):
    return dict(label=label, ok=bool(ok), detail=detail)


def _python_interface(call, public):
    """Check required blocks, even if a missing block would escape pairwise checks."""
    holistic = call["role"] == "deliver"
    expected = [PROMPTS["python.holistic" if holistic else "python.modular"]]
    excluded = PROMPTS["python.modular" if holistic else "python.holistic"]
    if "function_header" in public:
        expected.insert(0, PROMPTS["python.task"])
    interface_blocks = {PROMPTS[k] for k in ("python.task", "python.modular", "python.holistic")}
    seen = [b["text"] for b in call["blocks"] if b["scope"] == "shared" and b["text"] in interface_blocks]
    return seen == expected and excluded not in call["request"]["messages"][0]["content"]


def _phase_cost(calls):
    usage = [c["response"].get("usage", {}) for c in calls if c["sent"]]
    return dict(calls=len(usage), attempted=len(calls), **{
        k: sum(u[k] for u in usage) if all(type(u.get(k)) is int for u in usage) else None
        for k in ("prompt_tokens", "completion_tokens", "total_tokens")})


class _Replay:
    """Regenerate all stage metadata from the method. Inject only measured counts and responses."""
    def __init__(self, calls):
        self.calls = iter(calls)

    def transact(self, request, policy):
        c = next(self.calls, None)
        if not c:
            raise ContractError("Missing call")
        actual = c["budget"]
        budget = policy.budget(actual["prompt_tokens"], bool(request.get("tools")), counter=actual["counter"])
        req = dict(request, max_tokens=budget["effective"])
        return dict(request=req, sha256=digest(req), response=c["response"],
                    response_sha256=digest(c["response"]), budget=budget, sent=bool(budget["effective"]))


def _runtime_matches(row, runs, policy):
    if row["artifact_kind"] == "python" or not row["seal"]:
        return not runs
    if "score" not in row:
        return not runs
    records = row["score"].get("records", [])
    if len(records) != row["score"]["total"] or len(runs) != sum(r["call_count"] for r in records):
        return False
    offset = 0
    for i, rec in enumerate(records):
        part = runs[offset:offset + rec["call_count"]]
        if not part or i != rec["index"]:
            return False
        x = part[0]["request"]["messages"][1]["content"]
        if sha(x) != rec["input_sha256"]:
            return False
        calls, value, err = answer(row["artifact"], x, _Replay(part), policy,
                                   graph=row["artifact_kind"] == "prompt_graph")
        for j, c in enumerate(calls):
            c.update(index=len(row["calls"]) - len(runs) + offset + j, input_index=i,
                     label=f"冻结后答题 · 输入 {i+1} · {c['node']}")
        if (digest(calls) != digest(part) or digest(part) != rec["receipt_sha256"]
                or value != rec["raw"] or err != rec["error"]):
            return False
        offset += len(part)
    return True


def review(mode, rows, tasks, registry, policy=Policy(), *, identity=None, provenance=None):
    items = deepcopy(rows)
    lookup = {t.id: t for t in tasks}
    expected = {(t.id, k, i) for t in tasks for k in registry for i in range(1, policy.repetitions + 1)}
    if (len(items) != len(expected)
            or {(r["task"], r["method"], r["repetition"]) for r in items} != expected):
        raise ContractError("Incomplete comparison or duplicate record")
    shared, flags = defaultdict(set), defaultdict(list)
    for row in items:
        task, method = lookup[row["task"]], registry[row["method"]]
        checks = row["checks"] = []
        builds = [c for c in row["calls"] if c["phase"] == "build"]
        runs = [c for c in row["calls"] if c["phase"] == "run"]
        if not builds or builds + runs != row["calls"]:
            raise ContractError("Invalid stage sequence")
        row["cost"] = dict(build=_phase_cost(builds), run=_phase_cost(runs))

        def add(label, ok, detail):
            flags[label].append(bool(ok))
            checks.append(check(label, ok, detail))

        try:
            rebuilt = build(task, method, _Replay(builds), policy, repetition=row["repetition"])
            repeated = digest(rebuilt) == digest({k: builds if k == "calls" else row[k] for k in rebuilt})
            separated = _runtime_matches(row, runs, policy)
        except (ProviderError, TypeError, KeyError, IndexError, ValueError) as exc:
            raise ContractError("Invalid recorded dispatch") from exc
        params_ok, specs, tools = True, True, True
        for c in row["calls"]:
            req = c["request"]
            opts = {k: v for k,v in req.items() if k not in ("tools", "tool_choice", "messages")}
            params_ok &= opts == dict(policy.options(), max_tokens=c["budget"]["effective"])
            if identity and identity.get("provider") in {"basalt", "local-chat"}:
                params_ok &= c["budget"]["counter"] == policy.token_counter
            if c["sent"]:
                params_ok &= (c["response"].get("model") == policy.model or
                              c["response"].get("error") in {"http_failure", "context_rejected", "transport_unknown"})
            else:
                params_ok &= c["response"] == {"error": "context_overflow"}
            msgs = req["messages"]
            specs &= [m["role"] for m in msgs] == ["system", "user"]
            specs &= msgs[0]["content"] == "\n\n".join(b["text"] for b in c["blocks"])
            stage = method.stages.get(c["role"])
            if stage and stage.tool:
                tools &= req.get("tools") == [stage.tool] and req.get("tool_choice") == "required"
            else:
                tools &= not ({"tools", "tool_choice"} & set(req))
            if c["phase"] == "run":
                continue
            public = json.loads(msgs[1]["content"])
            if task.kind == "python" and c["role"] in ("deliver", "solve_module"):
                specs &= _python_interface(c, public)
            if c["scope"]["full_task"]:
                specs &= all(public.get(k) == v for k,v in task.public.items())
            else:
                specs &= (method.assembly == "modular" and "history" not in public
                          and public.get("module_name") == c["node"] and "expected_output" not in public)
            for b in c["blocks"]:
                if b["scope"] == "shared":
                    shared[task.kind, c["role"] in ("deliver", "solve_module"), b["name"]].add(sha(b["text"]))
        deliveries = sum(c["role"] == "deliver" for c in builds)
        n = sum(c["role"] == "answer" for c in builds)
        if method.assembly == "modular":
            n = max(0, sum(c["role"] == "solve_module" for c in builds) - 1)
        add("规格与节点可见性", specs and repeated, method.visibility)
        add("模型与解码", params_ok, f"按统一策略重算 {len(row['calls'])} 次有效预算。")
        add("结构化输出权限", tools, "只使用声明过的规划工具。")
        add("重放与产物来源", repeated, "从回执重建步骤、依赖、请求和最终产物。")
        add("调用预算", n <= policy.max_delegations and len(builds) <= policy.max_build_calls and deliveries <= 1,
            f"构建 {len(builds)} 步，子任务 {n} 个。")
        if row["status"] == "built":
            if row.get("score"):
                separated &= row["score"]["program_sha256"] == row["seal"]
            add("封存与执行隔离", separated and row["seal"] == sha(row["artifact"]),
                "按封存程序或提示词依赖逐节点核对运行记录。")
        else:
            add("失败保留", not row["seal"] and not runs, "记录失败类型，无补答。")
    if any(not all(values) for values in flags.values()):
        raise ContractError("Common control verification failed: " + str([k for k,v in flags.items() if not all(v)]))
    if any(len(hs) != 1 for hs in shared.values()):
        raise ContractError("Unapproved drift in shared prompts")
    costs = lambda phase: sum(r["cost"][phase]["calls"] for r in items)
    config = policy.options()
    audit = [
        check("成对覆盖", True, f"{len(tasks)} 份规格 × {len(registry)} 种方法 × {policy.repetitions} 次独立构建，含失败。"),
        check("规格与可见性", True, "按原始规格、子规格、依赖接口或调用点逐次重建可见信息。"),
        check("模型与解码", True, f"{policy.model} · reasoning_effort={policy.reasoning_effort} · temperature={policy.temperature} · top_p={policy.top_p} · n=1"),
        check("公共提示词", True, f"按任务类型核对 {len(shared)} 个共享模块。研究者不添加示范。"),
        check("草稿和交付", True, "每次构建只封存一个最终产物。局部组合保留实现及其来源。"),
        check("工具与采样", True, "仅声明的结构化规划工具。无测试反馈、候选搜索或隐式重抽。"),
        check("预算与阶段", True, f"构建 {costs('build')} 次，冻结后文本调用 {costs('run')} 次。按可用窗口收窄，不截断历史。"),
    ]
    if mode == "live":
        audit.append(check("封存与回放", True, "离线重建全部请求、绑定关系、执行轨迹，并核验评分摘要。"))
    diagnostics = {}
    for key in registry:
        subset = [r for r in items if r["method"] == key]
        diagnostics[key] = dict(total=len(subset), failures=dict(Counter(r["error_kind"] for r in subset if r["error_kind"])),
                                formats=dict(Counter(r["format_mode"] for r in subset if r["seal"])),
                                expanded=sum(bool(r["bindings"].get("expanded")) for r in subset))
    return dict(mode=mode, tasks=[asdict(t) for t in tasks], methods=[m.manifest() for m in registry.values()],
                protocol=dict(policy.manifest(), identity=identity,
                              identity_note="模型标识与服务元数据可核对，接口未独立证明权重版本。"
                              if mode == "live" else "仅模拟响应，未调用模型。"),
                runs=items, audit=audit, provenance=provenance or {}, diagnostics=diagnostics)

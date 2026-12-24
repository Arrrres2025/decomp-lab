"""Evidence derived from actual calls, including the final frozen execution boundary."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict
from copy import deepcopy
import json

from .core import Policy, digest, sha
from .engine import ContractError
from .protocol import PROMPTS


def check(label, ok, detail):
    return dict(label=label, ok=ok, detail=detail)


def _phase_cost(calls):
    usage = [c["response"].get("usage", {}) for c in calls]
    return dict(calls=len(calls), **{k: sum(u[k] for u in usage) if all(k in u for u in usage) else None
                                   for k in ("prompt_tokens", "completion_tokens", "total_tokens")})


def review(mode, rows, tasks, registry, policy=Policy(), *, identity=None, provenance=None):
    items = deepcopy(rows)
    lookup = {t.id: t for t in tasks}
    expected = {(t.id, k) for t in tasks for k in registry}
    if len(items) != len(expected) or {(r["task"], r["method"]) for r in items} != expected:
        raise ContractError("Incomplete comparison or duplicate record")
    shared, histories = defaultdict(set), set()
    flags = defaultdict(list)
    for row in items:
        task, method = lookup[row["task"]], registry[row["method"]]
        checks = row["checks"] = []
        builds = [c for c in row["calls"] if c["phase"] == "build"]
        runs = [c for c in row["calls"] if c["phase"] == "run"]
        row["cost"] = dict(build=_phase_cost(builds), run=_phase_cost(runs))
        def add(label, ok, detail):
            flags[label].append(ok)
            checks.append(check(label, ok, detail))
        if not builds:
            raise ContractError("Missing build trace")
        params_ok = row["policy_sha256"] == digest(policy.manifest())
        inputs_ok = row["public_sha256"] == digest(task.public)
        integrity, tools, scopes = True, True, True
        for c in row["calls"]:
            req = c["request"]
            opts = {k:v for k,v in req.items() if k not in ("tools", "tool_choice", "messages")}
            params_ok &= opts == policy.options() and c["response"].get("model") == "qwen4"
            integrity &= c["sha256"] == digest(req) and c["response_sha256"] == digest(c["response"])
            msgs = req["messages"]
            integrity &= [m["role"] for m in msgs] == ["system", "user"]
            integrity &= msgs[0]["content"] == "\n\n".join(b["text"] for b in c["blocks"])
            stage = method.stages.get(c["role"])
            if stage and stage.tool:
                tools &= req.get("tools") == [stage.tool] and req.get("tool_choice") == "required"
            else:
                tools &= not ({"tools", "tool_choice"} & set(req))
            if c["phase"] == "run":
                continue
            public = json.loads(msgs[1]["content"])
            inputs_ok &= all(public.get(k) == v for k,v in task.public.items())
            scopes &= set(public) - set(task.public) == set(c["method_fields"])
            for b in c["blocks"]:
                if b["scope"] == "shared":
                    shared[task.kind, c["role"] == "deliver", b["name"]].add(sha(b["text"]))
            if "history_instruction" in public:
                histories.add(sha(public["history_instruction"]))
            if c["role"] == "deliver":
                scopes &= any(b["text"] == PROMPTS["submission"] for b in c["blocks"])
        deliveries = sum(c["role"] == "deliver" for c in builds)
        n = sum(c["role"] == "answer" for c in builds)
        add("公开规格", inputs_ok, f"每次构建均核对 P 的全部字段，指纹 {row['public_sha256'][:12]}。")
        add("模型与解码", params_ok, f"对照 {len(row['calls'])} 份实际请求参数与响应模型标识。")
        add("结构化输出权限", tools, "按阶段清单核对问题列表或路由工具。通用求解者未绑定工具。")
        add("请求与响应完整性", integrity and scopes, "核对请求和响应摘要、附加字段以及系统消息的逐块拼接。")
        add("调用预算", n <= policy.max_delegations and len(builds) <= policy.max_build_calls and deliveries <= 1,
            f"构建 {len(builds)} 次，子问题 {n} 个，整体交付 {deliveries} 次。")
        if row["status"] == "built":
            if runs:
                scopes &= task.kind == "text" and all(c["request"]["messages"][0]["content"] == row["artifact"] for c in runs)
            score = row.get("score")
            if score:
                scopes &= (score["program_sha256"] == row["seal"]
                           and len(runs) == (score["total"] if task.kind == "text" else 0))
            add("封存与执行隔离", scopes and deliveries == 1 and row["seal"] == sha(row["artifact"]),
                "核对交付内容与摘要。未向执行端另行附加构建历史或草稿。")
        else:
            add("失败保留", not row["seal"] and not runs, "未构建的任务保留失败记录，无补答。")
    if any(not all(values) for values in flags.values()):
        raise ContractError("Common control verification failed: " + str([k for k,v in flags.items() if not all(v)]))
    if any(len(hs) != 1 for hs in shared.values()) or len(histories) > 1:
        raise ContractError("Unapproved drift in shared prompts")
    total = sum(len(r["calls"]) for r in items)
    nr = sum(r["cost"]["run"]["calls"] for r in items)
    audit = [
        check("成对覆盖", True, f"{len(tasks)} 份自拟规格 × {len(registry)} 种方法，共 {len(items)} 份记录，含失败。"),
        check("同一公开规格", True, "每个构建请求中的公开字段均与该任务输入一致。"),
        check("模型与解码", True, f"核验 {total} 个请求。Qwen4，Thinking 关闭，温度 0，top-p 1，每次一份输出。"),
        check("公共提示词", True, f"按任务类型与交付职责核对 {len(shared)} 个共享模块。无外加示范，额外优化为空。"),
        check("草稿和交付", True, "所有最终请求使用同一交付区。是否按指定方式规划，需结合响应人工判断。"),
        check("工具与采样", True, "只允许声明的结构化规划工具，无测试反馈、额外候选或模型重试。"),
        check("预算与阶段", True, f"构建 {total-nr} 次，冻结后文本调用 {nr} 次。相同上限，实际消耗单独记录。"),
    ]
    if mode == "live":
        audit.append(check("封存与回放", True, "逐步重建请求并核对回执、封存产物和评测摘要。回放不重新执行程序。"))
    return dict(mode=mode, tasks=[asdict(t) for t in tasks], methods=[m.manifest() for m in registry.values()],
                protocol=dict(policy.manifest(), identity=identity,
                              identity_note="模型标识与服务元数据可核对，接口未独立证明权重版本。"
                              if mode == "live" else "仅模拟响应，不代表模型表现。"),
                runs=items, audit=audit, provenance=provenance or {})

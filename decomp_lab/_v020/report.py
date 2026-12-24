"""Create self-contained, offline review files, with no remote assets or secrets."""
from __future__ import annotations

import json
from pathlib import Path

from .audit import review
from .core import Policy, Task, digest
from .scorers import load_cases
from .demo import example
from .engine import ContractError, build
from .evaluation import evaluate
from .examples import examples
from .methods import METHODS
from .store import read, write


def load_review(folder=None):
    tasks, policy = examples(), Policy()
    if folder is None:
        rows = [build(t, m, example(m, t), policy) for t in tasks for m in METHODS.values()]
        for row in rows:
            row["evaluation"] = "离线示例，未评分"
        return review("demo", rows, tasks, METHODS, policy)
    root = Path(folder)
    lock = read(root / "lock.json")
    if lock.get("format") == 1:
        # Frozen readers are distributed with the trusted code. Never import from a run.
        from ._v01.report import load_review as read_v1
        return read_v1(root)
    if lock.get("format") != 2:
        raise ValueError("Unsupported lock version")
    policy = Policy.from_manifest(lock["protocol"])
    tasks = [Task(**item) for item in lock["tasks"]]
    registry = {entry["id"]: METHODS[entry["id"]] for entry in lock["methods"]}
    snapshot = read(root / "evaluation/cases.json")
    fixtures = load_cases(snapshot)
    rows = evaluate(tasks, fixtures, root, policy=policy, registry=registry)
    for row in rows:
        row["cases"] = snapshot[row["task"]]
    return review("live", rows, tasks, registry, policy, identity=lock["identity"],
                  provenance=dict(build_lock=digest(lock), build=read(root / "closed.json"),
                                  evaluation=read(root / "evaluation/lock.json"),
                                  results=read(root / "evaluation/closed.json"), lineage=None))


def combine(folders):
    """Read-only union of verified, disjoint batches. Never pool scores or select successes."""
    baseline = None
    rows, tasks, sources, images = [], [], [], {}
    seen = set()
    for folder in folders:
        lock = read(Path(folder) / "lock.json")
        if lock.get("format") != 2:
            raise ContractError("Combined views require v0.2 batches")
        doc = load_review(folder)
        if doc["provenance"]["build_lock"] != digest(lock):
            raise ContractError("Lock changed while loading")
        ev = doc["provenance"]["evaluation"]
        controls = {k: v for k, v in lock.items() if k not in {"tasks", "scoring_plan_sha256"}}
        controls["evaluation_implementation"] = ev["implementation"]
        if baseline is None:
            baseline = controls
        if digest(controls) != digest(baseline):
            raise ContractError("Different comparison protocols, registries, implementations or servers")
        for rule, image in ev["images"].items():
            if images.setdefault(rule, image) != image:
                raise ContractError("Conflicting sandbox images")
        ids = [item["id"] for item in lock["tasks"]]
        if seen.intersection(ids):
            raise ContractError("Task IDs overlap across batches")
        seen.update(ids)
        sources.append(dict(tasks=ids, **doc["provenance"]))
        tasks.extend(Task(**t) for t in lock["tasks"])
        rows.extend(doc["runs"])
    if len(sources) < 2:
        raise ContractError("Select at least two batches")
    registry = {entry["id"]: METHODS[entry["id"]] for entry in baseline["methods"]}
    return review("live", rows, tasks, registry, Policy.from_manifest(baseline["protocol"]),
                  identity=baseline["identity"], provenance={"batches": sources})


def html(data):
    web = Path(__file__).with_name("web")
    def asset(name):
        return (web / name).read_text(encoding="utf-8")
    template = asset("index.html")
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    return (template.replace("/*__CSS__*/", asset("style.css"))
            .replace("/*__JS__*/", asset("app.js")).replace("__DATA__", payload))


def publish(folder, data):
    path = Path(folder)
    path.mkdir(parents=True, exist_ok=True)
    write(path / "review.json", data, replace=True)
    (path / "index.html").write_text(html(data), encoding="utf-8")


def prompt_books(folder, data):
    """Export complete messages without rendering arbitrary model content as Markdown."""
    target = Path(folder) / "prompts"
    target.mkdir(parents=True, exist_ok=True)

    def literal(content, language="text"):
        import re
        fence = "`" * max([3] + [len(m) + 1 for m in re.findall(r"`+", content)])
        return f"{fence}{language}\n{content}\n{fence}"

    def dump(value):
        return literal(json.dumps(value, ensure_ascii=False, indent=2), "json")

    names = {t["id"]:t["title"] for t in data["tasks"]}
    index = ["# 按方法核对完整请求", "构建与冻结后答题分开编号。"]
    for method in data["methods"]:
        name, key = method["name"], method["id"]
        index.append(f"- [{name}]({key}.md)")
        note = data["protocol"]["model"] + " · 真实请求回执" if data["mode"] == "live" else "离线模拟 · 未请求模型"
        lines = [f"# {name} · 全部请求", note, method["summary"], method["changes"]]
        for row in data["runs"]:
            if row["method"] != key:
                continue
            lines.extend([f"## {names[row['task']]} · 重复 {row.get('repetition', 1)}", row["evaluation"]])
            groups = (("build", "构建"), ("run", "执行"))
            for phase, label in groups:
                for i,c in enumerate([item for item in row["calls"] if item["phase"] == phase], 1):
                    req = c["request"]
                    lines.extend([f"### {label} {i} · {c['label']}", f"请求 SHA-256　{c['sha256']}",
                                  "　·　".join(b["name"] + ("（专属）" if b["scope"]=="method" else "（公共）")
                                             for b in c["blocks"])])
                    if "budget" in c:
                        lines.extend(["**可见信息与调用预算**", dump(dict(
                            node=c["node"], scope=c["scope"], budget=c["budget"], sent=c["sent"]))])
                    for message in req["messages"]:
                        lines.extend(["**" + message["role"] + "**", literal(message["content"])])
                    lines.extend(["**其余完整参数及工具**", dump({k:v for k,v in req.items() if k!="messages"}),
                                  "**原始响应**",dump(c["response"])])
                if phase == "build":
                    if row.get("bindings"):
                        lines.extend(["### 绑定关系与节点实现", dump(row["bindings"]), dump(row["modules"])])
                    lines.extend(["### 封存产物" if row["seal"] else "### 构建失败",
                                  literal(row["artifact"] or row["error"])])
        path = target / f"{key}.md"
        path.write_text("\n\n".join(lines) + "\n", encoding="utf-8")
    (target / "README.md").write_text("\n\n".join(index) + "\n", encoding="utf-8")

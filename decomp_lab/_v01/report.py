"""Create self-contained, offline review files, with no remote assets or secrets."""
from __future__ import annotations

import json
from pathlib import Path

from .audit import review
from .core import Policy, digest
from .demo import example
from .engine import build
from .evaluation import evaluate
from .examples import cases, examples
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
    fixtures = cases()
    rows = evaluate(tasks, fixtures, root, policy=policy)
    lock = read(root / "lock.json")
    for row in rows:
        row["cases"] = fixtures[row["task"]]
    lineage = read(root / "lineage.json") if (root / "lineage.json").exists() else None
    if lineage:
        by_path = {item["record"]:item for item in lineage["reused"]}
        matched = 0
        for row in rows:
            for c in row["calls"]:
                key = f"build/{row['task']}/{row['method']}/calls/{c['index']:04d}.json"
                if key in by_path:
                    original = by_path[key]
                    if c["phase"] != "build" or (original["request"], original["response"]) != (c["sha256"], c["response_sha256"]):
                        raise ValueError("Reuse manifest does not match request and response")
                    c["reused"] = True
                    matched += 1
        if matched != len(lineage["reused"]):
            raise ValueError("Reuse manifest has additional receipts")
    doc = review("live", rows, tasks, METHODS, policy, identity=lock["identity"],
                  provenance=dict(build_lock=digest(lock), build=read(root / "closed.json"),
                                  evaluation=read(root / "evaluation/lock.json"),
                                  results=read(root / "evaluation/closed.json"), lineage=lineage))
    if lineage:
        doc["audit"].append(dict(label="验收版本与回执复用", ok=True,
            detail=f"逐条核对与前版一致的 {matched} 份构建回执。文本交付要求更新后，所有方法的文本交付与答题均重新生成。"))
    return doc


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
    index = ["# 按方法核对完整请求", "每组包含三道自拟验收题。构建与冻结后答题分开编号。"]
    for method in data["methods"]:
        name, key = method["name"], method["id"]
        index.append(f"- [{name}]({key}.md)")
        note = "Qwen4 · 自拟题真实验收回执" if data["mode"] == "live" else "离线模拟 · 未请求模型"
        lines = [f"# {name} · 全部请求", note, method["summary"], method["changes"]]
        for row in data["runs"]:
            if row["method"] != key:
                continue
            lines.extend([f"## {names[row['task']]}", row["evaluation"]])
            groups = (("build", "构建"), ("run", "执行"))
            for phase, label in groups:
                for i,c in enumerate([item for item in row["calls"] if item["phase"] == phase], 1):
                    req = c["request"]
                    lines.extend([f"### {label} {i} · {c['label']}", f"请求 SHA-256　{c['sha256']}",
                                  "　·　".join(b["name"] + ("（专属）" if b["scope"]=="method" else "（公共）")
                                             for b in c["blocks"])])
                    for message in req["messages"]:
                        lines.extend(["**" + message["role"] + "**", literal(message["content"])])
                    lines.extend(["**其余完整参数及工具**", dump({k:v for k,v in req.items() if k!="messages"}),
                                  "**原始响应**",dump(c["response"])])
                if phase == "build":
                    lines.extend(["### 封存产物" if row["seal"] else "### 构建失败",
                                  literal(row["artifact"] or row["error"])])
        path = target / f"{key}.md"
        path.write_text("\n\n".join(lines) + "\n", encoding="utf-8")
    (target / "README.md").write_text("\n\n".join(index) + "\n", encoding="utf-8")

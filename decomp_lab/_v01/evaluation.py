"""Post-seal checks on synthetic tasks. No construction functions receive cases."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .batch import compare
from .core import Policy, digest, function_node, sha
from .engine import ContractError, answer
from .methods import METHODS
from .sandbox import grade_python, resolve_image
from .store import read, write, Journal


def evaluate(tasks, cases, folder, provider=None, *, registry=METHODS,
             policy=Policy(), workers=1, report=None):
    """With no provider, replay text and verify recorded sandbox receipts without executing code."""
    root = Path(folder)
    rows = compare(tasks, None, root, policy=policy, registry=registry)
    by_id = {task.id: task for task in tasks}
    if set(by_id) != set(cases) or any(not items for items in cases.values()):
        raise ValueError("Each task needs acceptance cases")
    dest = root / "evaluation"
    lock = dest / "lock.json"
    closed = dest / "closed.json"
    replay = provider is None or closed.exists()
    identity = read(root / "lock.json")["identity"]
    if not replay and provider.identity() != identity:
        raise ContractError("Execution provider differs from construction")
    if replay:
        image = read(lock)["image"]
    else:
        image = resolve_image() if any(t.kind == "python" for t in tasks) else None
    controls = dict(cases_sha256=digest(cases), image=image, identity=identity,
                    build_sha256=digest(read(root / "closed.json")),
                    evaluator=sha(Path(__file__).read_text(encoding="utf-8")),
                    sandbox=sha(Path(__file__).with_name("sandbox.py").read_text(encoding="utf-8")),
                    text_rule="trimmed_exact_v1", python_rule="json_exact_v1")
    if replay:
        if controls != read(lock):
            raise ContractError("Evaluation inputs or configuration changed")
    else:
        write(lock, controls)

    def check(row):
        task = by_id[row["task"]]
        inputs = cases[task.id]
        out = dest / task.id / row["method"]
        scored = out / "score.json"
        if row["status"] != "built":
            score = dict(ok=False, status="not_built", passed=0, total=len(inputs))
        elif row["seal"] != sha(row["artifact"]):
            raise ContractError("Modified submission")
        elif task.kind == "text":
            n = 0
            records = []
            for i, case in enumerate(inputs):
                x, = case["args"]
                journal = Journal(out / f"input-{i}", None if replay or scored.exists() else provider)
                calls, value, error = answer(row["artifact"], x, journal, policy)
                journal.finish()
                ok = not error and value.strip() == case["expected"]
                n += int(ok)
                for call in calls:
                    call.update(index=len(row["calls"]), label=f"冻结后答题 · 输入 {i+1}")
                    row["calls"].append(call)
                records.append(dict(index=i, input_sha256=sha(x), accepted=ok, error=error,
                                    receipt_sha256=digest(calls)))
            ok = n == len(inputs)
            score = dict(ok=ok, passed=n, total=len(inputs), status="pass" if ok else "fail",
                         program_sha256=row["seal"], records=records)
        elif replay or scored.exists():
            score = read(scored)
        else:
            fn = function_node(task.public["function_header"] + "\n    pass")
            score = grade_python(row["artifact"], fn.name, inputs, image)
        if row["status"] == "built":
            if score["program_sha256"] != row["seal"] or score["total"] != len(inputs):
                raise ContractError("Wrong evaluated artifact or inputs")
            if task.kind == "python" and score["image"] != image:
                raise ContractError("Wrong evaluation image")
        if replay:
            if read(scored) != score:
                raise ContractError("Recorded result differs from replay")
        else:
            write(scored, score)
        row["score"] = score
        row["evaluation"] = f"自拟用例 {score['passed']} / {score['total']} 通过 · {score['status']}"
        if report:
            report(f"{task.id} / {row['method']}   {row['evaluation']}")
        return row

    with ThreadPoolExecutor(max_workers=workers) as pool:
        result = list(pool.map(check, rows))
    if not replay and provider.identity() != identity:
        raise ContractError("Provider identity changed")
    seal = dict(lock=digest(controls), results=[digest(r) for r in result])
    if replay:
        if read(closed) != seal:
            raise ContractError("Evaluation receipt digest mismatch")
    else:
        write(closed, seal)
    return result

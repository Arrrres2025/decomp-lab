"""Post-seal scoring with separate construction/runtime logs and typed case snapshots."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .batch import compare, trial_id
from .core import Policy, digest, function_node, sha
from .engine import ContractError, answer, classify
from .methods import METHODS
from .scorers import dump_cases, grade_code, manifest, resolve_image, text_score
from .store import read, write, Journal


def _rule(task):
    if task.evaluator != "auto":
        return task.evaluator
    return "trimmed_exact_v1" if task.kind == "text" else "typed_v2"


def evaluation_plan(tasks, cases):
    if set(cases) != {task.id for task in tasks} or not all(cases.values()):
        raise ContractError("Every public task needs a nonempty, separate scoring set")
    root = Path(__file__).parent
    return dict(cases_sha256=digest(dump_cases(cases)),
                rules={t.id: manifest(_rule(t)) for t in tasks},
                implementation={name: sha((root / name).read_text(encoding="utf-8"))
                                for name in ("evaluation.py", "sandbox.py", "scorers.py")})


def _text(row, cases, rule, folder, provider, policy):
    records = []
    graph = row["artifact_kind"] == "prompt_graph"
    for i, case in enumerate(cases):
        x, = case["args"]
        journal = Journal(folder / f"input-{i}", provider)
        calls, value, error = answer(row["artifact"], x, journal, policy, graph=graph)
        journal.finish()
        for call in calls:
            call.update(index=len(row["calls"]), input_index=i,
                        label=f"冻结后答题 · 输入 {i+1} · {call['node']}")
            row["calls"].append(call)
        parsed = (text_score(rule, value, case["expected"], question=x) if not error
                  else dict(correct=False, strict_correct=False, answer=None))
        records.append(dict(parsed, raw=value, index=i, input_sha256=sha(x),
                            accepted=bool(parsed["correct"]), error=error,
                            error_kind=classify(error) if error else "",
                            call_count=len(calls), receipt_sha256=digest(calls)))
    passed = sum(item["accepted"] for item in records)
    ok = passed == len(cases)
    return dict(ok=ok, passed=passed, total=len(cases), status="pass" if ok else "fail",
                strict_passed=sum(r["strict_correct"] for r in records),
                program_sha256=row["seal"], records=records)


def evaluate(tasks, cases, folder, provider=None, *, registry=METHODS,
             policy=Policy(), workers=1, report=None):
    """No provider means offline replay, including verification of recorded sandbox results."""
    root = Path(folder)
    tasks = list(tasks)
    rows = compare(tasks, None, root, policy=policy, registry=registry)
    by_id = {task.id: task for task in tasks}
    dest = root / "evaluation"
    closed = dest / "closed.json"
    replay = provider is None or closed.exists()
    identity = read(root / "lock.json")["identity"]
    if not replay and (provider.identity() != identity or getattr(provider, "policy", policy) != policy):
        raise ContractError("Execution provider differs from construction")
    controls = evaluation_plan(tasks, cases)
    prereg = root / "scoring-plan.json"
    if prereg.exists() and read(prereg) != controls:
        raise ContractError("Predeclared cases or scorer changed")
    lock = dest / "lock.json"
    images = {}
    if replay:
        images = read(lock)["images"]
    else:
        for t in tasks:
            if t.kind == "python" and _rule(t) not in images:
                images[_rule(t)] = resolve_image(_rule(t))
    controls.update(format=2, images=images, identity=identity,
                    build_sha256=digest(read(root / "closed.json")))
    if replay:
        if controls != read(lock) or digest(read(dest / "cases.json")) != controls["cases_sha256"]:
            raise ContractError("Evaluation inputs or configuration changed")
    else:
        write(lock, controls)
        write(dest / "cases.json", dump_cases(cases))

    def check(row):
        task = by_id[row["task"]]
        inputs, rule = cases[task.id], _rule(task)
        out = dest / task.id / trial_id(row["method"], row["repetition"])
        scored = out / "score.json"
        if row["status"] != "built":
            score = dict(ok=False, status="not_built", passed=0, total=len(inputs))
        elif row["seal"] != sha(row["artifact"]):
            raise ContractError("Modified submission")
        elif task.kind == "text":
            score = _text(row, inputs, rule, out, None if replay or scored.exists() else provider, policy)
            if {p.name for p in out.glob("input-*")} != {f"input-{i}" for i in range(len(inputs))}:
                raise ContractError("Unexpected runtime input")
        elif replay or scored.exists():
            score = read(scored)
        else:
            fn = function_node(task.public["function_header"] + "\n    pass")
            score = grade_code(rule, row["artifact"], fn.name, inputs, images[rule])
        if row["status"] == "built":
            if score["program_sha256"] != row["seal"] or score["total"] != len(inputs):
                raise ContractError("Wrong evaluated artifact or inputs")
            if task.kind == "python" and score["image"] != images[rule]:
                raise ContractError("Wrong evaluation image")
        if replay:
            if read(scored) != score:
                raise ContractError("Recorded result differs from replay")
        else:
            write(scored, score)
        row.update(score=score, evaluator=rule,
                   evaluation=f"{rule} · {score['passed']} / {score['total']} 通过 · {score['status']}")
        if report:
            report(f"{task.id} / {row['method']} · {row['repetition']}   {row['evaluation']}")
        return row

    with ThreadPoolExecutor(max_workers=workers) as pool:
        result = list(pool.map(check, rows))
    if not replay and provider.identity() != identity:
        raise ContractError("Provider identity changed during evaluation")
    seal = dict(lock=digest(controls), results=[digest(r) for r in result])
    if replay:
        if read(closed) != seal:
            raise ContractError("Evaluation receipt digest mismatch")
    else:
        write(closed, seal)
    return result

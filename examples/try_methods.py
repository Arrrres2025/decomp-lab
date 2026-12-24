"""Exercise any registered flow with canned responses, without a server or Docker."""
from __future__ import annotations

import argparse
import json

from decomp_lab.audit import review
from decomp_lab.core import Policy
from decomp_lab.demo import example
from decomp_lab.engine import build
from decomp_lab.examples import examples
from decomp_lab.methods import METHODS


def run(ids, task_id=None):
    """Exercise the actual dispatcher and replay checks, without scoring."""
    if len(set(ids)) != len(ids):
        raise ValueError("Select each method at most once")
    registry = {key: METHODS[key] for key in ids or METHODS}
    tasks = [t for t in examples() if task_id is None or t.id == task_id]
    if not tasks:
        raise ValueError("Unknown demo task")
    policy = Policy()
    rows = []
    for task in tasks:
        for method in registry.values():
            row = build(task, method, example(method, task), policy)
            row["evaluation"] = "Scripted example, unscored"
            rows.append(row)
    return review("demo", rows, tasks, registry, policy)["runs"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("methods", nargs="*", metavar="ID", help="Defaults to all. IDs: " + ", ".join(METHODS))
    p.add_argument("--task", choices=[t.id for t in examples()], help="Defaults to all three tasks")
    p.add_argument("--json", action="store_true", help="Emit the complete scripted requests and responses")
    args = p.parse_args()
    if any(key not in METHODS for key in args.methods) or len(set(args.methods)) != len(args.methods):
        p.error("Use distinct IDs from: " + ", ".join(METHODS))
    rows = run(args.methods, args.task)
    if args.json:
        print(json.dumps({"mode": "scripted", "runs": rows}, ensure_ascii=False, indent=2))
    else:
        print("Scripted responses | No model calls | No execution of generated code | Unscored")
        print(f"{'TASK':<10} {'METHOD':<20} {'STEPS':>5}  BUILD TRACE")
        for row in rows:
            path = [c["node"] if c["role"] == "solve_module" else c["role"] for c in row["calls"]]
            if row["bindings"]:
                path.append("compose")
            print(f"{row['task']:<10} {row['method']:<20} {len(row['calls']):>5}  {' -> '.join(path)}")
            if row["error"]:
                print("  " + row["error"])
        print(f"Built {sum(bool(r['seal']) for r in rows)}/{len(rows)} solvers. "
              "Step counts exclude deterministic composition.")
    return int(any(not r["seal"] for r in rows))


if __name__ == "__main__":
    raise SystemExit(main())

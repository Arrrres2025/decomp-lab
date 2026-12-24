"""Only 'accept' can submit model requests. All other actions work offline."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

from . import __version__
from .batch import compare
from .core import Policy
from .engine import ContractError
from .evaluation import evaluate, evaluation_plan, _rule
from .examples import cases, examples
from .methods import METHODS
from .provider import LocalChat
from .report import changes, combine, load_review, publish, prompt_books
from .scorers import resolve_image
from .store import abandon, read, write


def samples(root=None):
    if root is None:
        return examples(), cases()
    from .benchmarks import load_bbh, load_bigcodebench
    pairs = [load_bbh(root, "logical_deduction_three_objects", [1, 2]),
             load_bigcodebench(root, 905)]
    return [t for t, _ in pairs], {t.id: fixture for t, fixture in pairs}


def run(tasks, fixtures, folder, provider, *, registry=METHODS, policy=Policy(), workers=1, report=None):
    """Preregister the scoring plan. The build interpreter never receives the fixtures."""
    tasks = list(tasks)
    folder = Path(folder)
    if (folder / "index.html").exists() and not (folder / "lock.json").exists():
        raise ContractError("Choose a fresh directory for acceptance")
    plan = evaluation_plan(tasks, fixtures)
    if not (folder / "evaluation/closed.json").exists():
        for rule in {_rule(t) for t in tasks if t.kind == "python"}:
            resolve_image(rule)
    write(folder / "scoring-plan.json", plan)
    compare(tasks, provider, folder, policy=policy, registry=registry, workers=workers, report=report)
    return evaluate(tasks, fixtures, folder, provider, policy=policy, registry=registry,
                    workers=min(2, workers), report=report)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="decomp-lab", description="Controlled solver construction")
    parser.add_argument("--version", action="version", version=__version__)
    cmd = parser.add_subparsers(dest="command", required=True)
    cmd.add_parser("list", help="show registered, versioned methods")
    demo = cmd.add_parser("demo", help="offline viewer with scripted examples")
    demo.add_argument("--out", type=Path, default=Path("scratch/demo"))
    live = cmd.add_parser("accept", help="small local acceptance only, default three invented tasks")
    live.add_argument("--base-url", default="http://127.0.0.1:18082/v1")
    live.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    live.add_argument("--out", type=Path, required=True)
    suites = live.add_mutually_exclusive_group()
    suites.add_argument("--composite", action="store_true", help="two invented multi-operation integration tasks")
    suites.add_argument("--benchmarks", type=Path, help="instead use two fixed public specs from BBH and BigCodeBench")
    live.add_argument("--policy", type=Path, help="JSON object containing Policy overrides")
    live.add_argument("--methods", nargs="+", choices=list(METHODS))
    verify = cmd.add_parser("verify", help="verify sealed artifacts offline and regenerate the v0.2 viewer")
    verify.add_argument("out", type=Path)
    union = cmd.add_parser("combine", help="offline viewer for verified disjoint v0.2 batches")
    union.add_argument("inputs", type=Path, nargs="+")
    union.add_argument("--out", type=Path, required=True)
    paired = cmd.add_parser("changes", help="compare verified v0.2.0 and v0.2.1 releases offline")
    paired.add_argument("before", type=Path)
    paired.add_argument("after", type=Path)
    paired.add_argument("--out", type=Path, required=True)
    mark = cmd.add_parser("abandon", help="record an interrupted request as failed, with no new request")
    mark.add_argument("pending", type=Path)
    args = parser.parse_args(argv)
    if args.command == "list":
        for m in METHODS.values():
            print(f"{m.id:18} v{m.version}  {m.name}  {m.family}")
        return 0
    if args.command == "abandon":
        abandon(args.pending)
        return 0
    folder = args.out
    if args.command in {"demo", "combine", "changes"} and (folder / "lock.json").exists():
        parser.error("Do not replace an original batch with another view")
    if args.command == "accept":
        policy = Policy(**read(args.policy)) if args.policy else Policy()
        if args.methods and len(set(args.methods)) != len(args.methods):
            parser.error("Duplicate methods. Use Policy.repetitions for independent repeats.")
        registry = {key: METHODS[key] for key in args.methods or METHODS}
        from .composite_examples import composite_samples
        tasks, fixtures = composite_samples() if args.composite else samples(args.benchmarks)
        provider = LocalChat(args.base_url, policy=policy, timeout=360)
        run(tasks, fixtures, folder, provider, registry=registry, policy=policy, workers=args.workers,
            report=lambda msg: print(msg, flush=True))
    if args.command == "changes":
        doc = changes(args.before, args.after)
    elif args.command == "combine":
        doc = combine(args.inputs)
    else:
        doc = load_review(None if args.command == "demo" else folder)
    if args.command != "verify" or doc.get("version") == __version__:
        publish(folder, doc)
        prompt_books(folder, doc)
        if "previous" in doc:
            prompt_books(folder / "previous", doc["previous"])
    built = sum(r["status"] == "built" for r in doc["runs"])
    count = sum(c.get("sent", True) for r in doc["runs"] for c in r["calls"])
    print(f"{doc['mode']} · {built}/{len(doc['runs'])} built · {count} calls")
    print(folder.resolve() / "index.html")
    if args.command in {"accept", "verify"}:
        print(f"Acceptance cases: {sum(r['score']['passed'] for r in doc['runs'])}"
              f"/{sum(r['score']['total'] for r in doc['runs'])}")
        for row in doc["runs"]:
            if not row["score"]["ok"]:
                print(row["task"], row["method"], row["evaluation"], row["error"])
        if args.command == "accept" and any(r["score"]["status"] in {"timeout", "error", "not_built"}
                                            for r in doc["runs"]):
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

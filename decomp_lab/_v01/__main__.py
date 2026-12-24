"""Reproducible local entry points. Live inference requires the accept command."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

from .batch import compare
from .evaluation import evaluate
from .examples import cases, examples
from .methods import METHODS
from .provider import Qwen4
from .report import load_review, publish, prompt_books
from .sandbox import resolve_image


def main(argv=None):
    parser = argparse.ArgumentParser(prog="decomp-lab", description="Controlled solver construction")
    cmd = parser.add_subparsers(dest="command", required=True)
    cmd.add_parser("list", help="show registered, versioned methods")
    demo = cmd.add_parser("demo", help="offline viewer with explicitly scripted examples")
    demo.add_argument("--out", type=Path, default=Path("scratch/demo"))
    live = cmd.add_parser("accept", help="3 invented tasks with local Qwen4 and isolated Docker checks")
    live.add_argument("--base-url", default="http://127.0.0.1:18082/v1")
    live.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    live.add_argument("--out", type=Path, required=True)
    verify = cmd.add_parser("verify", help="verify sealed artifacts offline and regenerate the viewer")
    verify.add_argument("out", type=Path)
    args = parser.parse_args(argv)
    if args.command == "list":
        for m in METHODS.values():
            print(f"{m.id:18} v{m.version}  {m.name}  {m.family}")
        return 0
    folder = args.out
    if args.command == "demo" and (folder / "lock.json").exists():
        parser.error("Do not mix demo artifacts and live receipts")
    if args.command == "accept":
        if (folder / "index.html").exists() and not (folder / "lock.json").exists():
            parser.error("Choose a fresh directory for acceptance")
        if not (folder / "evaluation/closed.json").exists():
            resolve_image()
            provider = Qwen4(args.base_url)
            compare(examples(), provider, folder, workers=args.workers, report=print)
            evaluate(examples(), cases(), folder, provider, workers=min(2, args.workers), report=print)
    doc = load_review(None if args.command == "demo" else folder)
    publish(folder, doc)
    prompt_books(folder, doc)
    built = sum(r["status"] == "built" for r in doc["runs"])
    print(f"{doc['mode']} · {built}/{len(doc['runs'])} built · {sum(len(r['calls']) for r in doc['runs'])} calls")
    print(folder.resolve() / "index.html")
    if args.command != "demo":
        print(f"Acceptance cases: {sum(r['score']['passed'] for r in doc['runs'])}"
              f"/{sum(r['score']['total'] for r in doc['runs'])}")
        for row in doc["runs"]:
            if not row["score"]["ok"]:
                print(row["task"], row["method"], row["evaluation"])
        if args.command == "accept" and any(r["score"]["status"] in {"timeout","error","not_built"}
                                            for r in doc["runs"]):
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

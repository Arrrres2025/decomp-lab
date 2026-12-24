"""Method-independent comparison driver and seal verification."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

from . import __version__
from .core import Policy, canonical, digest, sha
from .engine import ContractError, build
from .methods import METHODS
from .protocol import PROMPTS
from .store import Journal, read, write


def lockfile(tasks, registry, policy, identity):
    if not tasks or len({t.id for t in tasks}) != len(tasks):
        raise ContractError("Unique public task IDs are required")
    if not registry or any(key != m.id for key, m in registry.items()):
        raise ContractError("Registry key mismatch")
    root = Path(__file__).parent
    files = [root / f"{name}.py" for name in ("core", "protocol", "engine", "provider", "batch", "store")]
    files += sorted((root / "methods").glob("*.py")) + sorted(root.glob("modular*.py"))
    if identity.get("model") != policy.model:
        raise ContractError("Declared service model differs from the policy")
    caps = identity.get("reported", {})
    declared = [caps[k] for k in ("meta_n_ctx", "max_context", "context_length", "max_context_length",
                                  "n_ctx", "max_model_len") if k in caps]
    if declared and policy.context_window > min(declared):
        raise ContractError("Configured context exceeds the reported model context")
    return dict(format=2, framework=__version__, identity=identity, protocol=policy.manifest(),
                tasks=[asdict(t) for t in tasks], methods=[m.manifest() for m in registry.values()],
                prompts={name: sha(text) for name, text in PROMPTS.items()},
                implementation={p.relative_to(root).as_posix(): sha(p.read_text(encoding="utf-8"))
                                for p in files})


def trial_id(key, repetition):
    # Dots are excluded from registered method identifiers.
    return key if repetition == 1 else f"{key}.rep-{repetition:04d}"


def compare(tasks, provider, folder, *, policy=Policy(), registry=METHODS, workers=1, report=None):
    """Pass provider=None to verify an existing comparison entirely offline."""
    root = Path(folder)
    tasks = list(tasks)
    path = root / "lock.json"
    verifying = provider is None or (root / "closed.json").exists()
    identity = read(path)["identity"] if verifying else provider.identity()
    if not verifying and getattr(provider, "policy", policy) != policy:
        raise ContractError("Provider and batch policies differ")
    def snapshot():
        locked = lockfile(tasks, registry, policy, identity)
        plan = root / "scoring-plan.json"
        locked["scoring_plan_sha256"] = digest(read(plan)) if plan.exists() else None
        return locked

    lock = snapshot()
    jobs = [(task, method, rep) for rep in range(1, policy.repetitions + 1)
            for task in tasks for method in registry.values()]
    if verifying:
        expected = {f"{t.id}/{trial_id(m.id, rep)}" for t, m, rep in jobs}
        actual = {d.relative_to(root / "build").as_posix() for d in (root / "build").glob("*/*") if d.is_dir()}
        if expected != actual:
            raise ContractError("Unexpected or missing method/task directory")
        if canonical(read(path)) != canonical(lock):
            raise ContractError("The public tasks, implementation or protocol changed")
    else:
        write(path, lock)
    lock_hash = digest(lock)

    def one(job):
        task, method, repetition = job
        dest = root / "build" / task.id / trial_id(method.id, repetition)
        journal = Journal(dest / "calls", None if verifying or (dest / "seal.json").exists() else provider)
        record = build(task, method, journal, policy, repetition=repetition)
        journal.finish()
        sealed = {key: val for key, val in record.items() if key != "calls"}
        sealed.update(lock_sha256=lock_hash, trace_sha256=digest(record["calls"]))
        artifact = dest / "seal.json"
        if verifying:
            if canonical(sealed) != canonical(read(artifact)):
                raise ContractError("Build differs from the sealed artifact")
        else:
            write(artifact, sealed)
        if report:
            report(f"{task.id} / {method.id} · {repetition}   {record['status']}   {len(record['calls'])} calls   {record['error']}")
        return record

    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(one, jobs))
    if not verifying and identity != provider.identity():
        raise ContractError("Service identity changed during construction")
    if snapshot() != lock:
        raise ContractError("Method or control drift during construction")
    summary = dict(lock=digest(lock), records=[digest(row) for row in rows])
    if verifying:
        if read(root / "closed.json") != summary:
            raise ContractError("Comparison is incomplete or changed")
    else:
        write(root / "closed.json", summary)
    return rows

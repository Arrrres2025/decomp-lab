"""Method-independent comparison driver and seal verification."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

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
    files += sorted((root / "methods").glob("*.py"))
    return dict(format=1, identity=identity, protocol=policy.manifest(),
                tasks=[asdict(t) for t in tasks], methods=[m.manifest() for m in registry.values()],
                prompts={name: sha(text) for name, text in PROMPTS.items()},
                implementation={p.relative_to(root).as_posix(): sha(p.read_text(encoding="utf-8"))
                                for p in files})


def compare(tasks, provider, folder, *, policy=Policy(), registry=METHODS, workers=1, report=None):
    """Pass provider=None to verify an existing comparison entirely offline."""
    root = Path(folder)
    tasks = list(tasks)
    path = root / "lock.json"
    verifying = provider is None or (root / "closed.json").exists()
    identity = read(path)["identity"] if verifying else provider.identity()
    lock = lockfile(tasks, registry, policy, identity)
    if verifying:
        expected = {f"{t.id}/{key}" for t in tasks for key in registry}
        actual = {d.relative_to(root / "build").as_posix() for d in (root / "build").glob("*/*") if d.is_dir()}
        if expected != actual:
            raise ContractError("Unexpected or missing method/task directory")
        if canonical(read(path)) != canonical(lock):
            raise ContractError("The public tasks, implementation or protocol changed")
    else:
        write(path, lock)
    jobs = [(t, m) for t in tasks for m in registry.values()]

    def one(job):
        task, method = job
        dest = root / "build" / task.id / method.id
        journal = Journal(dest / "calls", None if verifying or (dest / "seal.json").exists() else provider)
        record = build(task, method, journal, policy)
        journal.finish()
        sealed = {key: val for key, val in record.items() if key != "calls"}
        sealed.update(lock_sha256=digest(lock), trace_sha256=digest(record["calls"]))
        artifact = dest / "seal.json"
        if verifying:
            if canonical(sealed) != canonical(read(artifact)):
                raise ContractError("Build differs from the sealed artifact")
        else:
            write(artifact, sealed)
        if report:
            report(f"{task.id} / {method.id}   {record['status']}   {len(record['calls'])} calls   {record['error']}")
        return record

    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(one, jobs))
    if not verifying and identity != provider.identity():
        raise ContractError("Service identity changed during construction")
    if lockfile(tasks, registry, policy, identity) != lock:
        raise ContractError("Method or control drift during construction")
    summary = dict(lock=digest(lock), records=[digest(row) for row in rows])
    if verifying:
        if read(root / "closed.json") != summary:
            raise ContractError("Comparison is incomplete or changed")
    else:
        write(root / "closed.json", summary)
    return rows

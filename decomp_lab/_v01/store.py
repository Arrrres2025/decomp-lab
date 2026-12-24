"""One immutable lock per comparison, one append-only sequence per build/run."""
from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile

from .core import canonical, digest
from .engine import ContractError


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path, obj, *, replace=False):
    """Atomic publication. A competing writer cannot silently replace a receipt."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not replace and path.exists():
        if canonical(read(path)) != canonical(obj):
            raise ContractError(f"Snapshot differs: {path.name}. Select a new output directory.")
        return
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as fp:
        tmp = Path(fp.name)
        json.dump(obj, fp, indent=2, ensure_ascii=False, allow_nan=False)
        fp.write("\n")
        fp.flush()
        os.fsync(fp.fileno())
    try:
        if replace:
            os.replace(tmp, path)
        else:
            os.link(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


class Journal:
    """Replay exact prefixes. An ambiguous interruption is never silently resampled."""
    def __init__(self, folder, provider):
        self.folder, self.send, self.index = Path(folder), provider, 0

        paths = sorted(p.name for p in self.folder.glob("*.json"))
        if paths != [f"{i:04d}.json" for i in range(len(paths))]:
            raise ContractError("Noncontiguous receipt prefix")
        for pending in self.folder.glob("*.pending"):
            if not pending.with_suffix(".json").exists():
                raise ContractError("Unresolved request. Do not silently resample.")

    def __call__(self, request):
        self.folder.mkdir(parents=True, exist_ok=True)
        key = f"{self.index:04d}"
        self.index += 1
        path = self.folder / (key + ".json")
        if path.exists():
            row = read(path)
            if (canonical(request) != canonical(row["request"]) or row["sha256"] != digest(request)
                    or row["response_sha256"] != digest(row["response"])):
                raise ContractError("Receipt mismatch")
            return row["response"]
        if self.send is None:
            raise ContractError("Receipt missing during offline replay")
        pending = self.folder / (key + ".pending")
        try:
            with pending.open("x", encoding="utf-8") as f:
                f.write(digest(request))
        except FileExistsError:
            raise ContractError(f"Unresolved request {key}. Do not silently resample.") from None
        response = self.send(request)
        write(path, dict(request=request, response=response, sha256=digest(request),
                         response_sha256=digest(response)))
        pending.unlink()
        return response

    def finish(self):
        expected = {f"{i:04d}.json" for i in range(self.index)}
        if {p.name for p in self.folder.glob("*.json")} != expected:
            raise ContractError("Unexpected candidate or missing receipt")

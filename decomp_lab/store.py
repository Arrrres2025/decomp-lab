"""One immutable lock per comparison, one append-only sequence per build/run."""
from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile

from .core import canonical, digest
from .engine import ContractError
from .provider import ProviderError, measure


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

    def transact(self, original, policy=None):
        self.folder.mkdir(parents=True, exist_ok=True)
        path = self.folder / f"{self.index:04d}.json"
        self.index += 1
        request = dict(original)
        if path.exists():
            row = read(path)
            budget = row["budget"]
            if policy is not None:
                expected = policy.budget(budget["prompt_tokens"], bool(request.get("tools")),
                                         counter=budget["counter"])
                if canonical(budget) != canonical(expected):
                    raise ContractError("Token budget mismatch")
                request["max_tokens"] = budget["effective"]
            if (canonical(request) != canonical(row["request"]) or row["sha256"] != digest(request)
                    or row["response_sha256"] != digest(row["response"])):
                raise ContractError("Receipt mismatch")
            return row
        if self.send is None:
            raise ContractError("Receipt missing during offline replay")
        budget = measure(self.send, original, policy) if policy is not None else None
        if budget:
            request["max_tokens"] = budget["effective"]
        pending = path.with_suffix(".pending")
        attempt = dict(request=request, sha256=digest(request), budget=budget,
                       sent=not budget or budget["effective"] > 0)
        if not attempt["sent"]:
            return _commit(path, attempt, {"error": "context_overflow"})
        # The request is durably recorded before sending. A second writer must fail.
        with pending.open("x", encoding="utf-8") as f:
            json.dump(attempt, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        try:
            response = self.send(dict(request))
        except ProviderError as exc:
            if exc.status not in (400, 413, 422, 429):
                raise
            # Explicitly refused requests have a known outcome. No implicit resampling.
            response = dict(error=exc.kind, status=exc.status)
        row = _commit(path, attempt, response)
        pending.unlink()
        return row

    def __call__(self, request):
        return self.transact(request)["response"]

    def finish(self):
        expected = {f"{i:04d}.json" for i in range(self.index)}
        if {p.name for p in self.folder.glob("*.json")} != expected:
            raise ContractError("Unexpected candidate or missing receipt")


def _commit(path, attempt, response):
    row = dict(attempt, response=response, response_sha256=digest(response))
    write(path, row)
    return row


def abandon(path):
    """Explicitly count an interrupted request as a failure, never reissue it."""
    path = Path(path)
    if path.suffix != ".pending" or not path.stem.isdecimal() or path.with_suffix(".json").exists():
        raise ContractError("Expected an unresolved pending request")
    attempt = read(path)
    if attempt.get("sent") is not True or attempt.get("sha256") != digest(attempt["request"]):
        raise ContractError("Invalid interrupted request")
    _commit(path.with_suffix(".json"), attempt, {"error": "transport_unknown"})
    path.unlink()

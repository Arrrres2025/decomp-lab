"""Optional module probes on a closed batch. No provider, selection, repair or writes."""
from __future__ import annotations

from .core import digest, sha
from .engine import ContractError
from .report import load_review
from .scorers import dump_cases, grade_code, manifest, text_score


def _module(folder, task, method, repetition, node, kind):
    data = load_review(folder)
    if type(repetition) is not int or repetition < 1 or not data["provenance"].get("build_lock"):
        raise ContractError("Expected a verified v0.2 batch and positive repetition number")
    rows = [r for r in data["runs"] if r.get("repetition") == repetition
            and r["method"] == method and r["task"] == task]
    if len(rows) != 1:
        raise ContractError("Unknown trial")
    row = rows[0]
    if not row.get("modules") or row["artifact_kind"] != kind or not row["seal"]:
        raise ContractError("Expected a sealed modular artifact of the requested kind")
    modules = {m["name"]: m for m in row["modules"]}
    if node not in modules or modules[node]["sha256"] != sha(modules[node]["implementation"]):
        raise ContractError("Unknown or altered module")
    return row, dict(kind="post_seal_probe_v1", lock=data["provenance"]["build_lock"],
                     task=task, method=method, repetition=repetition, node=node,
                     module_sha256=modules[node]["sha256"], artifact_sha256=row["seal"],
                     referenced=node not in row["bindings"]["unused"])


def probe_python(folder, task, method, node, checks, *, repetition=1):
    """Call a named function in the original bound program, using the original typed sandbox."""
    row, result = _module(folder, task, method, repetition, node, "python")
    rule = row["evaluator"]
    if rule not in {"typed_v2", "stable"}:
        raise ContractError("Probes require a typed sandbox")
    result.update(probes_sha256=digest(dump_cases(checks)), rule=manifest(rule),
                  score=grade_code(rule, row["artifact"], node, checks, row["score"]["image"]))
    return result


def probe_text(folder, task, method, node, expected, *, repetition=1):
    """Compare archived node responses, in input order, without asking the model again."""
    row, result = _module(folder, task, method, repetition, node, "prompt_graph")
    if (not isinstance(expected, list) or len(expected) != row["score"]["total"]
            or not all(isinstance(item, str) for item in expected)):
        raise ContractError("Provide one expected string per original input")
    calls = {c["input_index"]: c for c in row["calls"] if c["phase"] == "run" and c["node"] == node}
    records = []
    for index, value in enumerate(expected):
        call = calls.get(index)
        if not call or call["response"].get("error"):
            records.append(dict(index=index, status="unavailable", correct=False))
            continue
        choice = call["response"]["choices"][0]
        raw = choice["message"].get("content")
        valid = choice.get("finish_reason") == "stop" and isinstance(raw, str) and bool(raw.strip())
        correct = valid and text_score("trimmed_exact_v1", raw, value)["correct"]
        records.append(dict(index=index, status="observed" if valid else "invalid",
                            response_sha256=call["response_sha256"], correct=correct))
    result.update(probes_sha256=digest(expected), rule=manifest("trimmed_exact_v1"),
                  records=records, passed=sum(r["correct"] for r in records), total=len(records))
    return result

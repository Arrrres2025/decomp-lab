"""Read-only post-replay diagnostics. No model calls, scoring or candidate selection."""
from __future__ import annotations

import json
import keyword
import re


# Only bracketed identifiers in a specification or the actual system prompt.
# Ignore Markdown links, escaped brackets and array subscripts such as data[key].
_NAME = re.compile(r"(?<![A-Za-z0-9_\\\[])\[([A-Za-z_][A-Za-z0-9_]*)\](?![\[(\]])")


def _python(modules, entry):
    """Count local references even when a caller is itself unreachable."""
    edges = {m["name"]: set(m["references"]).intersection(m["dependencies"]) for m in modules}
    unreferenced = [dict(node=m["name"], target=target)
                    for m in modules for target in m["dependencies"] if target not in edges[m["name"]]]
    reached = set()
    pending = [entry]
    while pending:
        name = pending.pop()
        if name not in reached:
            reached.add(name)
            pending.extend(edges[name])
    return dict(declared=sum(len(m["dependencies"]) for m in modules),
                referenced=sum(map(len, edges.values())), unreferenced=unreferenced,
                helpers=len(modules) - 1, reachable=len(reached) - 1,
                unreachable=sorted(set(edges) - reached))


def _mentions(row, modules, entry):
    """Bracket use is a lexical signal only. Unknown labels are advisory."""
    names = {m["name"] for m in modules}
    dangling, unknown = [], []
    for module in modules:
        node = module["name"]
        sources = {}
        if node != entry:
            call = row["calls"][module["call_index"]]
            if not call["scope"]["full_task"]:
                user = json.loads(call["request"]["messages"][1]["content"])
                sources["description"] = user["task_description"]
        sources["prompt"] = module["implementation"]
        for source, content in sources.items():
            for target in sorted(set(_NAME.findall(content))):
                if target == "original_input" or target in module["dependencies"]:
                    continue
                record = dict(node=node, target=target, source=source)
                if target in names:
                    dangling.append(record)
                elif (target[0].islower() and not keyword.iskeyword(target)):
                    unknown.append(record)
    return dangling, unknown


def _text(row, modules, entry):
    """Check full request equality, never infer delivery from bracket substrings."""
    dangling, unknown = _mentions(row, modules, entry)
    nodes = {m["name"]: dict(node=m["name"], dependencies=list(m["dependencies"]),
                             calls=0, delivered=0) for m in modules}
    # Each execution begins with a leaf receiving the raw input. Reconstruct
    # the entire consumer payload from responses for that same input only.
    originals, outputs = {}, {}
    for call in row["calls"]:
        if call["phase"] != "run" or not call["sent"]:
            continue
        node, index = call["node"], call["input_index"]
        stats = nodes[node]
        stats["calls"] += 1
        if call["response"].get("error"):
            continue
        user = call["request"]["messages"][1]["content"]
        values = outputs.setdefault(index, {})
        deps = stats["dependencies"]
        if not deps:
            originals.setdefault(index, user)
        elif index in originals and all(dep in values for dep in deps):
            parts = [f"[original_input]\n{originals[index]}"]
            parts.extend(f"[{dep}]\n{values[dep]}" for dep in deps)
            if user == "\n\n".join(parts):
                stats["delivered"] += len(deps)
        choice = call["response"]["choices"][0]
        content = choice["message"].get("content")
        if choice["finish_reason"] == "stop" and isinstance(content, str) and content.strip():
            values[node] = content

    declared = sum(len(n["dependencies"]) for n in nodes.values())
    total = row.get("score", {}).get("total")
    return dict(declared=declared, delivered=sum(n["delivered"] for n in nodes.values()),
                expected=declared * total if total is not None else None,
                dangling=dangling, unknown=unknown, nodes=list(nodes.values()))


def _format(row):
    """A multiline mismatch is a review cue, never a finding of correctness."""
    score = row.get("score", {})
    records = score.get("records")
    extra = None
    if row.get("evaluator") == "trimmed_exact_v1" and records:
        extra = sum(not r["error"] and not r["strict_correct"] and
                    sum(bool(line.strip()) for line in r["raw"].splitlines()) >= 2
                    for r in records)
    return dict(submission=row.get("format_mode") or None, strict=row.get("strict_format"),
                primary=score.get("passed"), exact=score.get("strict_passed"),
                total=score.get("total"), extra_text=extra)


def _conflicting_declarations(row):
    """Inspect all declarations returned before rejection, including the last reply.

    The interpreter stops at its first conflict. Other mismatches in that same
    reply are observations only. They are never scheduled, merged or selected.
    """
    from .modular import _object
    from .protocol import split_submission
    seen, issues = {}, []
    for call in row["calls"]:
        if call["phase"] != "build" or call["role"] != "solve_module":
            continue
        # The verified conflict outcome implies each such response was parsed
        # successfully by the original interpreter.
        raw = call["response"]["choices"][0]["message"]["content"]
        _, source = split_submission(raw)
        obj, _, _ = _object(source, "compatible")
        for target, description in obj["calls"].items():
            first, original = seen.setdefault(target, (call["index"], description))
            if original != description:
                issues.append(dict(node=call["node"], target=target, first=first,
                                   second=call["index"], original=original, repeated=description))
    return issues


def inspect_run(row):
    """Return observational fields for a verified review row, retaining zero denominators."""
    result = {"python": None, "text": None, "format": _format(row)}
    if (row["status"] == "failed" and row.get("artifact_kind") == "prompt_graph"
            and row.get("error") == "InvalidOutput: Conflicting text module definitions"):
        result["conflicts"] = _conflicting_declarations(row)
    if row["status"] == "built" and row.get("modules") and row.get("bindings"):
        modules, entry = row["modules"], row["bindings"]["entry"]
        if row["artifact_kind"] == "python":
            result["python"] = _python(modules, entry)
        elif row["artifact_kind"] == "prompt_graph":
            result["text"] = _text(row, modules, entry)
    return result

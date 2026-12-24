"""Evaluation-side routing. Rule names are attached to tasks, never to methods."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import inspect
from collections.abc import Callable
from pathlib import Path
import re

from . import sandbox
from .benchmarks import BBH, bbeh_official, bigcodebench
from .benchmarks.bbh_scoring import _answer, _last, score_bbh
from .benchmarks.typed import encode as dump_cases, decode as load_cases

__all__ = ["text_score", "grade_code", "resolve_image", "manifest", "dump_cases", "load_cases",
           "register", "Scorer"]


@dataclass(frozen=True)
class Scorer:
    """Trusted module-level callbacks. Registration is explicit on both run and replay."""
    version: str
    score: Callable
    image: Callable | None = None  # Omit for a text scorer.

    def provenance(self):
        callbacks = {"score": self.score}
        if self.image is not None:
            callbacks["image"] = self.image
        result = {}
        for key, fn in callbacks.items():
            if (not inspect.isfunction(fn) or fn.__closure__ or fn.__name__ == "<lambda>"
                    or not inspect.getsourcefile(fn)):
                raise ValueError("A scorer must be a versioned module-level Python function")
            data = Path(inspect.getsourcefile(fn)).read_bytes()
            result[key] = dict(symbol=fn.__module__ + "." + fn.__qualname__,
                               module_sha256=sha256(data).hexdigest())
        return result


_CUSTOM: dict[str, Scorer] = {}


def register(rule: str, scorer: Scorer):
    """Register reviewed Python code, never import code named in a receipt."""
    if (not re.fullmatch(r"custom:[a-z][a-z0-9_]*", rule) or rule in _CUSTOM
            or not isinstance(scorer, Scorer) or not scorer.version):
        raise ValueError("Expected a new custom:<name> rule with a version")
    scorer.provenance()
    _CUSTOM[rule] = scorer


def _compatible_bbh(family, question, raw):
    """Old compat.prepare policy, without looking at any answer key or selecting from guesses."""
    line = _last([s.strip() for s in raw.splitlines() if s.strip()])
    if not line or _answer(family, line) is not None:
        return raw, "unchanged"
    clean = line.replace("**", "").replace("__", "").strip().removesuffix(".").strip()
    short = re.sub(r"(?i)^(?:\d+[.)]\s*)?(?:final(?:\s+answer)?|answer)\s*:\s*", "", clean)
    if "option letter" not in BBH[family]:
        if _answer(family, short) is not None:
            return short, "explicit_final"
        return raw, "unresolved"
    choices = re.findall(r"(?m)^\(([A-Z])\)[ \t]+(.*)$", question)
    options = dict(choices)
    if len(options) != len(choices):
        return raw, "unresolved"
    match = re.fullmatch(r"\(\s*([A-Za-z])\s*\)(?:\s+(.+))?|([a-zA-Z])", short)
    if not match:
        return raw, "unresolved"
    letter = (match[1] or match[3]).upper()
    if question and letter not in options:
        return raw, "unresolved"
    if match[2]:
        if (letter not in options or
                match[2].casefold().split() != options[letter].casefold().split()):
            return raw, "unresolved"
        return f"({letter})", "letter_and_verbatim_option"
    return f"({letter})", "explicit_final" if short != clean else "spacing"


def text_score(rule, raw, expected, *, question=""):
    """Primary score and diagnostic whole-response exact match, using the same frozen response."""
    if not isinstance(expected, str) or not isinstance(raw, str):
        raise ValueError("Text evaluation expects strings")
    strict = raw.strip() == expected
    if rule in _CUSTOM and _CUSTOM[rule].image is None:
        result = _CUSTOM[rule].score(raw, expected, question=question)
        if (type(result.get("correct")) is not bool or not isinstance(result.get("answer"), str)
                or set(result) - {"correct", "answer", "normalization", "parse_failed"}):
            raise ValueError("Invalid text scorer result")
        return dict(result, strict_correct=strict)
    if rule in ("auto", "trimmed_exact_v1"):
        return dict(correct=strict, strict_correct=strict, answer=raw.strip(), normalization="trim")
    if rule == "bbeh":
        answer = bbeh_official.preprocess_sample(raw)
        official = bbeh_official.evaluate_correctness(raw, expected)
        return dict(correct=bool(answer.strip()) and bool(official), strict_correct=strict,
                    answer=answer, normalization="bbeh_official", official_correct=bool(official),
                    parse_failed=not answer.strip())
    if rule.startswith("bbh:") and rule[4:] in BBH:
        family = rule[4:]
        body, norm = _compatible_bbh(family, question, raw)
        result = score_bbh(family, body, expected)
        return dict(correct=result["correct"], strict_correct=strict,
                    answer=result["answer"] or "", normalization=norm,
                    parse_failed=result["parse_failed"],
                    last_line_correct=score_bbh(family, raw, expected)["strict_correct"])
    raise ValueError(f"Unsupported text rule {rule}")


def _bcb(rule):
    match = re.fullmatch(r"bigcodebench:(0|[1-9][0-9]{0,3})", rule)
    if not match:
        raise ValueError(f"Unsupported grading rule {rule}")
    return int(match[1])


def resolve_image(rule):
    if rule in _CUSTOM and _CUSTOM[rule].image is not None:
        return sandbox.resolve_image(_CUSTOM[rule].image())
    if rule in ("auto", "typed_v2"):
        return sandbox.resolve_image()
    if rule == "stable":
        return sandbox.resolve_image("python:3.12-slim-bookworm")
    pinned = bigcodebench.image_for(_bcb(rule))
    if sandbox.resolve_image(pinned) != pinned:
        raise RuntimeError("Mismatched BigCodeBench image")
    return pinned


def grade_code(rule, source, entry, inputs, image):
    if rule in _CUSTOM and _CUSTOM[rule].image is not None:
        if not sandbox.IMAGE_ID.fullmatch(image):
            raise ValueError("Immutable image ID required")
        result = _CUSTOM[rule].score(source, entry, inputs, image)
        if (result.get("program_sha256") != sha256(source.encode()).hexdigest()
                or result.get("image") != image or result.get("total") != len(inputs)
                or result.get("status") not in ("pass", "fail", "timeout", "error")
                or type(result.get("passed")) is not int or not 0 <= result["passed"] <= len(inputs)
                or result.get("ok") is not (result["status"] == "pass")
                or (result["ok"] and result["passed"] != len(inputs))):
            raise ValueError("Invalid isolated scorer receipt")
        return result
    if rule in ("auto", "typed_v2", "stable"):
        if rule == "stable" and any(case.get("preserve_args") is not True for case in inputs):
            raise ValueError("Stable scoring always checks for input mutation")
        return sandbox.grade_python(source, entry, inputs, image)
    return bigcodebench.grade(_bcb(rule), source, entry, inputs, image)


def manifest(rule):
    """Hashes of evaluator, scripts and specifications. Offline verification never needs Docker."""
    root = Path(__file__).parent
    files = [Path(__file__), root / "sandbox.py"]
    files += sorted((root / "benchmarks").glob("*.py"))
    files += sorted((root / "benchmarks").glob("*.json"))
    rules = {"auto": "text:trimmed_exact_v1;python:typed_v2", "trimmed_exact_v1": "trimmed_exact_v1",
             "typed_v2": "typed_v2", "stable": "stable_whole_typed_v2",
             "bbeh": "bbeh_official_80d12ca916b7158f22293fcf3144f4d3d854d4be"}
    custom = {}
    if rule in _CUSTOM:
        name = _CUSTOM[rule].version
        custom = _CUSTOM[rule].provenance()
    elif rule in rules:
        name = rules[rule]
    elif rule.startswith("bbh:") and rule[4:] in BBH:
        name = "bbh_last_line_compat_v2"
    else:
        bigcodebench.image_for(_bcb(rule))
        name = "bigcodebench_complete_0.1.4_seed0"
    return dict(rule=rule, version=name, custom=custom, files={
        path.relative_to(root).as_posix(): sha256(path.read_bytes()).hexdigest() for path in files
    })

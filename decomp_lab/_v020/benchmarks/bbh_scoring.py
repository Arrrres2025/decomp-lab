"""Shared BBH final-answer scoring. The parser never receives the gold label."""
import re
from . import BBH

_LABELS = {
    "boolean_expressions": ("True", "False"),
    "causal_judgement": ("Yes", "No"),
    "formal_fallacies": ("valid", "invalid"),
    "navigate": ("Yes", "No"),
    "sports_understanding": ("yes", "no"),
    "web_of_lies": ("Yes", "No"),
}
_WRAPS = (("**", "**"), ("__", "__"), ("`", "`"), ("$$", "$$"), ("$", "$"),
          (r"\(", r"\)"), (r"\[", r"\]"), (r"\boxed{", "}"))
_BLOCKS = {r"\]": r"\[", "$$": "$$", "```": "```"}


def _last(lines):
    if not lines:
        return ""
    value = lines[-1]
    if value in _BLOCKS:
        # Only unwrap a standalone one-line block, never scan earlier reasoning.
        if len(lines) < 3 or lines[-3] != _BLOCKS[value]:
            return ""
        value = lines[-2]
    for _ in range(6):
        for left, right in _WRAPS:
            if value.startswith(left) and value.endswith(right) and len(value) > len(left)+len(right):
                value = value[len(left):-len(right)].strip()
                break
        else:
            break
    return value


def _answer(family, value):
    if not value:
        return None
    if "option letter" in BBH[family]:
        match = re.fullmatch(r"\(([a-zA-Z])\)|([a-zA-Z])", value)
        return f"({(match[1] or match[2]).upper()})" if match else None
    if family in _LABELS:
        return next((v for v in _LABELS[family] if v.casefold() == value.casefold()), None)
    if family in {"object_counting", "multistep_arithmetic_two"}:
        if len(value) < 64 and re.fullmatch(r"[+-]?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)", value):
            return str(int(value.replace(",", "")))
        return None
    if family == "dyck_languages":
        symbols = "".join(value.split())
        return " ".join(symbols) if symbols and set(symbols) <= set(")]}>") else None
    if family == "word_sorting":
        return " ".join(value.split())
    raise ValueError(f"Missing answer type for {family}")


def score_bbh(family: str, raw: str, expected: str) -> dict:
    """Grade only supplied outputs. Keep build/run failures separate in the caller."""
    if family not in BBH or not isinstance(expected, str) or not expected.strip():
        raise ValueError("Expected a known BBH family and a nonempty gold label")
    lines = [v.strip() for v in raw.splitlines() if v.strip()] if isinstance(raw, str) else []
    answer = _answer(family, _last(lines))
    strict = bool(lines and lines[-1] == expected)
    correct = strict or answer == expected
    return dict(answer=answer, correct=correct, strict_correct=strict,
                format_only=correct and not strict, parse_failed=answer is None and not strict)

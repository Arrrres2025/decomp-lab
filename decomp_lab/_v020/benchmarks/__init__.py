"""Explicit one-based sample selection. Only Task.public is visible to builders."""
from __future__ import annotations

import ast
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import pickle
import re

from ..core import Task

HERE = Path(__file__).parent
BBH = json.loads((HERE / 'bbh.json').read_text(encoding="utf-8"))
BBEH = json.loads((HERE / 'bbeh.json').read_text(encoding="utf-8"))
BCB_FILE = "v0.1.4-00000-of-00001.parquet"
BCB_SHA = "d9a4965821c9507ebdfb551c288656b2d5fe553234f5183044333ca8a4018267"


def _positions(data, indices):
    positions = list(indices)
    if (not positions or any(type(i) is not int or i < 1 or i > len(data) for i in positions)
            or len(set(positions)) != len(positions)):
        raise ValueError("Expected distinct one-based positions in range")
    return [(i, data[i - 1]) for i in positions]


def _questions(path, indices):
    blob = path.read_bytes()
    rows = json.loads(blob)["examples"]
    cases = []
    for position, row in _positions(rows, indices):
        if not all(type(row.get(k)) is str and row[k].strip() for k in ("input", "target")):
            raise ValueError(f"Missing question or reference at {position}")
        cases.append(dict(args=[row["input"]], expected=row["target"], position=position,
                          dataset_sha256=sha256(blob).hexdigest()))
    return cases


def load_bbh(root, family: str, indices):
    """Project BBH prompts and last-line scoring. No CoT examples are supplied."""
    if family not in BBH:
        raise ValueError("Unknown BBH family")
    desc, output = re.split(r" (?=Return only |On the final line )", BBH[family], maxsplit=1)
    public = dict(task_description=desc, inputs={"question": "One original question as text."},
                  expected_output="You may explain your solution before the final line. " + output)
    task = Task("bbh_" + family, "BBH · " + family, "text", public, evaluator="bbh:" + family)
    return task, _questions(Path(root) / "BBH" / "bbh" / (family + ".json"), indices)


def load_bbeh(root, family: str, indices):
    """Full-split BBEH. Keep the protocol free of hand-supplied answer examples."""
    if family not in BBEH:
        raise ValueError("Unknown BBEH family")
    public = dict(task_description=BBEH[family], inputs={"question": "One original question as text."},
                  expected_output='Give the final answer after the literal prefix "The answer is:" '
                                  'in plain text. For a single-choice question, return only the option letter.')
    task = Task("bbeh_" + family, "BBEH · " + family, "text", public, evaluator="bbeh")
    folder = Path(root) / "BBEH" / "bbeh" / "benchmark_tasks" / ("bbeh_" + family)
    return task, _questions(folder / "task.json", indices)


def load_bigcodebench(root, number: int):
    """Load only the public Complete stub. Tests live inside the pinned evaluator image."""
    from .bigcodebench import image_for
    image_for(number)
    try:
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise RuntimeError("Reading the BigCodeBench source parquet requires pyarrow") from exc
    path = Path(root) / "BigCodeBench" / "source" / BCB_FILE
    if sha256(path.read_bytes()).hexdigest() != BCB_SHA:
        raise ValueError("Expected the pinned BigCodeBench v0.1.4 parquet")
    uid = f"BigCodeBench/{number}"
    table = pq.read_table(path, columns=["task_id", "complete_prompt"], filters=[("task_id", "=", uid)])
    row, = table.to_pylist()
    src = row["complete_prompt"]
    # Same extraction as the validated study/fp/specs.py:bigcodebench_spec.
    tree = ast.parse(src)
    fn = tree.body[-1] if tree.body else None
    if (not isinstance(fn, ast.FunctionDef) or fn.decorator_list
            or len(fn.body) != 1 or not ast.get_docstring(fn)):
        raise ValueError("Expected Complete prompt with a public docstring stub")
    lines = src.splitlines(keepends=True)
    tail = f" -> {ast.unparse(fn.returns)}" if fn.returns else ""
    public = dict(task_description="".join(lines[fn.lineno - 1:]),
                  function_header=f"def {fn.name}({ast.unparse(fn.args)}){tail}:",
                  expected_output="Return values and observable behavior specified by the public docstring.",
                  module_preamble="".join(lines[:fn.lineno - 1]))
    task = Task(f"bigcodebench_{number}", uid, "python", public, evaluator=f"bigcodebench:{number}")
    # One submission, one pass/fail observation for the entire native unit-test suite.
    return task, [dict(task_id=uid, prompt_sha256=sha256(src.encode()).hexdigest())]


class _DataOnly(pickle.Unpickler):
    def find_class(self, module, name):
        raise pickle.UnpicklingError("Only builtin data records are permitted")


def load_stable(root, number: int, *, split: str, indices):
    """Pin inputs, reject executable pickle globals and select only whole-task endpoints."""
    if split not in ("check", "test") or type(number) is not int or not 1 <= number <= 16:
        raise ValueError("Specify a stable task 1..16 and split check or test")
    pins = json.loads((HERE / "stable_pins.json").read_bytes())

    def checked(name):
        data = (Path(root) / name).read_bytes()
        if sha256(data).hexdigest() != pins[name]:
            raise ValueError(f"Modified stable task data: {name}")
        return data

    tag = f"{number:02d}"
    protocol = json.loads(checked("client/protocol.json"))
    public = json.loads(protocol[tag + "-direct"][1]["content"])
    bank = json.loads(checked("bank/index.json"))[str(number)]
    blob = gzip.decompress(checked("bank/" + tag + ".pkl.gz"))
    if sha256(blob).hexdigest() != bank["sha"]:
        raise ValueError("Stable bank fingerprint mismatch")
    rows = _DataOnly(io.BytesIO(blob)).load()[split]
    if len(rows) != (128 if split == "check" else 640):
        raise ValueError("Unexpected stable split size")
    task = Task("stable_" + tag, "Stable · " + tag, "python", public, evaluator="stable")
    return task, [dict(args=[row[0]], expected=row[-1], preserve_args=True,
                       position=i, split=split, dataset_sha256=bank["sha"])
                  for i, row in _positions(rows, indices)]

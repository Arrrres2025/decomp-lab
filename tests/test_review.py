"""Offline comparisons, mutation tests, and export checks. No network."""
from __future__ import annotations

from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from decomp_lab.__main__ import main
from decomp_lab.audit import review
from decomp_lab.batch import compare
from decomp_lab.core import Policy, Task
from decomp_lab.demo import Script
from decomp_lab.engine import ContractError
from decomp_lab.evaluation import evaluate
from decomp_lab.examples import examples
from decomp_lab.methods import METHODS
from decomp_lab.report import html, load_review
from decomp_lab.store import Journal, read, write


class Fake(Script):
    def identity(self):
        return {"model": "qwen4", "fixture": True}


class Sealing(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.tasks = examples()[:1]
        self.registry = {"direct": METHODS["direct"]}
        self.cases = {"codes": [dict(args=["Z B Z"], expected="B|Z")]}
        self.trial = Fake(["[Working Notes]\nsecret scratch\n[Solution]\nSort all codes.", "wrong"])

    def compare(self, provider=None, **extra):
        return compare(self.tasks, provider, self.folder, registry=self.registry, **extra)

    def test_replay_and_first_score(self):
        original = self.compare(self.trial)
        self.assertEqual(original, self.compare())
        scored = evaluate(self.tasks, self.cases, self.folder, self.trial, registry=self.registry)
        row, = scored
        self.assertEqual(row["score"]["status"],"fail")
        self.assertEqual(row["calls"][1]["request"]["messages"],
                         [{"role":"system","content":"Sort all codes."}, {"role":"user","content":"Z B Z"}])
        self.assertEqual(scored, evaluate(self.tasks, self.cases, self.folder, registry=self.registry))
        self.assertEqual(original, self.compare(Fake([])))
        self.cases["codes"][0]["expected"] = "wrong"
        with self.assertRaises(ContractError):
            evaluate(self.tasks, self.cases, self.folder, registry=self.registry)

    def test_reject_changed_implementation_and_policy(self):
        self.compare(self.trial)
        with self.assertRaises(ContractError):
            self.compare(policy=Policy(max_tokens=25))
        lock = self.folder / "lock.json"
        obj = read(lock)
        obj["implementation"]["methods/direct.py"] = "changed"
        write(lock, obj, replace=True)
        with self.assertRaises(ContractError):
            self.compare(Fake([]))

    def test_reject_changed_program(self):
        self.compare(self.trial)
        path = self.folder / "build/codes/direct/seal.json"
        write(path, dict(read(path), artifact="tampered"), replace=True)
        with self.assertRaises(ContractError):
            self.compare(Fake([]))

    def test_reject_changed_response(self):
        self.compare(self.trial)
        path = self.folder / "build/codes/direct/calls/0000.json"
        write(path, dict(read(path), response={}), replace=True)
        with self.assertRaises(ContractError):
            self.compare(Fake([]))

    def test_no_candidate_after_close(self):
        self.compare(self.trial)
        path = self.folder / "build/codes/direct/calls/0000.json"
        path.unlink()
        with self.assertRaises(ContractError):
            self.compare(Fake([]))

    def test_no_ambiguous_resend(self):
        def fail(request):
            raise TimeoutError()
        with self.assertRaises(TimeoutError):
            Journal(self.folder, fail)({"attempt":1})
        with self.assertRaises(ContractError):
            Journal(self.folder, fail)

    def test_no_holes(self):
        write(self.folder / "0001.json", {})
        with self.assertRaises(ContractError):
            Journal(self.folder, None)

    def test_undeclared_inputs(self):
        with self.assertRaises(ValueError):
            Task("leaked", "bad", "text", dict(self.tasks[0].public, gold=1))

    def test_failed_build_stays_in_denominator(self):
        self.compare(Fake(["no boundary"]))
        rows = evaluate(self.tasks, self.cases, self.folder, Fake([]), registry=self.registry)
        self.assertEqual(rows[0]["score"], dict(ok=False, passed=0,total=1,status="not_built"))
        self.assertEqual(len(rows[0]["calls"]), 1)


class Review(unittest.TestCase):
    def test_demo_export(self):
        with TemporaryDirectory() as temp, redirect_stdout(StringIO()):
            self.assertEqual(main(["list"]), 0)
            self.assertEqual(main(["demo","--out",temp]),0)
            root=Path(temp)
            doc=read(root / "review.json")
            self.assertEqual(doc["mode"],"demo")
            self.assertEqual(len(doc["runs"]),21)
            self.assertEqual(sum(len(r["calls"]) for r in doc["runs"]),57)
            for key in METHODS:
                self.assertIn("**system**", (root / f"prompts/{key}.md").read_text(encoding="utf-8"))
            self.assertNotIn("__DATA__", (root / "index.html").read_text(encoding="utf-8"))

    def test_embedded_data_is_not_executable(self):
        data = load_review()
        data["runs"][0]["artifact"] = "</script><script>alert(15)</script>"
        self.assertNotIn(data["runs"][0]["artifact"], html(data))

    def test_matrix_and_request_audit(self):
        rows = load_review()["runs"]
        for change in ("temperature", "id", "drop", "duplicate"):
            sample = deepcopy(rows)
            if change == "temperature":
                sample[0]["calls"][0]["request"]["temperature"] = 0.8
            elif change == "id":
                sample[0]["calls"][0]["response"]["model"] = "alternate"
            elif change == "drop":
                sample.pop()
            else:
                sample.append(sample[0])
            with self.assertRaises(ContractError):
                review("demo",sample,examples(),METHODS)

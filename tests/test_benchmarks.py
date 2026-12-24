"""Offline evaluator contracts. Temporary fixtures contain no published benchmark examples."""
from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from decomp_lab import scorers
from decomp_lab.benchmarks import bigcodebench, load_bbh, load_bbeh, load_stable
from decomp_lab.benchmarks.typed import fingerprint


def lowercase(raw, expected, *, question):
    return dict(answer=raw.lower(), correct=raw.lower() == expected.lower())


class Scorers(unittest.TestCase):
    def test_family_normalization_and_strict_both_recorded(self):
        rule = "bbh:logical_deduction_three_objects"
        question = "Choose an object.\n(A) red\n(B) blue"
        for reply in ["analysis\n(A)", "a", "2. **Final Answer**: (A)", "(A) red"]:
            result = scorers.text_score(rule, reply, "(A)", question=question)
            self.assertTrue(result["correct"], reply)
            self.assertFalse(result["strict_correct"])
        for reply in ["(A) blue", "(A) or (B)", "I might pick (A)", "(A)\nActually unsure"]:
            self.assertFalse(scorers.text_score(rule, reply, "(A)", question=question)["correct"])
        self.assertFalse(scorers.text_score("auto", "analysis\n(A)", "(A)")["correct"])
        self.assertTrue(scorers.text_score("bbh:object_counting", "1,200", "1200")["correct"])

    def test_bbeh_official(self):
        for reply, target in [(r"Notes. The final answer is: \boxed{4}.", "4"),
                              ("The answer is: A", "(a)"), ("The answer is: 2.0", "2")]:
            score = scorers.text_score("bbeh", reply, target)
            self.assertTrue(score["correct"] and score["official_correct"])
            self.assertFalse(score["strict_correct"])
        self.assertFalse(scorers.text_score("bbeh", "The answer is: B", "(a)")["correct"])
        with self.assertRaises(ValueError):
            scorers.text_score("unregistered", "X", "X")

    def test_typed_serialization_round_trip(self):
        item = [{1: [("x", 0)], "k": {1, 2}, (7,): frozenset({3})}, False, None]
        cases = {"a": [dict(args=item, expected={"$decomp_value": "x", "a": 0})]}
        wire = scorers.dump_cases(cases)
        restored = scorers.load_cases(json.loads(json.dumps(wire, sort_keys=True)))
        self.assertEqual(cases, restored)
        self.assertIsInstance(restored["a"][0]["args"][0][1][0], tuple)
        self.assertEqual(fingerprint({"x": 1, 2: False}), fingerprint({2: False, "x": 1}))
        for a, b in [([1], (1,)), (False, 0), (1, 1.0), ({1}, [1]), ({1: 1}, {"1": 1})]:
            self.assertNotEqual(fingerprint(a), fingerprint(b))
        with self.assertRaises(ValueError):
            scorers.dump_cases(float("nan"))
        with self.assertRaises(ValueError):
            scorers.load_cases({"$decomp_value": "unknown", "items": []})

    def test_unregistered_or_mutable_scorer(self):
        for bad in ["bbh:invented", "bigcodebench:101", "bigcodebench:1140", "custom:unknown"]:
            with self.assertRaises(ValueError):
                scorers.manifest(bad)
        with self.assertRaises(ValueError):
            scorers.register("auto", scorers.Scorer("1", lowercase))
        with self.assertRaises(ValueError):
            scorers.register("custom:bad", scorers.Scorer("1", lambda a, b: True))
        with patch.dict(scorers._CUSTOM, {}):
            rule = "custom:lowercase"
            scorers.register(rule, scorers.Scorer("1", lowercase))
            self.assertTrue(scorers.text_score(rule, "RED", "red")["correct"])
            self.assertIn("module_sha256", scorers.manifest(rule)["custom"]["score"])
            with self.assertRaises(ValueError):
                scorers.register(rule, scorers.Scorer("2", lowercase))

    def test_bcb_native_receipt_routing(self):
        self.assertEqual(bigcodebench.image_for(111), bigcodebench.COMPAT)
        self.assertEqual(bigcodebench.image_for(905), bigcodebench.READY)
        example = [dict(task_id="BigCodeBench/905", prompt_sha256="1" * 64)]
        with self.assertRaises(ValueError):
            scorers.grade_code("bigcodebench:905", "pass", "task_func", example, bigcodebench.COMPAT)
        with patch.object(scorers.sandbox, "exchange", return_value=(
            b'BCBROW {"task_id":"BigCodeBench/905","status":"pass","source":"wrong"}\n', 0
        )) as exchange:
            row = scorers.grade_code("bigcodebench:905", "pass", "task_func", example, bigcodebench.READY)
            self.assertEqual(row["status"], "error")
            command, _, packet, _ = exchange.call_args.args
            self.assertIn("--network=none", command)
            self.assertIn("--pull=never", command)
            self.assertEqual(set(json.loads(packet)), {"task_id", "source", "prompt_sha256"})

    def test_stable_requires_pinned_bank_and_mutation_check(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "client"
            path.mkdir()
            (path / "protocol.json").write_text("{}")
            with self.assertRaises(ValueError):
                load_stable(folder, 1, split="check", indices=[1])
        with self.assertRaises(ValueError):
            scorers.grade_code("stable", "pass", "f", [{"args": [], "expected": 1}], "sha256:" + "0"*64)

    def test_public_spec_does_not_include_runtime_inputs(self):
        blob = dict(examples=[dict(input=f"private question {i}", target="private label") for i in range(3)])
        family = "boolean_expressions"
        with TemporaryDirectory() as folder:
            for reader, rel in [(load_bbh, "BBH/bbh/boolean_expressions.json"),
                                (load_bbeh, "BBEH/bbeh/benchmark_tasks/bbeh_boolean_expressions/task.json")]:
                path = Path(folder) / rel
                path.parent.mkdir(parents=True)
                path.write_text(json.dumps(blob))
                task, cases = reader(folder, family, [3, 1])
                self.assertNotIn("private", json.dumps(task.public))
                self.assertEqual([c["args"][0] for c in cases], ["private question 2", "private question 0"])
                for invalid in [[], [0], [1, 1], [4], [True]]:
                    with self.assertRaises(ValueError):
                        reader(folder, family, invalid)
                lock = scorers.manifest(task.evaluator)
                self.assertIn("benchmarks/bbh_scoring.py", lock["files"])
                self.assertIn("benchmarks/bbeh_official.py", lock["files"])


if __name__ == "__main__":
    unittest.main()

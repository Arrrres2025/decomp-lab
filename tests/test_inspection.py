"""Offline reports, independent module probes and comparison boundaries."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from decomp_lab.__main__ import main
from decomp_lab.core import Policy
from decomp_lab.diagnostics import probe_python, probe_text
from decomp_lab.engine import ContractError
from decomp_lab.report import combine
from decomp_lab.store import read, write

BASE = Path(__file__).resolve().parents[1]
BASIC = BASE / "acceptance"
MULTI = BASE / "acceptance-composite"


class Inspection(unittest.TestCase):
    def test_published_policy_matches_paired_controls(self):
        config = read(BASE / "docs/policy.example.json")
        self.assertEqual(Policy(**config), Policy())
        self.assertEqual(Policy(**config).manifest(), read(BASIC / "lock.json")["protocol"])

    def test_union_preserves_original_failures_and_sources(self):
        doc = combine([BASIC, MULTI])
        self.assertEqual(len(doc["runs"]), 35)
        self.assertEqual(len(doc["provenance"]["batches"]), 2)
        self.assertEqual(sum(len(r["calls"]) for r in doc["runs"]), 155)
        bad, = [r for r in doc["runs"] if r["status"] != "built"]
        self.assertEqual((bad["task"], bad["method"]), ("ledger", "parsel"))
        self.assertEqual(bad["score"]["status"], "not_built")

    def test_reject_duplicate_or_changed_batch(self):
        with self.assertRaisesRegex(ContractError, "overlap"):
            combine([BASIC, BASIC])
        with self.assertRaisesRegex(ContractError, "v0.2"):
            combine([BASE / "legacy/v01/acceptance", BASIC])
        with TemporaryDirectory() as root:
            obj = deepcopy(read(BASIC / "lock.json"))
            obj["protocol"]["temperature"] = 1.0
            write(Path(root) / "lock.json", obj)
            with self.assertRaises(SystemExit), patch("sys.stderr"):
                main(["combine", str(BASIC), str(MULTI), "--out", root])

    def test_local_module_uses_original_program_and_image(self):
        before = read(BASIC / "evaluation/closed.json")
        cases = [dict(args=[None, 0], expected=False)]
        with patch("decomp_lab.diagnostics.grade_code", return_value={"status":"pass"}) as grader:
            rec = probe_python(BASIC, "streak", "parsel", "qualifies", cases)
            rule, source, entry, probes, image = grader.call_args.args
            self.assertEqual((rule, entry, probes), ("typed_v2", "qualifies", cases))
            self.assertIn("def longest_streak", source)
            self.assertEqual(image, read(BASIC / "evaluation/lock.json")["images"][rule])
            self.assertTrue(rec["referenced"])
            with self.assertRaises(ContractError):
                probe_python(BASIC, "streak", "direct", "qualifies", cases)
            with self.assertRaises(ContractError):
                probe_python(BASIC, "streak", "parsel", "unknown", cases)
            self.assertEqual(grader.call_count, 1)
        self.assertEqual(before, read(BASIC / "evaluation/closed.json"))

    def test_text_probe_reads_archived_node_only(self):
        with patch("decomp_lab.provider.LocalChat.__call__", side_effect=AssertionError):
            rec = probe_text(MULTI, "ledger", "code_as_policies", "main", ["leo=8;maya=-8|0", "|0"])
            self.assertEqual(rec["passed"], 2)
            with self.assertRaises(ContractError):
                probe_text(MULTI, "ledger", "code_as_policies", "main", ["|0"])
            with self.assertRaises(ContractError):
                probe_text(MULTI, "ledger", "parsel", "main", ["", ""])

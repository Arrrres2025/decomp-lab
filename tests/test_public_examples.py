"""Exercise the public quick start with just the Python standard library."""

import json
from pathlib import Path
import subprocess
import sys
import unittest

from decomp_lab.examples import examples
from decomp_lab.methods import METHODS

ROOT = Path(__file__).resolve().parents[1]


def example_command(module, *args):
    return subprocess.run(
        [sys.executable, "-B", "-S", "-m", "examples." + module, *args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout


class PublicExamples(unittest.TestCase):
    def test_default_covers_every_registered_method_and_task(self):
        doc = json.loads(example_command("try_methods", "--json"))
        self.assertEqual(doc["mode"], "scripted")
        expected = {(key, t.id) for key in METHODS for t in examples()}
        self.assertEqual(len(doc["runs"]), len(expected))
        self.assertEqual({(r["method"], r["task"]) for r in doc["runs"]}, expected)
        for row in doc["runs"]:
            self.assertTrue(row["seal"], row["error"])
            self.assertTrue(row["calls"])
            for call in row["calls"]:
                self.assertTrue(call["request"]["messages"])
                self.assertIn("response", call)

    def test_selected_flows_keep_their_own_step_order(self):
        table = example_command("try_methods", "parsel", "code_as_policies", "--task", "span")
        self.assertIn("plan_modules -> bounds -> span -> compose", table)
        self.assertIn("span -> bounds -> compose", table)
        self.assertIn("Built 2/2", table)

    def test_temporary_registration(self):
        self.assertIn("route -> answer -> deliver", example_command("one_question"))


if __name__ == "__main__":
    unittest.main()

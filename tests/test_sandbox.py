"""Strictly synthetic smoke tests. Real Docker tests use an existing image only."""

import hashlib
import json
import subprocess
import unittest
from unittest.mock import patch

from decomp_lab import sandbox

IMAGE = "sha256:" + "1" * 64
CASES = [{"args": [[1, 2, 5]], "expected": 4}]


class TestHost(unittest.TestCase):
    def test_only_local_image_id(self):
        with patch.object(subprocess, "run") as run:
            run.return_value.stdout = IMAGE + "\n"
            self.assertEqual(sandbox.resolve_image(), IMAGE)
            self.assertEqual(run.call_args.args[0][:3], ["docker", "image", "inspect"])
            run.return_value.stdout = "mutable"
            with self.assertRaises(RuntimeError):
                sandbox.resolve_image()
            run.side_effect = FileNotFoundError()
            with self.assertRaises(RuntimeError):
                sandbox.resolve_image()
        with self.assertRaises(ValueError):
            sandbox.grade_python("pass", "func", CASES, "python:latest")

    def test_never_transmits_expected_values(self):
        case = {"args": [[1, 2]], "expected": "host-only", "other": "private", "preserve_args": True}
        with patch.object(sandbox, "_batch", return_value=["fail"]) as run:
            sandbox.grade_python("def func(x): return 0", "func", [case], IMAGE)
        config, prepared, _ = run.call_args.args
        self.assertEqual(set(json.loads(config)), {"source", "entry", "seconds", "output_limit"})
        packet, _, _ = prepared[0]
        self.assertEqual(json.loads(packet), [[1, 2]])
        self.assertNotIn(b"host-only", config + packet)
        self.assertNotIn(b"private", config + packet)

    def test_invalid_case_and_infrastructure(self):
        with patch.object(subprocess, "Popen", side_effect=FileNotFoundError()) as popen:
            for cases in ([], [{}], [{"args": []}], [dict(CASES[0], preserve_args="false")]):
                with self.assertRaises(ValueError):
                    sandbox.grade_python("pass", "func", cases, IMAGE)
            popen.assert_not_called()
            result = sandbox.grade_python("pass", "func", CASES, IMAGE)
            self.assertEqual(result["status"], "error")
            self.assertFalse(result["ok"])
            args = popen.call_args.args[0]
            self.assertIn("--network=none", args)
            self.assertIn("--pull=never", args)
            self.assertFalse(any(arg.startswith(("--mount", "--volume", "-v")) for arg in args))
            self.assertEqual(args[args.index(IMAGE) + 1:][:3], ["-I", "-B", "-S"])


class TestDocker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.image = sandbox.resolve_image()
        except RuntimeError:
            raise unittest.SkipTest("Local Docker image unavailable")

    def grade(self, source, cases=CASES):
        return sandbox.grade_python(source, "func", cases, self.image)

    def test_fresh_per_case_and_correct_receipt(self):
        program = "seen = []\ndef func(x):\n    seen.append(1)\n    return max(x) - len(seen)"
        result = self.grade(program, CASES + [{"args": [[6]], "expected": 5}])
        self.assertEqual(result, dict(ok=True, passed=2, total=2, status="pass", image=self.image,
                                      program_sha256=hashlib.sha256(program.encode()).hexdigest()))

    def test_types_and_one_container_per_submission(self):
        cases = [
            {"args": [{3: ("u", 7)}], "expected": {3: ("u", 7)}},
            {"args": [{3: ("u", 7)}], "expected": {"3": ("u", 7)}},
            {"args": [[(1, 2)]], "expected": [[1, 2]]},
            {"args": [{1, 2}], "expected": {2, 1}},
            {"args": [{"a": 1, "b": False}], "expected": {"b": False, "a": 1}},
            {"args": [[True]], "expected": [1]},
        ]
        with patch.object(subprocess, "Popen", wraps=subprocess.Popen) as launch:
            result = self.grade("def helper(x): return x\ndef func(x): return helper(x)", cases)
        launch.assert_called_once()
        self.assertEqual((result["passed"], result["total"], result["status"]), (3, 6, "fail"))

    def test_failure_does_not_erase_other_outcomes(self):
        program = "def func(x): return max(x) - 1"
        result = self.grade(program, CASES + [{"args": [[]], "expected": -1}, {"args": [[4]], "expected": 0}])
        self.assertEqual((result["passed"], result["total"], result["status"]), (1, 3, "fail"))

    def test_isolation_and_no_expected_value(self):
        program = """
def func(x):
    import os, sys
    assert os.geteuid() == 65534
    assert sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
    assert os.statvfs('/').f_flag & os.ST_RDONLY
    # Some kernels create extra inactive tunnel interfaces in every namespace.
    with open('/proc/net/route') as routes:
        assert all(line.split()[0] == 'lo' for line in list(routes)[1:] if line.strip())
    assert not os.path.exists('/var/run/docker.sock')
    assert sys.stdin.read() == ''
    print('ignored diagnostic')
    return max(x) - 1
"""
        self.assertTrue(self.grade(program)["ok"])

    def test_output_limit_and_no_confusion_between_bool_and_number(self):
        self.assertEqual(self.grade("def func(x): return 'x' * 200000")["status"], "fail")
        self.assertFalse(self.grade("def func(): return True", [{"args": [], "expected": 1}])["ok"])

    def test_preserve_args_is_opt_in_for_each_case(self):
        case = {"args": [[5, 1, 2]], "expected": 4}
        protected = dict(case, preserve_args=True)
        program = "def func(x): x.sort(); return x[-1] - x[0]"
        result = self.grade(program, [case, protected])
        self.assertEqual((result["passed"], result["status"]), (1, "fail"))
        self.assertTrue(self.grade("def func(x): return max(x) - min(x)", [protected])["ok"])

    def test_timeout_force_removes_named_container(self):
        with patch.object(sandbox, "CASE_SECONDS", 0.8), patch.object(
            sandbox, "_remove", wraps=sandbox._remove
        ) as remove:
            result = self.grade("def func(x):\n    while True: pass")
        self.assertEqual(result["status"], "timeout")
        remove.assert_called_once()
        name = remove.call_args.args[0]
        remaining = subprocess.check_output(
            ["docker", "ps", "-aq", "--filter", f"name=^/{name}$"], timeout=5
        )
        self.assertFalse(remaining.strip())

"""Module construction and text graph tests with no model, Docker, or generated code execution."""
from dataclasses import replace
import json
import unittest

from decomp_lab.core import Policy, Step, sha
from decomp_lab.demo import Script
from decomp_lab.engine import ContractError, answer, build
from decomp_lab.examples import examples
from decomp_lab.methods.code_as_policies import METHOD as DYNAMIC
from decomp_lab.methods.parsel import METHOD as STATIC
from decomp_lab.modular import fixture, run_text


TEXT, SPAN, STREAK = examples()[:3]


def generated(body):
    value = body if isinstance(body, str) else json.dumps(body)
    return "[Working Notes]\nPrivate draft.\n[Solution]\n" + value


def result(task, method, replies, **kwargs):
    script = Script(generated(obj) for obj in replies)
    return build(task, method, script, Policy(**kwargs))


def payload(call):
    return json.loads(call["request"]["messages"][1]["content"])


def declaration(description, *requires, header=None):
    obj = dict(description=description, requires=list(requires))
    if header is not None:
        obj["header"] = header
    return obj


class Modules(unittest.TestCase):
    def test_two_methods_six_compositions(self):
        for method in (STATIC, DYNAMIC):
            for task in (TEXT, SPAN, STREAK):
                row = build(task, method, fixture(method, task))
                with self.subTest(task=task.id, method=method.id):
                    self.assertEqual(row["status"], "built", row["error"])
                    self.assertTrue(row["bindings"]["expanded"])
                    self.assertEqual(len(row["modules"]), 2)
                    self.assertEqual(row["seal"], sha(row["artifact"]))
                    self.assertEqual(row["bindings"]["unused"], [])
                    self.assertNotIn("Mock working notes", row["artifact"])
                    for mod in row["modules"]:
                        stage = row["calls"][mod["call_index"]]
                        self.assertEqual(stage["node"], mod["name"])
                        self.assertEqual(mod["sha256"], sha(mod["implementation"]))
                        self.assertNotIn("history", payload(stage))
                        if mod["name"] == row["bindings"]["entry"]:
                            self.assertTrue(stage["scope"]["full_task"])
                        else:
                            self.assertFalse(stage["scope"]["full_task"])
                            self.assertNotIn(task.public["task_description"], str(payload(stage)))
                        if task.kind == "python":
                            self.assertIn(mod["implementation"], row["artifact"])

    def test_static_diamond_shares_a_single_definition_and_limits_visibility(self):
        plan = dict(requires=["first", "second"], modules={
            "first": declaration("Perform first", "shared"),
            "second": declaration("Perform second", "shared"),
            "shared": declaration("Shared preprocessing"),
        })
        row = result(TEXT, STATIC, [plan, "Shared prompt", "First prompt", "Second prompt", "Entry prompt"])
        self.assertEqual(row["status"], "built", row["error"])
        self.assertEqual(row["bindings"]["order"], ["shared", "first", "second", "main"])
        self.assertEqual(len(row["calls"]), 5)
        self.assertEqual(list(payload(row["calls"][3])["interfaces"]), ["shared"])
        self.assertNotIn("first", str(payload(row["calls"][3])))
        self.assertNotIn("Shared prompt", str(payload(row["calls"][3])))
        self.assertNotIn("shared", str(payload(row["calls"][4])))
        replies = Script(["prepared", "left", "right", "end"])
        calls, out, error = answer(row["artifact"], "original", replies, graph=True)
        self.assertEqual((out, error), ("end", ""))
        self.assertEqual([c["node"] for c in calls], row["bindings"]["order"])
        self.assertEqual(calls[0]["request"]["messages"][1]["content"], "original")
        self.assertEqual(calls[2]["request"]["messages"][1]["content"],
                         "[original_input]\noriginal\n\n[shared]\nprepared")
        self.assertEqual(calls[3]["request"]["messages"][1]["content"],
                         "[original_input]\noriginal\n\n[first]\nleft\n\n[second]\nright")

    def test_disallow_invented_or_cyclic_static_graphs(self):
        for plan in [
            dict(requires=["missing"], modules={}),
            dict(requires=[], modules={"orphan": declaration("orphan")}),
            dict(requires=["child"], modules={"child": declaration("loop", "main")}),
            dict(requires=["child", "child"], modules={"child": declaration("duplicate")}),
            dict(requires=[], modules={"main": declaration("masquerading")}),
            '{"requires":[],"modules":{},"modules":{}}',
        ]:
            row = result(TEXT, STATIC, [plan])
            self.assertEqual(row["status"], "failed", plan)
            self.assertEqual(len(row["calls"]), 1)

    def test_no_unsafe_python_or_cross_module_redefinitions(self):
        plan = dict(requires=["bounds"], modules={
            "bounds": declaration("extrema", header="def bounds(values):")})
        helper = "def bounds(values):\n    return min(values), max(values)"
        for body in (
                "return other(values)",
                "return bounds()",
                "bounds = len\n    return bounds(values)",
                "return bounds(*values)",
                "global bounds\n    bounds = len\n    return bounds(values)"):
            row = result(SPAN, STATIC, [plan, helper, "def span(values):\n    " + body])
            self.assertEqual(row["status"], "failed", body)
            self.assertEqual(len(row["calls"]), 3)
        row = result(SPAN, STATIC, [plan, helper, "def span(values):\n    return 1"])
        self.assertEqual(row["status"], "built")
        self.assertEqual(row["bindings"]["unused"], ["bounds"])
        self.assertFalse(row["bindings"]["expanded"])

    def test_dynamic_python_callsites_recursion_and_no_rewrite(self):
        responses = [
            "def span(values):\n    # Compute the width of the range\n    width = distance(values)\n    return width",
            "def distance(items):\n    return max(items) - lower(items)",
            "def lower(xs):\n    return min(xs)",
        ]
        row = result(SPAN, DYNAMIC, responses)
        self.assertEqual(row["status"], "built", row["error"])
        self.assertEqual(len(row["calls"]), 3)
        self.assertEqual(row["bindings"]["order"], ["lower", "distance", "span"])
        self.assertEqual(row["artifact"], "\n\n".join(reversed(responses)))
        self.assertEqual(payload(row["calls"][1])["call_sites"],
                         ["# Compute the width of the range\nwidth = distance(values)"])
        self.assertNotIn("distance", str(payload(row["calls"][2])))

    def test_no_false_helper_for_local_definition_builtin_or_import(self):
        body = ("def span(values):\n    import math\n"
                "    def local(v):\n        return math.floor(v)\n"
                "    return local(max(values)) - local(min(values))")
        row = result(SPAN, DYNAMIC, [body])
        self.assertEqual(row["status"], "built")
        self.assertEqual(len(row["calls"]), 1)
        self.assertFalse(row["bindings"]["expanded"])

    def test_dynamic_duplicate_call_is_a_single_definition_with_checked_arity(self):
        for ok, call in ((True, "helper(values)"), (False, "helper()")):
            row = result(SPAN, DYNAMIC, ["def span(values):\n    return helper(values) + " + call,
                                         "def helper(xs):\n    return len(xs)"])
            self.assertEqual(len(row["calls"]), 2)
            self.assertEqual(row["status"], "built" if ok else "failed")

    def test_budgets_stop_before_extra_request(self):
        parent = dict(prompt="Use A", calls={"a": "prepare"})
        branch = dict(prompt="Use B", calls={"b": "prepare B"})
        for key, reason in (("max_depth", "depth_limit"), ("max_delegations", "delegation_limit"),
                            ("max_build_calls", "build_call_limit")):
            row = result(TEXT, DYNAMIC, [parent, branch], **{key: 1})
            self.assertEqual(row["error_kind"], reason)
            self.assertEqual(len(row["calls"]), 1 if key == "max_build_calls" else 2)
        row = build(TEXT, STATIC, fixture(STATIC, TEXT))
        calls, out, error = answer(row["artifact"], "input", Script(["one"]), Policy(max_run_calls=1), graph=True)
        self.assertEqual((len(calls), out, error), (1, "", "run_call_limit"))

    def test_ambiguous_imports_and_common_format_rules(self):
        replies = ["import math\ndef span(values):\n    return helper(values)",
                   "def helper(xs):\n    return max(xs)"]
        row = result(SPAN, DYNAMIC, replies)
        self.assertEqual(row["format_mode"], "stdlib_imports")
        self.assertFalse(row["strict_format"])
        self.assertEqual(result(SPAN, DYNAMIC, replies, format_policy="strict")["status"], "failed")
        row = result(SPAN, DYNAMIC, [replies[0], "import re as math\n" + replies[1]])
        self.assertEqual(row["status"], "failed")

    def test_graph_runtime_validates_all_references_before_invoking(self):
        entry = dict(name="main", dependencies=["child"], prompt="root")
        for dep in ["missing", "main"]:
            doc = dict(version=1, entry="main", nodes=[
                entry, dict(name="child", dependencies=[dep], prompt="child")])
            with self.assertRaises(ValueError):
                run_text(json.dumps(doc), "input", lambda *args: self.fail("Called malformed graph"))

    def test_extra_candidate_and_wrong_flow_are_contract_violations(self):
        def bad():
            yield Step("solve_module")
            yield Step("compose")
            yield Step("solve_module")

        with self.assertRaises(ContractError):
            result(TEXT, replace(DYNAMIC, flow=bad), [dict(prompt="direct", calls={})])


class Replay(unittest.TestCase):
    def test_runtime_nodes_and_mutations_are_replayed(self):
        from copy import deepcopy
        from tempfile import TemporaryDirectory
        from decomp_lab.audit import review
        from decomp_lab.batch import compare
        from decomp_lab.evaluation import evaluate

        class MockProvider(Script):
            def identity(self):
                return {"model": "qwen4", "fixture": True}

        for method in (STATIC, DYNAMIC):
            registry = {method.id: method}
            cases = {TEXT.id: [{"args": ["B B A"], "expected": "A|B"}]}
            provider = MockProvider([*fixture(method, TEXT).responses, "B A", "A|B"])
            with self.subTest(method=method.id), TemporaryDirectory() as folder:
                compare([TEXT], provider, folder, registry=registry)
                rows = evaluate([TEXT], cases, folder, provider, registry=registry)
                self.assertEqual(evaluate([TEXT], cases, folder, registry=registry), rows)
                self.assertEqual(rows[0]["score"]["records"][0]["call_count"], 2)
                self.assertTrue(rows[0]["score"]["ok"])
                review("demo", rows, [TEXT], registry)
                for change in ("source", "scope", "binding", "runtime"):
                    copy = deepcopy(rows)
                    row, = copy
                    if change == "source":
                        row["modules"][0]["implementation"] = "edited"
                    elif change == "scope":
                        row["calls"][0]["scope"]["full_task"] = False
                    elif change == "binding":
                        row["bindings"]["edges"]["main"] = []
                    else:
                        row["calls"][-1]["node"] = "alias"
                    with self.assertRaises(ContractError):
                        review("demo", copy, [TEXT], registry)

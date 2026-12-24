"""Pure diagnostics over verified shapes, without executing generated code."""
from copy import deepcopy
import json
import unittest

from decomp_lab.demo import Script
from decomp_lab.engine import answer, build
from decomp_lab.examples import examples
from decomp_lab.methods.code_as_policies import METHOD as DYNAMIC
from decomp_lab.methods.parsel import METHOD as STATIC
from decomp_lab.observations import inspect_run

TEXT, SPAN = examples()[:2]


def construct(task, method, *replies):
    fixture = Script("[Solution]\n" + (r if isinstance(r, str) else json.dumps(r)) for r in replies)
    row = build(task, method, fixture)
    assert row["status"] == "built", row["error"]
    return row


def text_graph():
    return construct(TEXT, DYNAMIC,
                     dict(prompt="Read [parse] and [fmt].", calls={
                         "parse": "Read the original input.", "fmt": "Convert [parse] and [parse]."
                     }),
                     dict(prompt="Read [original_input].", calls={}),
                     dict(prompt="Combine [parse] [missing] [JSON] [Solution] [parse](link) data[key].",
                          calls={}))


class Observations(unittest.TestCase):
    def test_ignored_entry_edge_can_disconnect_every_helper(self):
        row = construct(SPAN, STATIC,
                        dict(requires=["bounds"], modules={
                            "bounds": dict(header="def bounds(x):", description="Bounds", requires=["lo"]),
                            "lo": dict(header="def lo(x):", description="Minimum", requires=[]),
                        }),
                        "def lo(x): return min(x)",
                        "def bounds(x): return lo(x), max(x)",
                        "def span(values): return max(values) - min(values)")
        obs = inspect_run(row)["python"]
        self.assertEqual(obs, dict(declared=2, referenced=1, helpers=2, reachable=0,
                                   unreferenced=[dict(node="span", target="bounds")],
                                   unreachable=["bounds", "lo"]))

    def test_single_node_is_a_valid_zero_denominator(self):
        row = construct(SPAN, DYNAMIC, "def span(values): return max(values) - min(values)")
        self.assertEqual(inspect_run(row)["python"],
                         dict(declared=0, referenced=0, helpers=0, reachable=0,
                              unreferenced=[], unreachable=[]))
        row = construct(TEXT, DYNAMIC, dict(prompt="Read the text.", calls={}))
        text = inspect_run(row)["text"]
        self.assertEqual((text["declared"], text["expected"], text["delivered"]), (0, None, 0))

    def test_isolated_descriptions_and_prompts_only(self):
        row = text_graph()
        # No signal from the public specification, unrelated fields, or runtime inputs.
        row["calls"][0]["request"]["messages"][1]["content"] = '{"task_description":"[irrelevant]"}'
        before = deepcopy(row)
        text = inspect_run(row)["text"]
        self.assertEqual(row, before)
        self.assertEqual(text["dangling"], [
            dict(node="fmt", target="parse", source="description"),
            dict(node="fmt", target="parse", source="prompt"),
        ])
        self.assertEqual(text["unknown"], [dict(node="fmt", target="missing", source="prompt")])
        self.assertIsNone(text["expected"])
        json.dumps(text, allow_nan=False)

    def test_fully_delivered_declared_edges_and_dangling_mentions_can_coexist(self):
        row = text_graph()
        for i in range(2):
            calls, _, error = answer(row["artifact"], "[fmt]\nnot a dependency",
                                     Script([f"item-{i}", "other", "chosen"]), graph=True)
            self.assertFalse(error)
            for call in calls:
                call.update(input_index=i, index=len(row["calls"]))
                row["calls"].append(call)
        row["score"] = dict(total=2)
        obs = inspect_run(row)["text"]
        self.assertEqual((obs["declared"], obs["delivered"], obs["expected"]), (2, 4, 4))
        self.assertEqual(len(obs["dangling"]), 2)
        self.assertEqual(obs["nodes"][0]["delivered"], 4)
        # Even identical original inputs must never share responses across records.
        last = row["calls"][-1]
        last["request"] = row["calls"][-4]["request"]
        self.assertEqual(inspect_run(row)["text"]["delivered"], 2)
        last["sent"] = False
        self.assertEqual(inspect_run(row)["text"]["nodes"][0]["calls"], 1)

    def test_multiline_mismatches_are_only_a_diagnostic(self):
        row = dict(status="built", format_mode="raw", strict_format=True,
                   evaluator="trimmed_exact_v1", score=dict(total=4, passed=1, strict_passed=1, records=[
                       dict(strict_correct=False, error="", raw="wrong\nwrong"),
                       dict(strict_correct=True, error="", raw="a\nb"),
                       dict(strict_correct=False, error="", raw="\n one line  \n "),
                       dict(strict_correct=False, error="length", raw="a\nb")]))
        before = deepcopy(row)
        obs = inspect_run(row)
        self.assertEqual(row, before)
        self.assertEqual(obs["format"], dict(submission="raw", strict=True, primary=1, exact=1,
                                             total=4, extra_text=1))
        row["evaluator"] = "bbeh"
        row["score"]["passed"] = 3
        obs = inspect_run(row)["format"]
        self.assertEqual((obs["primary"], obs["exact"], obs["extra_text"]), (3, 1, None))

    def test_failed_build_has_no_graph_or_format_inference(self):
        row = dict(status="failed", score=dict(status="not_built", passed=0, total=2))
        self.assertEqual(inspect_run(row), dict(
            python=None, text=None,
            format=dict(submission=None, strict=None, primary=0, exact=None, total=2, extra_text=None)))

"""Paired regression at identical histories. No model, new inference or rescoring."""
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from decomp_lab import __version__
from decomp_lab._v020.protocol import PROMPTS as OLD
from decomp_lab._v020.modular import _DEPENDENCIES as OLD_INTERFACE
from decomp_lab._v020.methods import METHODS as BEFORE
from decomp_lab.audit import _python_interface
from decomp_lab.core import Task
from decomp_lab.engine import answer, build, ContractError
from decomp_lab.demo import Script
from decomp_lab.examples import examples
from decomp_lab.observations import inspect_run
from decomp_lab.methods import METHODS
from decomp_lab.protocol import PROMPTS
from decomp_lab.report import changes, combine, load_review
from decomp_lab.store import read


BASE = Path(__file__).resolve().parents[1]
BASIC, MULTI = BASE / "acceptance", BASE / "acceptance-composite"


class Revision(unittest.TestCase):
    def test_only_three_prompt_edits_with_all_previous_responses_fixed(self):
        doc = combine([BASIC, MULTI])
        tasks = {t["id"]:Task(**t) for t in doc["tasks"]}
        self.assertEqual(doc["version"], "0.2.0")
        self.assertEqual(OLD["python.task"], PROMPTS["python.task"]+"\n\n"+PROMPTS["python.holistic"])
        counter = Counter()
        for row in doc["runs"]:
            task, method = tasks[row["task"]], METHODS[row["method"]]
            calls = iter(row["calls"])

            def send(request):
                prev = next(calls)
                expected = deepcopy(prev["request"])
                msg = expected["messages"][0]
                scope = "same" if method.assembly == "modular" else "original_five"
                if prev["role"] == "solve_module" and task.kind == "python":
                    msg["content"] = msg["content"].replace(OLD["python.task"], PROMPTS["python.task"])
                    msg["content"] = msg["content"].replace(OLD_INTERFACE, PROMPTS["python.modular"])
                    scope = "module_interface"
                elif prev["role"] == "solve_module" and method.id == "code_as_policies":
                    old = BEFORE[method.id].stages["solve_module"].detail["text"]
                    new = method.stages["solve_module"].detail["text"]
                    msg["content"] = msg["content"].replace(old, new)
                    scope = "text_contract"
                self.assertEqual(json.dumps(request, ensure_ascii=False), json.dumps(expected, ensure_ascii=False))
                counter[scope] += 1
                return prev["response"]

            # Isolate prompt rendering at the archived budget. Without this
            # counter the test transport uses UTF-8 bytes as mock token counts.
            counts = iter(c["budget"]["prompt_tokens"] for c in row["calls"])
            send.count_prompt = lambda request: next(counts)
            built = build(task, method, send)
            for k in ("status", "error", "artifact", "seal", "bindings", "modules"):
                self.assertEqual(built[k], row[k])
            if task.kind == "text" and row["seal"]:
                for case in row["cases"]:
                    answer(row["artifact"], case["args"][0], send, graph=row["artifact_kind"]=="prompt_graph")
            self.assertIsNone(next(calls, None))
        self.assertEqual(counter, dict(original_five=114, same=24, module_interface=12, text_contract=5))

    def test_scope_and_delivery_blocks(self):
        review = load_review()
        self.assertEqual(review["version"], __version__)
        for row in review["runs"]:
            if row["artifact_kind"] != "python":
                continue
            for c in row["calls"]:
                if c["role"] not in {"solve_module", "deliver"}:
                    continue
                user = json.loads(c["request"]["messages"][1]["content"])
                self.assertTrue(_python_interface(c, user))
                broken = deepcopy(c)
                broken["blocks"] = [b for b in c["blocks"] if not b["name"].endswith("函数接口")
                                    and b["name"] != "函数模块接口"]
                self.assertFalse(_python_interface(broken, user))
                if c["role"] == "solve_module":
                    self.assertNotIn("private helper", c["request"]["messages"][0]["content"])

    def test_archived_risks_are_visible_without_changing_scores(self):
        old = load_review(MULTI)
        original = read(MULTI / "review.json")
        for row, stored in zip(old["runs"],original["runs"],strict=True):
            self.assertEqual(row["score"], stored["score"])
            self.assertEqual(row["calls"], stored["calls"])
        lookup = {(r["task"],r["method"]):r["observation"] for r in old["runs"]}
        py = lookup["routes","parsel"]["python"]
        self.assertEqual((py["referenced"], py["declared"], py["reachable"], py["helpers"]), (4,5,0,5))
        text = lookup["ledger","code_as_policies"]["text"]
        self.assertEqual((text["delivered"],text["expected"]), (6,6))
        self.assertEqual({(x["node"], x["target"], x["source"]) for x in text["dangling"]},
                         {("compute_account_nets","parse_ledger","description"),
                          ("format_output","compute_account_nets","description")})

    def test_no_mixed_controls_in_changes(self):
        old = load_review(MULTI)
        current = deepcopy(old)
        current["version"] = __version__
        for field in ("tasks","protocol","cases_sha256","images","rules"):
            bad = deepcopy(current)
            if field == "tasks":
                bad["tasks"][0]["title"] = "other"
            elif field == "protocol":
                bad["protocol"]["temperature"] = .4
            else:
                bad["provenance"]["evaluation"][field] = "different"
            with patch("decomp_lab.report.load_review", side_effect=[old, bad]):
                with self.assertRaises(ContractError):
                    changes(MULTI, MULTI)
        with self.assertRaises(ContractError):
            changes(BASIC, MULTI)

    def test_serial_text_is_expressible_but_never_inferred(self):
        replies = [
            dict(prompt="Use [format_result].", calls={"format_result": "format the computed value"}),
            dict(prompt="Format [compute].", calls={"compute":"compute from parsed input"}),
            dict(prompt="Compute from [parse].", calls={"parse":"parse the input"}),
            dict(prompt="Parse the original.", calls={}),
        ]
        fake = Script(["[Solution]\n" + json.dumps(obj) for obj in replies])
        row = build(examples()[0], METHODS["code_as_policies"], fake)
        self.assertEqual(row["bindings"]["order"], ["parse", "compute", "format_result", "main"])
        calls, final, err = answer(row["artifact"], "X", Script(["A","B","C","D"]), graph=True)
        self.assertEqual((err, final), ("", "D"))
        self.assertEqual([c["request"]["messages"][1]["content"] for c in calls], [
            "X", "[original_input]\nX\n\n[parse]\nA", "[original_input]\nX\n\n[compute]\nB",
            "[original_input]\nX\n\n[format_result]\nC"])
        for call in calls:
            call.update(index=len(row["calls"]), input_index=0)
            row["calls"].append(call)
        row["score"] = dict(total=1)
        info = inspect_run(row)["text"]
        self.assertEqual((info["delivered"],info["expected"],info["dangling"]), (3,3,[]))

    def test_paired_live_records_are_replayed_read_only(self):
        latest = BASE / "acceptance-v021"
        with patch("decomp_lab.provider.LocalChat.__call__", side_effect=AssertionError), \
             patch("decomp_lab.sandbox.grade_python", side_effect=AssertionError):
            doc = changes(MULTI, latest)
        self.assertEqual((doc["previous"]["version"],doc["version"]), ("0.2.0", "0.2.1"))
        self.assertEqual(len(doc["runs"]),14)
        self.assertEqual(sum(len(r["calls"]) for r in doc["runs"]),65)
        old, new = doc["previous"]["runs"], doc["runs"]
        for left, right in zip(old,new,strict=True):
            if METHODS[right["method"]].assembly == "holistic":
                a = [c for c in left["calls"] if c["phase"] == "build"]
                b = [c for c in right["calls"] if c["phase"] == "build"]
                for u, v in zip(a, b, strict=True):
                    self.assertEqual(u["role"],v["role"])
                    self.assertEqual(u["request"]["messages"][0],v["request"]["messages"][0])
                    for field in ("model","temperature","reasoning_effort","top_p","tools","n","max_tokens"):
                        self.assertEqual(u["request"].get(field),v["request"].get(field))
            self.assertEqual(right["score"],read(latest / "evaluation" / right["task"] /
                                                 right["method"] / "score.json"))
        with self.assertRaisesRegex(ContractError, "different versions"):
            combine([BASIC, latest])

    def test_failed_graph_conflicts_are_diagnostics_only(self):
        doc = load_review(BASE / "acceptance-v021")
        row, = [r for r in doc["runs"] if r["method"]=="code_as_policies" and r["task"]=="ledger"]
        obs = row["observation"]
        self.assertEqual(row["score"]["status"],"not_built")
        self.assertFalse(row["bindings"])
        self.assertIsNone(obs["text"])
        self.assertEqual(len(row["calls"]),3)
        self.assertEqual([s["target"] for s in obs["conflicts"]],["parse_ledger","format_output"])
        for issue in obs["conflicts"]:
            self.assertEqual((issue["first"],issue["second"]), (0,2))
            self.assertNotEqual(issue["original"], issue["repeated"])
        self.assertEqual([c["phase"] for c in row["calls"]],["build"]*3)

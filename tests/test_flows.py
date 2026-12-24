"""Exercise the actual build interpreter using only deterministic, in-memory replies."""

import json
import unittest
from dataclasses import replace

from decomp_lab.core import Policy, Step, sha
from decomp_lab.demo import Script, example
from decomp_lab.engine import ContractError, answer, build
from decomp_lab.examples import examples
from decomp_lab.methods import METHODS
from decomp_lab.protocol import PROMPTS


TEXT, PYTHON, _ = examples()
FINAL = "[Working Notes]\nDraft.\n[Solution]\nFinal prompt."
STOP = {"handler": "integrate", "question": ""}


def solve(question):
    return {"handler": "solve", "question": question}


def payload(call):
    return json.loads(call["request"]["messages"][1]["content"])


def wire(call):
    # Compare the serialized body too, including field order and whitespace in messages.
    return json.dumps(call["request"], ensure_ascii=False, allow_nan=False).encode("utf-8")


class TestMechanisms(unittest.TestCase):
    def test_shared_policy_public_inputs_and_call_sequences(self):
        roles = {
            "direct": ["deliver"],
            "plan_and_solve": ["deliver"],
            "mot": ["design", "deliver"],
            "least_to_most": ["list_questions", "answer", "answer", "deliver"],
            "decomp": ["route", "answer", "route", "answer", "route", "deliver"],
        }
        policy = Policy(max_tokens=1234)
        expected = dict(model="qwen4", reasoning_effort="none", temperature=0.0,
                        top_p=1.0, n=1, stream=False, max_tokens=1234)
        for task in examples():
            for key, sequence in roles.items():
                with self.subTest(task=task.id, method=key):
                    method = METHODS[key]
                    result = build(task, method, example(method, task), policy)
                    self.assertEqual(result["status"], "built", result["error"])
                    self.assertEqual([c["role"] for c in result["calls"]], sequence)
                    self.assertEqual(result["seal"], sha(result["artifact"]))
                    for call in result["calls"]:
                        role, req = call["role"], call["request"]
                        self.assertEqual({k: payload(call)[k] for k in task.public}, task.public)
                        options = {k: v for k, v in req.items() if k != "messages"}
                        if role in ("list_questions", "route"):
                            self.assertEqual(options.pop("tools"), [method.stages[role].tool])
                            self.assertEqual(options.pop("tool_choice"), "required")
                        self.assertEqual(options, expected)

    def test_direct_and_plan_and_solve_differ_only_by_the_plan_instruction(self):
        for task in examples():
            direct, ps = METHODS["direct"], METHODS["plan_and_solve"]
            base, = build(task, direct, example(direct, task))["calls"]
            planned, = build(task, ps, example(ps, task))["calls"]
            self.assertEqual(payload(base), task.public)
            extra = ps.extras["plan"] + "\n\n"
            self.assertIn("Write the plan", extra)
            system = planned["request"]["messages"][0]["content"]
            self.assertEqual(system.count(extra), 1)
            self.assertEqual(system.replace(extra, ""), base["request"]["messages"][0]["content"])
            self.assertEqual(planned["request"]["messages"][1], base["request"]["messages"][1])

    def test_mot_transfers_the_entire_design_once(self):
        design = "H1 [High-Level] Task\n  H1.1 Simple branch\n  I1 Step\n    D1 操作\n"
        method = METHODS["mot"]
        for task in (TEXT, PYTHON):
            final = FINAL if task.kind == "text" else "[Solution]\ndef span(values):\n    return 0"
            result = build(task, method, Script([design, final]))
            self.assertEqual(result["status"], "built")
            plan, delivery = result["calls"]
            self.assertEqual(payload(plan), task.public)
            self.assertEqual(payload(delivery), dict(task.public, mlr_graph=design,
                                                    mlr_instruction=method.extras[task.kind]))
            system = plan["request"]["messages"][0]["content"]
            self.assertIn(method.stages["design"].detail[task.kind], system)
            self.assertIn("no children", system)

    def test_equal_questions_and_answers_produce_byte_identical_solver_requests(self):
        keys = ("direct", "mot", "least_to_most", "decomp")
        for task in examples():
            traces = {k: build(task, METHODS[k], example(METHODS[k], task))["calls"] for k in keys}
            self.assertEqual([wire(c) for c in traces["least_to_most"][1:]],
                             [wire(c) for c in traces["decomp"][1::2]])
            base = traces["direct"][0]["request"]["messages"][0]
            for key in ("mot", "least_to_most", "decomp"):
                self.assertEqual(traces[key][-1]["request"]["messages"][0], base)

    def test_ordered_history_excludes_future_questions_and_preserves_duplicates(self):
        questions = ["first?", "later?", "first?"]
        answers = ["A1", "A2", "A3"]
        ltm = [{"questions": questions}, *answers, FINAL]
        routes = [item for q, a in zip(questions, answers) for item in (solve(q), a)]
        for key, script in (("least_to_most", ltm), ("decomp", [*routes, STOP, FINAL])):
            result = build(TEXT, METHODS[key], Script(script))
            self.assertEqual(result["status"], "built")
            calls = iter(result["calls"])
            history = []
            if key == "least_to_most":
                self.assertEqual(payload(next(calls)), TEXT.public)
            for q, a in zip(questions, answers):
                if key == "decomp":
                    self.assertEqual(payload(next(calls)), dict(TEXT.public, history=history))
                self.assertEqual(payload(next(calls)), dict(TEXT.public, history=history,
                                                            current_subproblem=q))
                history.append(dict(question=q, answer=a))
            if key == "decomp":
                self.assertEqual(payload(next(calls)), dict(TEXT.public, history=history))
            self.assertEqual(payload(next(calls)), dict(TEXT.public, history=history,
                                                        history_instruction=PROMPTS["history"]))
            self.assertIsNone(next(calls, None))

    def test_runtime_sees_only_the_sealed_prompt_and_new_input(self):
        result = build(TEXT, METHODS["mot"], Script(["private design", FINAL]))
        calls, value, error = answer(result["artifact"], "NEW INPUT", Script(["response"]))
        self.assertEqual((value, error), ("response", ""))
        call, = calls
        self.assertEqual(call["request"], dict(Policy().options(), messages=[
            dict(role="system", content="Final prompt."), dict(role="user", content="NEW INPUT")
        ]))


class TestFailuresAndLimits(unittest.TestCase):
    def assert_failure(self, result, count, reason="InvalidOutput"):
        self.assertEqual(result["status"], "failed")
        self.assertIn(reason, result["error"])
        self.assertEqual((result["artifact"], result["seal"]), ("", ""))
        self.assertEqual(len(result["calls"]), count)

    def test_delegation_limit_allows_natural_stop_but_no_extra_question(self):
        policy = Policy(max_delegations=2)
        prefix = [solve("q1"), "a1", solve("q2"), "a2"]
        accepted = build(TEXT, METHODS["decomp"], Script(prefix + [STOP, FINAL]), policy)
        self.assertEqual(accepted["status"], "built")
        self.assertEqual(len(accepted["calls"]), 6)
        rejected = build(TEXT, METHODS["decomp"], Script(prefix + [solve("q3")]), policy)
        self.assert_failure(rejected, 5, "delegation_limit")
        too_many = Script([dict(questions=["q1", "q2", "q3"])])
        self.assert_failure(build(TEXT, METHODS["least_to_most"], too_many, policy),
                            1, "delegation_limit")

    def test_build_call_limit_does_not_force_delivery(self):
        result = build(TEXT, METHODS["mot"], Script(["design"]), Policy(max_build_calls=1))
        self.assert_failure(result, 1, "build_call_limit")

    def test_invalid_delegations_are_never_retried(self):
        for script in ([STOP], [solve("  ")], [dict(handler="decompose", question="q")],
                       [solve("q"), "answer", dict(handler="integrate", question="another")]):
            with self.subTest(script=script):
                self.assert_failure(build(TEXT, METHODS["decomp"], Script(script)), len(script))
        for plan in ({}, {"questions": []}, {"questions": ["q", " "]},
                     {"questions": [123]}, {"questions": ["q"], "answer": "extra"}):
            with self.subTest(plan=plan):
                self.assert_failure(build(TEXT, METHODS["least_to_most"], Script([plan])), 1)

    def test_reject_malformed_or_multiple_tool_calls(self):
        for mistake in ("duplicate_key", "invalid_json", "wrong_name", "multiple"):
            def send(body, mistake=mistake):
                reply = Script([solve("q")])(body)
                calls = reply["choices"][0]["message"]["tool_calls"]
                fn = calls[0]["function"]
                if mistake == "duplicate_key":
                    fn["arguments"] = '{"handler":"solve","question":"q","question":"q"}'
                elif mistake == "invalid_json":
                    fn["arguments"] = "{"
                elif mistake == "wrong_name":
                    fn["name"] = "Subquestions"
                else:
                    calls.append(calls[0])
                return reply

            with self.subTest(mistake=mistake):
                self.assert_failure(build(TEXT, METHODS["decomp"], send), 1)

    def test_truncation_retains_the_response_without_using_it(self):
        def send(body):
            reply = Script([FINAL])(body)
            reply["choices"][0]["finish_reason"] = "length"
            return reply

        result = build(TEXT, METHODS["direct"], send)
        self.assert_failure(result, 1, "length")
        self.assertEqual(result["calls"][0]["response"]["choices"][0]["message"]["content"], FINAL)

    def test_common_submission_boundary_and_note_diagnostic(self):
        for key in ("direct", "plan_and_solve"):
            for raw, notes in ((FINAL, True), ("[Solution] Final prompt.", False),
                               ("[Working Notes]\n[Solution]\nFinal prompt.", False)):
                result = build(TEXT, METHODS[key], Script([raw]))
                self.assertEqual((result["artifact"], result["has_notes"]), ("Final prompt.", notes))
            for raw in ("", "no marker", "inline [Solution] text", "[Solution]\n ",
                        "[Solution]\nfirst\n[Solution]\nsecond"):
                self.assert_failure(build(TEXT, METHODS[key], Script([raw])), 1)

    def test_python_requires_one_matching_function_without_executing_it(self):
        source = "def span(values):\n    raise AssertionError('must never run')"
        fenced = f"[Solution]\n```python\n{source}\n```"
        result = build(PYTHON, METHODS["direct"], Script([fenced]))
        self.assertEqual(result["artifact"], source)
        for bad in ("def span(x):\n    pass", "def span(values):\n    return (",
                    source + "\nprint(1)", "@decorator\n" + source):
            self.assert_failure(build(PYTHON, METHODS["direct"], Script(["[Solution]\n" + bad])), 1)


class TestFlowContracts(unittest.TestCase):
    def test_cannot_override_shared_roles(self):
        stage = METHODS["mot"].stages["design"]
        for role in ("answer", "deliver", "run"):
            with self.assertRaises(ValueError):
                replace(METHODS["direct"], stages={role: stage})

    def test_invalid_flows_are_contract_errors_not_model_failures(self):
        plan = Step("list_questions")
        deliver = Step("deliver")
        invalid = [
            ("direct", [], []),
            ("direct", [Step("undeclared")], []),
            ("direct", [Step("answer", question="invented")], []),
            ("direct", [Step("deliver", history=(("q", "invented"),))], []),
            ("direct", [Step("deliver", plan_first=True)], []),
            ("direct", [deliver, deliver], [FINAL]),
            ("plan_and_solve", [deliver], []),
            ("mot", [Step("design"), Step("deliver", design="rewritten")], ["original"]),
            ("least_to_most", [plan, deliver], [dict(questions=["q"])]),
            ("least_to_most", [plan, Step("answer", question="q2")], [dict(questions=["q1", "q2"])]),
            ("decomp", [Step("route"), Step("answer", question="q"), deliver], [solve("q"), "a"]),
        ]
        for key, steps, replies in invalid:
            def flow(steps=steps):
                for step in steps:
                    yield step

            method = replace(METHODS[key], flow=flow)
            with self.subTest(method=key, steps=steps), self.assertRaises(ContractError):
                build(TEXT, method, Script(replies))


if __name__ == "__main__":
    unittest.main()

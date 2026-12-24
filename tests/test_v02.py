"""Control policy, replay compatibility, common parsers and failed transport semantics."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from decomp_lab.__main__ import run
from decomp_lab.audit import review
from decomp_lab.batch import compare
from decomp_lab.core import Policy, Step, digest
from decomp_lab.demo import Script
from decomp_lab.engine import build, answer, ContractError
from decomp_lab.examples import examples
from decomp_lab.methods import METHODS
from decomp_lab.protocol import package, render
from decomp_lab.provider import LocalChat, ProviderError
from decomp_lab.report import load_review
from decomp_lab.store import Journal, abandon, read, write


TEXT, CODE, _ = examples()
DIRECT = METHODS["direct"]
ONE = {"direct": DIRECT}
OUTPUT = "[Working Notes]\n[Solution]\nAnswer with the first letter."
SOURCE = "def span(values):\n    return max(values) - min(values)"


class Fixture(Script):
    def __init__(self, responses, tokens=90, policy=Policy()):
        super().__init__(responses)
        self.requests, self.tokens, self.policy = [], tokens, policy

    def identity(self):
        return {"model": self.policy.model, "fixture": True}

    def count_prompt(self, body):
        return self.tokens

    def __call__(self, body):
        self.requests.append(deepcopy(body))
        obj = next(self.responses)
        if isinstance(obj, Exception):
            raise obj
        reply = Script([obj])(body)
        reply.update(model=self.policy.model)
        return reply


class Regression(unittest.TestCase):
    def test_old_acceptance_replays_all_five_methods_byte_for_byte(self):
        root = Path(__file__).resolve().parents[1] / "legacy/v01/acceptance"
        original = load_review(root)
        fixtures = {t.id:t for t in examples()}
        count = 0
        for row in original["runs"]:
            calls = iter(row["calls"])

            def send(req):
                nonlocal count
                c = next(calls)
                self.assertEqual(json.dumps(req, ensure_ascii=False),
                                 json.dumps(c["request"], ensure_ascii=False))
                count += 1
                return c["response"]

            built = build(fixtures[row["task"]], METHODS[row["method"]], send)
            self.assertEqual(built["artifact"], row["artifact"])
            self.assertEqual(built["seal"], row["seal"])
            if fixtures[row["task"]].kind == "text":
                for case in row["cases"]:
                    answer(built["artifact"], case["args"][0], send)
            self.assertIsNone(next(calls, None))
        self.assertEqual(count, 61)

    def test_phases_and_matrix(self):
        self.assertEqual({(m.timing, m.assembly) for m in METHODS.values() if m.timing!="baseline"},
                         {(t,a) for t in ("static","dynamic") for a in ("holistic","modular")})
        self.assertEqual(DIRECT.timing,"baseline")

    def test_policy_varies_only_between_batches(self):
        p = Policy(model="other-local-model", temperature=.7, top_p=.9, reasoning_effort="high",
                   max_tokens=512, repetitions=2)
        service = Fixture([OUTPUT, OUTPUT, "X", "Y"], policy=p)
        with TemporaryDirectory() as folder:
            cases = {TEXT.id: [dict(args=["XYZ"], expected="X")]}
            rows = run([TEXT], cases, folder, service, registry=ONE, policy=p)
            self.assertEqual([row["repetition"] for row in rows], [1,2])
            self.assertEqual([row["score"]["passed"] for row in rows], [1,0])
            self.assertEqual(len(service.requests), 4)
            for req in service.requests:
                self.assertEqual({k:v for k,v in req.items() if k!="messages"}, p.options())
            self.assertEqual(len(load_review(folder)["runs"]), 2)
            with self.assertRaises(ContractError):
                compare([TEXT], None, folder, registry=ONE, policy=replace(p, repetitions=1))
            changed = deepcopy(rows)
            changed[0]["calls"][0]["budget"]["effective"] -= 1
            with self.assertRaises(ContractError):
                review("demo", changed, [TEXT], ONE, p)

    def test_counter_on_same_template_and_configurable_client(self):
        policy = Policy(model="alternate", reasoning_effort="high", temperature=.7)
        client = LocalChat(policy=policy)
        req = render(TEXT, METHODS["decomp"], Step("route"), policy)["request"]
        with patch.object(client, "_request", side_effect=[{"prompt":"actual"}, {"tokens":[1,2,3]}]) as fn:
            self.assertEqual(client.count_prompt(req), 3)
            self.assertEqual(fn.call_args_list[0].args, ("/apply-template", req))
            self.assertEqual(fn.call_args_list[1].args, ("/tokenize", {"content": "actual"}))
        response = Fixture(["ok"], policy=policy)({})
        response["choices"][0]["message"]["reasoning_content"] = "permitted"
        with patch.object(client, "_request", return_value=response):
            self.assertIs(client(req),response)

    def test_invalid_configuration(self):
        for option in ({"temperature":float("nan")},{"max_tokens":False},{"repetitions":0},
                       {"max_depth":0},{"top_p":0},{"model":""},{"format_policy":"pick_best"}):
            with self.assertRaises(ValueError):
                Policy(**option)
        v = Policy().manifest()
        v["test_feedback"] = True
        with self.assertRaises(ValueError):
            Policy.from_manifest(v)


class Bounds(unittest.TestCase):
    def test_prefill_and_token_boundary(self):
        p = Policy(context_window=120, max_tokens=60)
        transport = Fixture([OUTPUT], tokens=100, policy=p)
        r = build(TEXT,DIRECT,transport,p)
        self.assertEqual(transport.requests[0]["max_tokens"], 12)
        self.assertEqual(r["calls"][0]["budget"], p.budget(100,False))
        self.assertEqual(p.budget(100,True)["effective"],3)
        self.assertEqual(p.budget(40,False)["effective"],60)
        self.assertEqual(p.budget(112,False)["effective"],0)
        with TemporaryDirectory() as root:
            provider = Fixture([], 112, policy=p)
            row, = compare([TEXT],provider,root,policy=p,registry=ONE)
            self.assertFalse(provider.requests)
            self.assertEqual(row["error_kind"], "context_overflow")
            self.assertFalse(row["calls"][0]["sent"])
            self.assertEqual(compare([TEXT],None,root,policy=p,registry=ONE), [row])
            review("demo",[row],[TEXT],ONE,p)

    def test_definite_refusal_does_not_stop_another_job(self):
        p = Policy(repetitions=2)
        with TemporaryDirectory() as root:
            provider = Fixture([ProviderError("http_failure",400),OUTPUT],policy=p)
            rows = compare([TEXT],provider,root,registry=ONE,policy=p)
            self.assertEqual([r["status"] for r in rows],["failed","built"])
            self.assertEqual(rows[0]["error_kind"],"http_failure")
            self.assertEqual(len(provider.requests),2)
            self.assertFalse(list(Path(root).rglob("*.pending")))
            self.assertEqual(compare([TEXT],None,root,registry=ONE,policy=p),rows)

    def test_interruption_is_never_silently_resampled(self):
        with TemporaryDirectory() as root:
            provider = Fixture([ProviderError("timeout")])
            with self.assertRaises(ProviderError):
                compare([TEXT],provider,root,registry=ONE)
            pending, = Path(root).rglob("*.pending")
            with self.assertRaises(ContractError):
                compare([TEXT],provider,root,registry=ONE)
            abandon(pending)
            row, = compare([TEXT],provider,root,registry=ONE)
            self.assertEqual(row["error_kind"],"transport_unknown")
            self.assertEqual(len(provider.requests),1)
            self.assertEqual(compare([TEXT],None,root,registry=ONE),[row])

    def test_unchanged_history_and_reduced_budget(self):
        p = Policy(context_window=33000)
        delegation = {"questions":["first"]}
        f = Fixture([delegation,"history"*900,OUTPUT], tokens=31000,policy=p)
        row = build(TEXT,METHODS["least_to_most"],f,p)
        self.assertEqual(row["status"],"built")
        self.assertEqual(json.loads(f.requests[-1]["messages"][1]["content"])["history"][0]["answer"],"history"*900)
        self.assertEqual(f.requests[-1]["max_tokens"],1992)
        self.assertEqual(f.requests[0]["max_tokens"],1983)

    def test_transport_count_failure_precedes_pending_file(self):
        with TemporaryDirectory() as root:
            f = Fixture([])
            with patch.object(f, "count_prompt", side_effect=ProviderError("missing_template")):
                with self.assertRaises(ProviderError):
                    build(TEXT,DIRECT,Journal(root,f))
            self.assertFalse(list(Path(root).iterdir()))


class Format(unittest.TestCase):
    def test_whitespace_and_imports(self):
        t = replace(CODE, public=dict(CODE.public,module_preamble="import math\n\n"))
        for prefix in ("import math\n", "import math\r\n\r\n", "import math  \n", "import math\n\n\n"):
            result = package(t,"[Solution]\n"+prefix+SOURCE)
            self.assertEqual(result["artifact"], "import math\n\n"+SOURCE)
            self.assertEqual(result["format_mode"],"repeated_preamble")
        for prefix in ("import math", "from math import sqrt"):
            obj = package(CODE,"[Solution]\n"+prefix+"\n"+SOURCE)
            self.assertEqual(obj["format_mode"],"stdlib_imports")
            self.assertFalse(obj["strict_format"])
            with self.assertRaises(ValueError):
                package(CODE,"[Solution]\n"+prefix+"\n"+SOURCE,format_policy="strict")
        for bad in ("import mathematics\n", "import math", "from x import *\n", "def second(): pass\n"):
            with self.assertRaises((ValueError,SyntaxError)):
                package(t,"[Solution]\n"+bad+SOURCE)

    def test_failures_keep_original_type_and_response(self):
        for raw,kind in [("missing","submission_boundary"),("[Solution]\ndef span(v): return 1","signature"),
                         ("[Solution]\ndef span(values): return (","syntax"),("[Solution]\nimport bogus\n"+SOURCE,"imports")]:
            r=build(CODE,DIRECT,Script([raw]))
            self.assertEqual(r["error_kind"],kind)
            self.assertEqual(r["calls"][0]["response"]["choices"][0]["message"]["content"],raw)

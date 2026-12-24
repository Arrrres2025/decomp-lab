"""Exercise only an in-process loopback HTTP fixture, never a model service."""

import copy
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

from decomp_lab.provider import ProviderError, Qwen4


def body():
    return dict(model="qwen4", max_tokens=4096, n=1, temperature=0, top_p=1,
                reasoning_effort="none", stream=False,
                messages=[{"role": "user", "content": "原样保留输入"}])


def completion():
    return {"model": "qwen4", "object": "chat.completion",
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": "A"}}],
            "usage": {"completion_tokens_details": {"reasoning_tokens": 0}}}


class Fixture(BaseHTTPRequestHandler):
    def handle_api(self):
        payload = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self.server.calls.append((self.command, self.path, json.loads(payload) if payload else None,
                                  self.headers.get("Authorization")))
        status, obj = self.server.reply
        raw = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        self.send_response(status)
        if status == 302:
            self.send_header("Location", "/redirected")
        self.send_header("Content-Type", self.server.mime)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    do_GET = do_POST = handle_api

    def log_message(self, *args):
        pass


class TestQwen4(unittest.TestCase):
    def setUp(self):
        server = self.server = HTTPServer(("127.0.0.1", 0), Fixture)
        server.calls, server.mime = [], "application/json"
        worker = threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True)
        worker.start()
        self.addCleanup(server.server_close)
        self.addCleanup(worker.join)
        self.addCleanup(server.shutdown)
        self.provider = Qwen4(f"http://127.0.0.1:{server.server_port}/v1/", timeout=3)

    def test_catalog_is_stable_and_private(self):
        item = {"id": "qwen4", "created": 3, "owned_by": "private", "context_length": 32768,
                "path": "private", "weights_sha256": "A" * 64}
        self.server.reply = 200, {"data": [item, {"id": "other"}]}
        first = self.provider.identity()
        item.update(created=999, owned_by="changed", path="/somewhere")
        self.server.reply = 200, {"data": [item]}
        self.assertEqual(first, self.provider.identity())
        self.assertFalse(first["weights_verified"])
        self.assertNotIn("private", json.dumps(first))
        self.assertEqual(first["reported"], {"context_length": 32768, "weights_sha256": "a" * 64})
        item["context_length"] = 8192
        self.assertNotEqual(first, self.provider.identity())
        self.assertEqual(self.server.calls, [("GET", "/v1/models", None, None)] * 3)

    def test_catalog_must_resolve_one_model(self):
        for catalog in ({}, {"data": []}, {"data": [{"id": "other"}]},
                        {"data": [{"id": "qwen4"}] * 2}):
            with self.subTest(catalog=catalog), self.assertRaises(ProviderError):
                self.server.reply = 200, catalog
                self.provider.identity()

    def test_basalt_capabilities_are_not_replica_state(self):
        model = {"id": "qwen4", "meta": {"n_ctx": 32768}, "basalt": {"gpu_ids": [0], "kv": "int8"},
                 "reasoning": {"default_effort": "high", "supported_efforts": ["high", "none", "low"]}}
        self.server.reply = 200, {"data": [model]}
        reported = self.provider.identity()["reported"]
        self.assertEqual(reported, {"meta_n_ctx": 32768, "kv": "int8", "default_reasoning_effort": "high",
                                    "reasoning_efforts": ["none", "low", "high"]})
        model["basalt"]["gpu_ids"] = [1]
        model["reasoning"]["supported_efforts"].reverse()
        self.assertEqual(reported, self.provider.identity()["reported"])
        model["reasoning"]["supported_efforts"] = ["high"]
        with self.assertRaises(ProviderError):
            self.provider.identity()

    def test_raw_request_and_reply_preserved(self):
        request, result = body(), completion()
        original = copy.deepcopy(request)
        self.server.reply = 200, result
        self.assertEqual(self.provider(request), result)
        self.assertEqual(request, original)
        self.assertEqual(self.server.calls, [("POST", "/v1/chat/completions", original, None)])

    def test_tools_and_truncation_reach_caller(self):
        request, result = body(), completion()
        request.update(tools=[{"type": "function", "function": {"name": "Route"}}], tool_choice="required")
        msg = {"role": "assistant", "content": None, "tool_calls": [
            {"id": "example", "type": "function", "function": {"name": "Route", "arguments": "{}"}}]}
        result["choices"][0].update(finish_reason="tool_calls", message=msg)
        self.server.reply = 200, result
        self.assertEqual(self.provider(request), result)
        self.assertEqual(self.server.calls[0][2], request)
        result["choices"][0]["finish_reason"] = "length"
        self.assertEqual(self.provider(request), result)

    def test_no_retry_redirect_or_error_body_disclosure(self):
        for status in (302, 400, 429, 500, 503, 200):
            with self.subTest(status=status), self.assertRaises(ProviderError) as error:
                self.server.reply = status, {"error": {"message": "private"}}
                self.provider(body())
            self.assertNotIn("private", str(error.exception))
            if status != 200:
                self.assertEqual(error.exception.status, status)
        self.assertEqual(len(self.server.calls), 6)

    def test_bad_payloads_and_thinking_rejected(self):
        for mutate in (lambda d: d.update(model="other"),
                       lambda d: d.update(choices=[]),
                       lambda d: d["choices"].append(d["choices"][0]),
                       lambda d: d["choices"][0].update(finish_reason=None),
                       lambda d: d["choices"][0]["message"].update(reasoning_content="thought"),
                       lambda d: d["usage"]["completion_tokens_details"].update(reasoning_tokens=2)):
            obj = completion()
            mutate(obj)
            self.server.reply = 200, obj
            with self.assertRaises(ProviderError):
                self.provider(body())
        self.server.reply = 200, b"not JSON"
        with self.assertRaises(ProviderError):
            self.provider(body())
        self.server.mime = "text/event-stream"
        self.server.reply = 200, completion()
        with self.assertRaises(ProviderError):
            self.provider(body())

    def test_invalid_settings_never_sent(self):
        for fields in ({"model": "other"}, {"n": 2}, {"stream": True}, {"reasoning_effort": "high"}):
            with self.assertRaises(ValueError):
                self.provider(dict(body(), **fields))
        for url in ("http://example.com/v1", "https://user:token@localhost/v1", "http://localhost/v1?key=x"):
            with self.assertRaises(ValueError):
                Qwen4(url)
        self.assertFalse(self.server.calls)

    def test_transport_exceptions_are_sanitized(self):
        for exc in (TimeoutError("private"), ConnectionRefusedError("private")):
            with patch("http.client.HTTPConnection.request", side_effect=exc) as send:
                with self.assertRaises(ProviderError) as error:
                    self.provider(body())
                self.assertNotIn("private", str(error.exception))
                self.assertEqual(send.call_count, 1)

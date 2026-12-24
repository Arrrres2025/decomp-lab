"""Local Basalt transport. One invocation is one non-streaming HTTP request."""

from __future__ import annotations

import http.client
import ipaddress
import json
import math
import re
from urllib.parse import urlsplit


class ProviderError(RuntimeError):
    """Safe to record. Never include transport details, prompts or server error bodies."""

    def __init__(self, kind: str, status: int | None = None):
        self.kind = kind
        self.status = status
        super().__init__(kind if status is None else f"{kind} (HTTP {status})")


def _validate_response(result: dict) -> None:
    if result.get("model") != "qwen4":
        raise ProviderError("unexpected_model")
    choices = result.get("choices")
    if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
        raise ProviderError("expected_one_choice")
    choice = choices[0]
    message = choice.get("message")
    if (choice.get("index", 0) != 0 or choice.get("error") or not isinstance(message, dict)
            or message.get("role", "assistant") != "assistant" or "delta" in choice):
        raise ProviderError("invalid_completion")
    # Length, refusal and malformed tool arguments are observed outcomes. The
    # experiment decides how to classify them and retains the original response.
    finish = choice.get("finish_reason")
    if not isinstance(finish, str) or not finish or finish == "error":
        raise ProviderError("missing_or_failed_finish")
    if message.get("content") is not None and not isinstance(message["content"], str):
        raise ProviderError("invalid_content")
    if "content" not in message and not message.get("tool_calls") and not message.get("refusal"):
        raise ProviderError("missing_message_content")
    usage = result.get("usage", {})
    if not isinstance(usage, dict) or not isinstance(usage.get("completion_tokens_details", {}), dict):
        raise ProviderError("invalid_usage")
    details = usage.get("completion_tokens_details", {})
    if (message.get("reasoning_content") or message.get("reasoning")
            or details.get("reasoning_tokens") or usage.get("reasoning_tokens")):
        raise ProviderError("unexpected_reasoning")


class Qwen4:
    """A loopback-only client. The caller owns generation parameters and retry policy."""

    def __init__(self, base_url: str = "http://127.0.0.1:18082/v1", timeout: float = 180):
        url = urlsplit(base_url)
        if (url.scheme not in ("http", "https") or not url.hostname or url.username is not None
                or url.query or url.fragment):
            raise ValueError("Expected a local API base URL without credentials, query or fragment")
        host = url.hostname
        if host != "localhost" and not ipaddress.ip_address(host).is_loopback:
            raise ValueError("Expected a loopback address")
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("Timeout must be positive and finite")
        self._http = http.client.HTTPSConnection if url.scheme == "https" else http.client.HTTPConnection
        self._host, self._port = host, url.port
        self._path = url.path.rstrip("/") or "/v1"
        self.timeout = timeout

    def _request(self, route: str, body: dict | None = None) -> dict:
        # Direct connections ignore proxies. No redirects and no implicit retries.
        payload = None
        headers = {"Accept": "application/json"}
        if body is not None:
            payload = json.dumps(body, ensure_ascii=False, allow_nan=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        conn = self._http(self._host, self._port, timeout=self.timeout)
        try:
            conn.request("GET" if body is None else "POST", self._path + route, payload, headers)
            with conn.getresponse() as response:
                if response.status != 200:
                    raise ProviderError("http_failure", response.status)
                if response.headers.get_content_type() == "text/event-stream":
                    raise ProviderError("unexpected_stream")
                raw = response.read()
        except TimeoutError:
            raise ProviderError("timeout") from None
        except (OSError, http.client.HTTPException):
            raise ProviderError("transport_failure") from None
        finally:
            conn.close()
        try:
            obj = json.loads(raw)
        except (ValueError, RecursionError):
            raise ProviderError("invalid_json") from None
        if not isinstance(obj, dict) or obj.get("error") is not None:
            raise ProviderError("invalid_api_response")
        return obj

    def identity(self) -> dict:
        """Return comparable, allowlisted catalog facts, never a claim of verified weights."""
        data = self._request("/models").get("data")
        if not isinstance(data, list):
            raise ProviderError("invalid_catalog")
        models = [m for m in data if isinstance(m, dict) and m.get("id") == "qwen4"]
        if len(models) != 1:
            raise ProviderError("missing_or_ambiguous_qwen4")
        model = models[0]
        # Omit creation time, ownership, paths, unrelated models and live counters.
        reported = {}
        for key in ("max_context", "max_context_length", "context_length", "max_model_len", "n_ctx"):
            value = model.get(key)
            if type(value) is int and value > 0:
                reported[key] = value
        for key in ("weights_sha256", "model_sha256"):
            value = model.get(key)
            if isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F]{64}", value):
                reported[key] = value.lower()
        # Basalt reports the serving KV type separately from its list of
        # supported types. Replica identifiers and live availability can vary.
        meta = model.get("meta", {})
        basalt = model.get("basalt", {})
        reasoning = model.get("reasoning", {})
        if not all(isinstance(x, dict) for x in (meta, basalt, reasoning)):
            raise ProviderError("invalid_catalog_metadata")
        if type(meta.get("n_ctx")) is int and meta["n_ctx"] > 0:
            reported["meta_n_ctx"] = meta["n_ctx"]
        if basalt.get("kv") in ("fp32", "fp16", "bf16", "fp8", "int8", "int4"):
            reported["kv"] = basalt["kv"]
        known = ("none", "minimal", "low", "medium", "high", "max")
        if reasoning.get("default_effort") in known:
            reported["default_reasoning_effort"] = reasoning["default_effort"]
        if "supported_efforts" in reasoning:
            efforts = reasoning["supported_efforts"]
            if not isinstance(efforts, list) or "none" not in efforts:
                raise ProviderError("reasoning_cannot_be_disabled")
            reported["reasoning_efforts"] = [item for item in known if item in efforts]
        return {"provider": "basalt", "model": "qwen4", "api": "chat.completions",
                "weights_verified": False, "reported": reported}

    def __call__(self, body: dict) -> dict:
        if (not isinstance(body, dict) or body.get("model") != "qwen4"
                or body.get("reasoning_effort") != "none" or body.get("stream") is not False
                or type(body.get("n")) is not int or body["n"] != 1):
            raise ValueError("Expected one non-streaming qwen4 request with reasoning disabled")
        result = self._request("/chat/completions", body)
        _validate_response(result)
        return result

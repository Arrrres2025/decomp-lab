"""Small JSON-in/JSON-out checks in fresh local Docker containers.

Use a trusted Python image. Only positional arguments enter the container alongside
the program. This is a smoke-test harness, not a benchmark-specific evaluator.
"""

from __future__ import annotations

import hashlib
import json
import keyword
import re
import subprocess
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

DEFAULT_IMAGE = "python:3.11.9-slim-bookworm"
IMAGE_ID = re.compile(r"sha256:[0-9a-f]{64}")
CASE_SECONDS = 5
OUTPUT_LIMIT = 64 * 1024

# The guest sees neither expected values nor any other test cases. Keep ordinary
# prints away from the result channel. The host independently bounds that channel.
_GUEST = r"""
import json, os, sys
result_fd = os.dup(1)
with open(os.devnull, "wb") as sink:
    os.dup2(sink.fileno(), 1)
    os.dup2(sink.fileno(), 2)
request = json.load(sys.stdin)
scope = {"__name__": "__submission__"}
try:
    original = json.dumps(request["args"])
    exec(compile(request["source"], "<submission>", "exec"), scope)
    value = scope[request["entry"]](*request["args"])
    try:
        unchanged = json.dumps(request["args"]) == original
    except (TypeError, ValueError, RecursionError):
        unchanged = False
    data = json.dumps({"value": value, "unchanged": unchanged},
                      allow_nan=False, separators=(",", ":")).encode()
except BaseException:
    data = b'{"failed":true}'
with os.fdopen(result_fd, "wb") as channel:
    channel.write(data[:int(sys.argv[1]) + 1])
"""


def resolve_image(tag: str = DEFAULT_IMAGE) -> str:
    """Resolve only a preinstalled image. Never pull or fall back to a mutable tag."""
    if not tag or tag.startswith("-"):
        raise ValueError("Invalid Docker image reference")
    try:
        value = subprocess.run(
            ["docker", "image", "inspect", "--format", "{{.Id}}", tag],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            check=True, timeout=10, text=True,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        raise RuntimeError("Local Docker image unavailable") from None
    if not IMAGE_ID.fullmatch(value):
        raise RuntimeError("Docker did not provide an immutable image ID")
    return value


def _exchange(proc, data):
    with proc.stdin:
        proc.stdin.write(data)
    return proc.stdout.read(OUTPUT_LIMIT + 1)


def _remove(name):
    # Killing the CLI is insufficient if the daemon has already started the guest.
    subprocess.run(["docker", "rm", "-f", name], stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)


def _run_case(data: bytes, expected: str, image: str, preserve_args: bool) -> str:
    name = "decomp-lab-" + uuid.uuid4().hex
    command = [
        "docker", "run", "--rm", "--pull=never", "--name", name, "--network=none",
        "--read-only", "--user=65534:65534", "--cap-drop=ALL", "--security-opt=no-new-privileges",
        "--ipc=none", "--cpus=1", "--memory=128m", "--memory-swap=128m", "--pids-limit=16",
        "--ulimit=nofile=64:64", "--ulimit=core=0:0", "--log-driver=none",
        "-i", "--entrypoint=python", image, "-I", "-B", "-S", "-c", _GUEST, str(OUTPUT_LIMIT),
    ]
    # Bound both stdin writes and stdout reads, including a stalled Docker daemon.
    with ThreadPoolExecutor(max_workers=1) as worker, subprocess.Popen(
        command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
    ) as proc:
        try:
            deadline = time.monotonic() + CASE_SECONDS
            raw = worker.submit(_exchange, proc, data).result(timeout=CASE_SECONDS)
            if len(raw) > OUTPUT_LIMIT:
                return "fail"
            code = proc.wait(timeout=max(0, deadline - time.monotonic()))
        except (TimeoutError, subprocess.TimeoutExpired):
            return "timeout"
        finally:
            if proc.poll() is None:
                proc.kill()
                _remove(name)
    if code in (125, 126, 127):
        return "error"
    if code:
        return "fail"
    try:
        answer = json.loads(raw)
        if isinstance(answer, dict) and set(answer) == {"value", "unchanged"}:
            if preserve_args and answer["unchanged"] is not True:
                return "fail"
            if json.dumps(answer["value"], sort_keys=True, allow_nan=False) == expected:
                return "pass"
    except (ValueError, RecursionError):
        pass
    return "fail"


def grade_python(source: str, entry: str, cases: list[dict], image: str) -> dict:
    """Compare exact JSON results locally. Cases may require preserve_args=True."""
    if not IMAGE_ID.fullmatch(image):
        raise ValueError("Expected an immutable Docker image ID")
    if not entry.isidentifier() or keyword.iskeyword(entry) or not isinstance(source, str):
        raise ValueError("Expected Python source and a function name")
    if not isinstance(cases, list) or not cases:
        raise ValueError("At least one case is required")
    prepared = []
    for case in cases:
        if not isinstance(case, dict) or not isinstance(case.get("args"), list) or "expected" not in case:
            raise ValueError("Each case needs positional args and an expected result")
        preserve = case.get("preserve_args", False)
        if type(preserve) is not bool:
            raise ValueError("preserve_args must be a boolean")
        payload = dict(source=source, entry=entry, args=case["args"])
        prepared.append((json.dumps(payload, allow_nan=False).encode(),
                         json.dumps(case["expected"], sort_keys=True, allow_nan=False), preserve))
    outcomes = []
    for data, expected, preserve in prepared:
        try:
            status = _run_case(data, expected, image, preserve)
        except (OSError, subprocess.SubprocessError):
            status = "error"
        outcomes.append(status)
        if status == "error":
            break
    status = next(s for s in ("error", "timeout", "fail", "pass") if s in outcomes)
    return dict(ok=status == "pass", passed=outcomes.count("pass"), total=len(cases),
                status=status, image=image, program_sha256=hashlib.sha256(source.encode()).hexdigest())

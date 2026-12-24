"""Typed Python grading. One local container per submission, one fresh child per input."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import keyword
import math
from pathlib import Path
import re
import subprocess
import time
import uuid

from .benchmarks.typed import encode, fingerprint

DEFAULT_IMAGE = "python:3.11.9-slim-bookworm"
IMAGE_ID = re.compile(r"sha256:[0-9a-f]{64}")
CASE_SECONDS = 5
OUTPUT_LIMIT = 64 * 1024
_GUEST = "\n".join((Path(__file__).with_name("benchmarks") / path).read_text(encoding="utf-8")
                  for path in ("typed.py", "typed_guest.py"))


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


def _remove(name):
    subprocess.run(["docker", "rm", "-f", name], stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)


def _call(proc, data):
    with proc.stdin:
        proc.stdin.write(data)
    return proc.stdout.read(OUTPUT_LIMIT + 1)


def exchange(command, name, data, timeout):
    """Bound a whole native suite, including startup and Docker transport."""
    with ThreadPoolExecutor(max_workers=1) as worker, subprocess.Popen(
        command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
    ) as proc:
        try:
            deadline = time.monotonic() + timeout
            raw = worker.submit(_call, proc, data).result(timeout=timeout)
            if len(raw) > OUTPUT_LIMIT:
                raise ValueError("Exceeded Docker reply limit")
            return raw, proc.wait(timeout=max(0, deadline - time.monotonic()))
        finally:
            if proc.poll() is None:
                proc.kill()
                _remove(name)


def _send_one(proc, packet):
    proc.stdin.write(packet)
    proc.stdin.flush()
    data = proc.stdout.readline(1025)
    if len(data) > 1024 or not data.endswith(b"\n"):
        raise ValueError("Malformed grader reply")
    return json.loads(data)


def _batch(config, prepared, image):
    name = "decomp-lab-" + uuid.uuid4().hex
    command = [
        "docker", "run", "--rm", "--pull=never", "--name", name, "--network=none",
        "--read-only", "--user=65534:65534", "--cap-drop=ALL", "--security-opt=no-new-privileges",
        "--ipc=none", "--cpus=1", "--memory=128m", "--memory-swap=128m", "--pids-limit=16",
        "--ulimit=nofile=64:64", "--ulimit=core=0:0", "--log-driver=none",
        "-i", "--entrypoint=python", image, "-I", "-B", "-S", "-c", _GUEST,
    ]
    outcomes = []
    with ThreadPoolExecutor(max_workers=1) as worker, subprocess.Popen(
        command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
    ) as proc:
        try:
            for idx, (packet, expected, preserve) in enumerate(prepared):
                # Wait for this isolated child to exit before sending any later input.
                reply = worker.submit(_send_one, proc, (config if idx == 0 else b"") + packet)
                row = reply.result(timeout=CASE_SECONDS)
                status = row["status"]
                if status == "ok":
                    passed = row["digest"] == expected and (not preserve or row["unchanged"] is True)
                    outcomes.append("pass" if passed else "fail")
                elif status in ("exception", "output_limit", "timeout"):
                    outcomes.append("timeout" if status == "timeout" else "fail")
                else:
                    raise ValueError("Unknown grader status")
            proc.stdin.close()
            if proc.wait(timeout=CASE_SECONDS) != 0:
                outcomes.append("error")
        except (TimeoutError, subprocess.TimeoutExpired):
            outcomes.append("timeout")
        except (ValueError, TypeError, KeyError, OSError, subprocess.SubprocessError):
            outcomes.append("error")
        finally:
            if proc.poll() is None:
                proc.kill()
                _remove(name)
    return outcomes


def grade_python(source: str, entry: str, cases: list[dict], image: str) -> dict:
    if not IMAGE_ID.fullmatch(image):
        raise ValueError("Expected an immutable Docker image ID")
    if not entry.isidentifier() or keyword.iskeyword(entry) or not isinstance(source, str):
        raise ValueError("Expected Python source and a function name")
    if not isinstance(cases, list) or not cases:
        raise ValueError("At least one case is required")
    config = json.dumps(dict(source=source, entry=entry, seconds=math.ceil(CASE_SECONDS),
                             output_limit=OUTPUT_LIMIT)).encode() + b"\n"
    prepared = []
    for case in cases:
        if not isinstance(case, dict) or not isinstance(case.get("args"), list) or "expected" not in case:
            raise ValueError("Each case needs positional args and an expected result")
        preserve = case.get("preserve_args", False)
        if type(preserve) is not bool:
            raise ValueError("preserve_args must be a boolean")
        packet = json.dumps(encode(case["args"], typed=True)).encode() + b"\n"
        prepared.append((packet, fingerprint(case["expected"]), preserve))
    try:
        outcomes = _batch(config, prepared, image)
    except (OSError, subprocess.SubprocessError):
        outcomes = ["error"]
    status = next(s for s in ("error", "timeout", "fail", "pass") if s in outcomes)
    return dict(ok=status == "pass", passed=outcomes.count("pass"), total=len(cases),
                status=status, image=image, program_sha256=sha256(source.encode()).hexdigest())

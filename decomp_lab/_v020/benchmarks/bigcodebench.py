"""Native BigCodeBench v0.1.4 scoring. Never execute a submission on the host."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import uuid

from .. import sandbox

# Same immutable image routing as the validated bcb-distributed-20261223 run.
READY = "sha256:be12f1d6a321dbe176288105091865d2fd827b9fef44d9a81205404a7752b09c"
COMPAT = "sha256:d81615bfce65fc60ce1f5508634e3f2daf49f8291d44bc713396589781b63619"
UNROUTED = frozenset({101, 176, 205, 272, 314, 363, 590, 774, 1005, 1012})
GUEST = Path(__file__).with_name("bcb_guest.py").read_text(encoding="utf-8")


def image_for(number):
    if type(number) is not int or not 0 <= number < 1140 or number in UNROUTED:
        raise ValueError("No verified image route for this BigCodeBench task")
    return COMPAT if number in (111, 276) else READY


def grade(number, source, entry, inputs, image):
    uid = f"BigCodeBench/{number}"
    if image != image_for(number):
        raise ValueError("Unexpected BigCodeBench image")
    if (len(inputs) != 1 or inputs[0].get("task_id") != uid or entry != "task_func"
            or not re.fullmatch("[a-f0-9]{64}", inputs[0].get("prompt_sha256", ""))):
        raise ValueError("BigCodeBench requires one matching native test suite")
    config = dict(source=source, task_id=uid, prompt_sha256=inputs[0]["prompt_sha256"])
    name = "decomp-bcb-" + uuid.uuid4().hex
    command = [
        "docker", "run", "--rm", "--pull=never", "--name", name, "--network=none", "--read-only",
        "--cap-drop=ALL", "--security-opt=no-new-privileges", "--user=65534:65534",
        "--memory=4g", "--cpus=2", "--pids-limit=256", "--log-driver=none",
        "--tmpfs=/tmp:rw,exec,nosuid,nodev,size=1g,mode=1777", "--workdir=/tmp",
        "-e", "HOME=/tmp", "-e", "MPLBACKEND=Agg", "-e", "HF_HUB_OFFLINE=1",
        "-e", "OPENBLAS_NUM_THREADS=1", "-e", "OMP_NUM_THREADS=1",
        "-e", "PYTHONHASHSEED=0", "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "PYTHONPATH=",
        "-e", "BIGCODEBENCH_OVERRIDE_PATH=/opt/bcb/full-v0.1.4.jsonl",
        "-i", "--entrypoint=python", image, "-s", "-B", "-u", "-c", GUEST,
    ]
    digest = sha256(source.encode()).hexdigest()
    status = "error"
    try:
        raw, code = sandbox.exchange(command, name, json.dumps(config).encode(), 90)
        records = [json.loads(line[7:]) for line in raw.splitlines() if line.startswith(b"BCBROW ")]
        if code == 0 and len(records) == 1:
            row = records[0]
            if type(row) is dict and row.get("task_id") == uid and row.get("source") == digest:
                status = {"pass": "pass", "fail": "fail", "timeout": "timeout"}.get(
                    row.get("status"), "error")
    except (TimeoutError, subprocess.TimeoutExpired):
        status = "timeout"
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return dict(ok=status == "pass", passed=int(status == "pass"), total=1,
                status=status, image=image, program_sha256=digest, task_id=uid)

"""Entry point sent verbatim to the pinned, offline BigCodeBench image."""
import hashlib
import json
import os
import random
import sys


def main():
    # Adapted from the project's bcb-distributed-20261223/node/score/guest.py.
    # Load the native test suite ONLY here, after construction has been sealed.
    import bigcodebench.eval as evaluation
    from bigcodebench.data import get_bigcodebench
    from bigcodebench.evaluate import check_correctness
    from faker import Faker
    import numpy as np

    if os.getuid() != 65534 or sys.flags.hash_randomization != 0:
        raise RuntimeError("Unexpected evaluator settings")
    cfg = json.load(sys.stdin)
    db = get_bigcodebench(subset="full")
    task = db[cfg["task_id"]]
    if (len(db) != 1140
            or hashlib.sha256(task["complete_prompt"].encode()).hexdigest() != cfg["prompt_sha256"]):
        raise ValueError("Complete stub mismatch")

    native = evaluation.unsafe_execute

    def seeded(*args, **kwargs):
        random.seed(0)
        np.random.seed(0)
        Faker.seed(0)
        return native(*args, **kwargs)

    evaluation.unsafe_execute = seeded
    result = check_correctness(0, task, cfg["source"], 30720, 30720, 10, None, 1, 20)
    if result["task_id"] != cfg["task_id"] or result["solution"] != cfg["source"]:
        raise ValueError("Mismatched BigCodeBench submission")
    receipt = dict(task_id=result["task_id"], status=result["base"][0],
                   source=hashlib.sha256(result["solution"].encode()).hexdigest())
    print("BCBROW " + json.dumps(receipt), flush=True)


if __name__ == "__main__":
    main()

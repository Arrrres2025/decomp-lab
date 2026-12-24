"""Appended to typed.py and run in Docker. The host sends one input at a time."""
import os
import signal
import sys


def run_submission(source, entry, args, output_limit):
    before = fingerprint(args, ordered=True)
    namespace = {"__name__": "__submission__"}
    exec(compile(source, "<submission>", "exec"), namespace)
    result = namespace[entry](*args)
    packed = _json(encode(result, typed=True, canonical=True)).encode()
    if len(packed) > output_limit:
        return {"status": "output_limit"}
    unchanged = before == fingerprint(args, ordered=True)
    return {"status": "ok", "digest": hashlib.sha256(packed).hexdigest(), "unchanged": unchanged}


def isolated(config, args):
    r, w = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.close(r)
        # Fresh globals and OS process per input. No access to the host's answer key.
        with open(os.devnull, "rb+") as null:
            for fd in (0, 1, 2):
                os.dup2(null.fileno(), fd)
        signal.alarm(config["seconds"])
        try:
            result = run_submission(config["source"], config["entry"], args, config["output_limit"])
        except BaseException:
            result = {"status": "exception"}
        os.write(w, json.dumps(result).encode())
        os._exit(0)
    os.close(w)
    _, status = os.waitpid(pid, 0)
    with os.fdopen(r, "rb") as pipe:
        packet = pipe.read(1024)
    if os.WIFSIGNALED(status) and os.WTERMSIG(status) == signal.SIGALRM:
        return {"status": "timeout"}
    if status or not packet:
        return {"status": "exception"}
    return json.loads(packet)


def main():
    config = json.loads(sys.stdin.readline())
    for line in sys.stdin:
        print(json.dumps(isolated(config, decode(json.loads(line)))), flush=True)


if __name__ == "__main__":
    main()

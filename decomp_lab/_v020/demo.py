"""Deterministic fixtures for offline testing. No benchmark results."""
import json


class Script:
    def __init__(self, responses):
        self.responses = iter(responses)

    def __call__(self, body):
        result = next(self.responses)
        if isinstance(result, dict):
            name = body["tools"][0]["function"]["name"]
            call = dict(type="function", id="example",
                        function=dict(name=name, arguments=json.dumps(result)))
            msg, reason = dict(content=None, tool_calls=[call]), "tool_calls"
        else:
            msg, reason = dict(content=result), "stop"
        return dict(model="qwen4", choices=[dict(message=msg, finish_reason=reason)])


def example(method, task):
    """Assign identical synthetic intermediate results to check information boundaries."""
    if method.assembly == "modular":
        from .modular import fixture
        return fixture(method, task)
    q1, q2 = "What input is expected?", "What must be returned?"
    a1, a2 = task.public["task_description"], task.public["expected_output"]
    design = "H1 [High-Level] Process inputs\n  I1 [Intermediate-Level] Prepare output\n    D1 [Detailed-Level] " + a2
    solutions = {
        "codes": "Return the sorted unique codes separated by | with no spaces.",
        "span": "def span(values):\n    return max(values) - min(values)",
        "streak": ("def longest_streak(readings, threshold):\n"
                   "    best = run = 0\n"
                   "    for x in readings:\n"
                   "        run = run + 1 if x is not None and x >= threshold else 0\n"
                   "        best = max(best, run)\n"
                   "    return best")
    }
    def fixtures():
        # Script by role, so an additional registered flow can reuse the same fixtures.
        flow, previous = method.flow(), None
        while True:
            try:
                step = flow.send(previous)
            except StopIteration:
                return
            i = len(step.history)
            if step.role == "deliver":
                yield "[Working Notes]\nMock working notes.\n[Solution]\n" + solutions[task.id]
                return
            if step.role == "list_questions":
                previous = dict(questions=[q1, q2])
            elif step.role == "route":
                previous = (dict(handler="solve", question=[q1, q2][i]) if i < 2
                            else dict(handler="integrate", question=""))
            elif step.role == "answer":
                previous = {q1:a1, q2:a2}[step.question]
            elif step.role == "design":
                previous = design
            else:
                raise ValueError(f"Missing offline fixture for {step.role}")
            yield previous

    return Script(fixtures())

"""Example registration in memory. This does not change the seven released arms."""
from dataclasses import replace
import sys

from decomp_lab.core import Step
from decomp_lab.demo import example
from decomp_lab.engine import build
from decomp_lab.examples import examples
from decomp_lab.methods.decomp import METHOD as parent


def flow():
    decision = yield Step("route")
    question = decision["question"]
    if decision["handler"] != "solve" or not question.strip():
        raise ValueError("Expected one initial delegation")
    answer = yield Step("answer", question=question)
    yield Step("deliver", history=((question, answer),))


METHOD = replace(
    parent,
    id="one_question",
    version="0.1.0",
    name="One question",
    timing="static",
    family="Static decomposition / holistic delivery",
    summary="Ask a single question before producing the solver.",
    graph=("Task", "Delegate once", "Answer", "Deliver"),
    mechanism={**parent.mechanism,
               "规划": "Use the first routing decision only.",
               "委派": "Delegate exactly one subproblem.",
               "停止": "Deliver after the first answer."},
    changes="Illustrative ablation of the single-layer DecomP adapter.",
    flow=flow,
)


if __name__ == "__main__":
    from decomp_lab.methods import registry

    temporary = registry(sys.modules[__name__])
    method = temporary["one_question"]
    task = examples()[0]
    record = build(task, method, example(method, task))
    steps = [c["role"] for c in record["calls"]]
    if not record["seal"] or steps != ["route", "answer", "deliver"]:
        raise RuntimeError(record["error"] or "Unexpected trajectory")
    print(method.id, " | ", " -> ".join(steps), " | scripted, unscored")

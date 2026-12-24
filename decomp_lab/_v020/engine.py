"""Common interpreter for single- and multi-component solver construction."""
from __future__ import annotations

from collections import deque
from copy import deepcopy

from .core import Policy, Step, Task, Method, digest, sha
from .protocol import render, decode, package, runtime_request
from .provider import _validate_response, measure


class InvalidOutput(ValueError):
    """Model output or an observed rejection. Never use it to request a replacement."""


class ContractError(RuntimeError):
    """Configuration, provenance or flow violation. Never score it as a model error."""


def exchange(stage, calls, send, policy=Policy()):
    nominal = stage["request"]
    options = {k: v for k, v in nominal.items() if k not in {"messages", "tools", "tool_choice"}}
    if options != policy.options():
        raise ContractError("Methods cannot override the policy")
    if hasattr(send, "transact"):
        record = send.transact(deepcopy(nominal), policy)
    else:
        budget = measure(send, nominal, policy)
        body = dict(nominal, max_tokens=budget["effective"])
        sent = budget["effective"] > 0
        response = send(deepcopy(body)) if sent else {"error": "context_overflow"}
        record = dict(request=body, sha256=digest(body), response=response, sent=sent,
                      budget=budget, response_sha256=digest(response))
    row = dict(stage, **record, index=len(calls))
    calls.append(row)
    response = row["response"]
    if response.get("error") is not None:
        raise InvalidOutput(str(response["error"]))
    _validate_response(response, policy)
    try:
        return decode(response, nominal.get("tools", [None])[0])
    except (ValueError, TypeError, KeyError, IndexError, RecursionError) as err:
        raise InvalidOutput(str(err)) from err


def classify(exc):
    if isinstance(exc, SyntaxError):
        return "syntax"
    msg = str(exc).lower()
    for kind in ("context_overflow", "context_rejected", "http_failure", "transport_unknown",
                 "delegation_limit", "build_call_limit", "run_call_limit", "depth_limit"):
        if kind in msg:
            return kind
    for fragment, kind in (("length", "output_truncated"), ("signature", "signature"),
                           ("solution]", "submission_boundary"), ("python function", "entry_format"),
                           ("top-level", "entry_format"), ("import", "imports"), ("decorator", "entry_format"),
                           ("tool", "structured_output"), ("planner", "structured_output"),
                           ("question", "delegation"), ("cyclic", "dependency_cycle"), ("cycle", "dependency_cycle")):
        if fragment in msg:
            return kind
    return "invalid_output"


def build(task: Task, method: Method, send, policy=Policy(), *, repetition=1):
    """Return one submission, with no evaluation cases in scope."""
    result = dict(method=method.id, version=method.version, task=task.id, repetition=repetition,
                  public_sha256=digest(task.public), policy_sha256=digest(policy.manifest()),
                  status="failed", error="", error_kind="", calls=[], artifact="", seal="",
                  modules=[], bindings={}, has_notes=False, strict_format=None, format_mode="",
                  artifact_kind=("prompt_graph" if method.assembly == "modular" else "prompt")
                  if task.kind == "text" else "python")
    calls = result["calls"]

    def ask(stage):
        if len(calls) >= policy.max_build_calls:
            raise InvalidOutput("build_call_limit")
        if stage["phase"] != "build":
            raise ContractError("Only build requests are allowed here")
        return exchange(stage, calls, send, policy)

    try:
        if method.assembly == "modular":
            from .modular import construct
            obj = construct(task, method, policy, ask)
            if not obj["modules"] or not obj["artifact"]:
                raise ContractError("Missing local implementations")
            obj["seal"] = sha(obj["artifact"])
            obj.setdefault("format_mode", "+".join(sorted({m.get("format_mode", "raw") for m in obj["modules"]})))
            obj.setdefault("strict_format", all(m.get("strict_format", True) for m in obj["modules"]))
        else:
            obj = _holistic(task, method, policy, ask)
        result.update(obj, status="built")
    except (ValueError, SyntaxError, RecursionError) as error:
        result.update(error=f"InvalidOutput: {error}", error_kind=classify(error))
    return result


def _holistic(task, method, policy, ask):
    flow = method.flow()
    completed, planned = (), deque()
    design = feedback = None
    while True:
        try:
            step = flow.send(feedback)
        except StopIteration as exc:
            raise ContractError("Flow stopped without delivery") from exc
        if not isinstance(step, Step):
            raise ContractError("Expected a Step")
        if step.role not in {"answer", "deliver", *method.stages}:
            raise ContractError("Undeclared stage")
        if step.history != completed:
            raise ContractError("Invalid order, omitted history or invented information")
        if step.role != "deliver" and (step.design is not None or step.plan_first):
            raise ContractError("Delivery guidance outside the delivery stage")
        if step.role == "deliver":
            if step.design != design or step.plan_first != ("plan" in method.extras):
                raise ContractError("Unexpected final guidance")
            if planned:
                raise ContractError("Unanswered delegation")
        if step.role == "answer":
            if not planned or planned.popleft() != step.question:
                raise ContractError("Undeclared or reordered question")
            if len(completed) >= policy.max_delegations:
                raise InvalidOutput("delegation_limit")
        elif step.question is not None or planned:
            raise ContractError("Invalid question sequence")
        feedback = ask(render(task, method, step, policy))
        if step.role == "answer":
            completed += ((step.question, feedback),)
        elif step.role == "design":
            design = feedback
        elif step.role == "list_questions":
            if len(feedback["questions"]) > policy.max_delegations:
                raise InvalidOutput("delegation_limit")
            planned.extend(feedback["questions"])
        elif step.role == "route" and feedback["handler"] == "solve":
            planned.append(feedback["question"])
        elif step.role == "deliver":
            end = object()
            if next(flow, end) is not end:
                raise ContractError("A flow cannot generate another candidate after delivery")
            return package(task, feedback, format_policy=policy.format_policy)


def answer(prompt, text, send, policy=Policy(), *, graph=False):
    calls = []

    def invoke(system, value, node):
        if len(calls) >= policy.max_run_calls:
            raise InvalidOutput("run_call_limit")
        stage = runtime_request(system, value, policy)
        stage.update(node=node, scope=dict(full_task=False, origin="封存节点与当前运行输入"))
        return exchange(stage, calls, send, policy)

    try:
        if graph:
            from .modular import run_text
            output = run_text(prompt, text, invoke)
        else:
            output = invoke(prompt, text, "entry")
        return calls, output, ""
    except (ValueError, RecursionError) as exc:
        return calls, "", str(exc)

"""Shared build interpreter. Flows receive only validated intermediate results."""
from __future__ import annotations

from collections import deque
from copy import deepcopy

from .core import Policy, Step, Task, Method, digest
from .protocol import render, decode, package, runtime_request
from .provider import _validate_response


class InvalidOutput(ValueError):
    """A completed model call violated the declared response contract."""


class ContractError(RuntimeError):
    """Configuration, provenance or flow violation. Never score it as a model error."""


def exchange(stage, calls, send):
    body = stage["request"]
    row = dict(stage, index=len(calls), sha256=digest(body))
    response = send(deepcopy(body))
    _validate_response(response)
    calls.append(dict(row, response=response, response_sha256=digest(response)))
    try:
        return decode(response, body.get("tools", [None])[0])
    except (ValueError, TypeError, KeyError, IndexError, RecursionError) as err:
        raise InvalidOutput(str(err)) from err


def build(task: Task, method: Method, send, policy=Policy()):
    """Build one sealed artifact. No evaluator, answer key or runtime input is in scope."""
    result = dict(method=method.id, version=method.version, task=task.id,
                  public_sha256=digest(task.public), policy_sha256=digest(policy.manifest()),
                  status="failed", error="", calls=[], artifact="", seal="", has_notes=False)
    calls = result["calls"]
    flow = method.flow()
    completed, planned = (), deque()
    design = feedback = None
    try:
        for _ in range(policy.max_build_calls):
            try:
                step = flow.send(feedback)
            except ValueError as err:
                raise InvalidOutput(str(err)) from err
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
            stage = render(task, method, step, policy)
            feedback = exchange(stage, calls, send)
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
                try:
                    result.update(package(task, feedback), status="built")
                except (ValueError, SyntaxError, TypeError, RecursionError) as err:
                    raise InvalidOutput(str(err)) from err
                return result
        raise InvalidOutput("build_call_limit")
    except InvalidOutput as error:
        # Invalid responses consume their original opportunity. No corrective prompt.
        result["error"] = f"{type(error).__name__}: {error}"
        return result


def answer(prompt, text, send, policy=Policy()):
    calls = []
    try:
        output = exchange(runtime_request(prompt, text, policy), calls, send)
        return calls, output, ""
    except InvalidOutput as exc:
        return calls, "", str(exc)

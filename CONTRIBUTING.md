# Contributing a decomposition method

A useful contribution lets a reader answer two questions. What did the original method decide, and which of those decisions can a reviewer recover from the trace?

## Try a small change

Use a separate checkout for development. Adding a Python file under `decomp_lab/methods/` changes the implementation digest even before registration. Keep an unmodified checkout of the release to verify its archived batches.

The [one-question example](examples/one_question.py) inherits DecomP's first routing request. After a single intermediate answer, it always delivers. This tests a different stopping rule with the same initial planner. To try it without editing the registry, run `python3 -B -m examples.one_question`.

For a permanent registration in your development checkout, start with the same module.

```sh
cp examples/one_question.py decomp_lab/methods/one_question.py
```

In [the registry](decomp_lab/methods/__init__.py), import the module and add it to the existing call. Keep the `registry` function intact.

```diff
-METHODS = registry(direct, plan_and_solve, mot, least_to_most, decomp, parsel, code_as_policies)
+from . import one_question
+
+METHODS = registry(direct, plan_and_solve, mot, least_to_most, decomp, parsel, code_as_policies,
+                   one_question)
```

```sh
python3 -B -m decomp_lab list
python3 -B -m examples.try_methods one_question --task span
python3 -B -m decomp_lab demo --out scratch/extended
```

Expect `route -> answer -> deliver`. Open `scratch/extended/index.html` to inspect the rendered messages and policy. This example demonstrates the interface. The released registry contains only the seven methods described in the [README](README.md#registered-methods).

## Specify the intervention

Each module exports one [`METHOD`](decomp_lab/core.py). Choose a stable ID, version, name, timing and assembly. Record paper and upstream implementation links, preferably pinned to commits. Explain the retained behavior, removed optimizations and any task-domain adaptations. Update the graph, summary and visibility description for the viewer.

The five mechanism keys in the current interface are fixed.

| Key | What a reviewer should learn |
| --- | --- |
| `规划` · Planning | When is the work chosen? Can an answer change the remainder? |
| `委派` · Delegation | Who creates the subproblem and what does the solver receive? |
| `信息传递` · Information flow | Which answers, interfaces or call sites are visible? |
| `停止` · Stopping | Which decision ends expansion? Can an entry solve the task directly? |
| `组合` · Composition | Does the solver preserve earlier implementations or write a complete final solution? |

## Choose a workflow

A zero-argument `flow()` generator yields [`Step`](decomp_lab/core.py) values. The engine sends the decoded result of a step back to the generator. Implement the smallest set of instructions needed for the method. Use a [`Stage`](decomp_lab/core.py) for a planner that needs its own response format. Keep shared roles, such as `answer`, `deliver` and `run`, under engine control.

| Pattern | Steps | Reference |
| --- | --- | --- |
| Design then implement | `design` → `deliver` with the full design | [MoT](decomp_lab/methods/mot.py) |
| Fixed list | `list_questions` → ordered `answer` steps → `deliver` | [Least-to-Most](decomp_lab/methods/least_to_most.py) |
| Adaptive delegation | `route` → `answer` → repeat until integration → `deliver` | [DecomP](decomp_lab/methods/decomp.py) |
| Fixed graph | `plan_modules` → dependency-first `solve_module` steps → `compose` | [Parsel](decomp_lab/methods/parsel.py) |
| Recursive discovery | `solve_module` → resolve new calls depth first → `compose` | [Code as Policies](decomp_lab/methods/code_as_policies.py) |

The [holistic interpreter](decomp_lab/engine.py) checks complete question and answer prefixes. The [modular interpreter](decomp_lab/modular.py) checks schedules, visibility and binding. A new schedule with cycles, sibling implementations, mutable shared state or runtime replanning requires explicit interpreter, budget and replay support. Document those changes separately. Avoid exposing hidden inputs or adding unconstrained model calls to make a new flow fit.

Adapters run as trusted Python code. Review them before importing. They must use the interpreter for every model call and must never read evaluation cases, access a scorer, change sampling settings, retry a response or inspect external state.

## Test the change

- Add deterministic responses in the [demo fixtures](decomp_lab/demo.py) or the [modular fixtures](decomp_lab/modular.py) where needed. Exercise a minimal valid path, representative expansion, natural stopping, bad output and budget exhaustion.
- Check the ordered history or projected node context. Compare identical roles on identical inputs byte for byte. Include a test that rejects a forbidden dependency or information leak.
- Add the adapter to the documentation and update expectations that enumerate methods. Preserve existing controls and original batch locks. Use a fresh directory for new batches.
- Inspect the offline report. Verify that graph labels, method-only instructions, costs and failures match the receipts. Document whether a reference is declared, statically reachable or observed at runtime.

```sh
python3 -B -m unittest discover -s tests -v
python3 -B -m examples.try_methods
python3 -B -m decomp_lab demo --out scratch/demo
```

Tests that require a local Docker image may skip when it is unavailable. The [optional viewer check](tests/ui/check_review.py) uses Playwright and Chromium or Chrome. For a pull request, include the source citation, adaptation notes, control differences and offline test results. Review every example for personal data, credentials, restricted benchmark inputs and reference answers before sharing.

<p align="center">
  <img src="docs/assets/mark.svg" width="56" alt="">
</p>
<h1 align="center">Decomp Lab</h1>
<p align="center"><strong>How does task decomposition change the solver a language model builds?</strong></p>
<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#registered-methods">Methods &amp; papers</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#experimental-controls">Controls</a> ·
  <a href="#register-a-method">Contribute a method</a> ·
  <a href="README.zh-CN.md">中文</a>
</p>
<p align="center">
  <a href="https://github.com/Arrrres2025/decomp-lab/releases/tag/v0.2.1">v0.2.1</a> &nbsp;·&nbsp;
  Python 3.11+ &nbsp;·&nbsp; <a href="LICENSE">MIT</a> &nbsp;·&nbsp;
  <a href="https://github.com/Arrrres2025/decomp-lab/archive/refs/tags/v0.2.1.zip">Download source</a>
</p>

Decomp Lab compares **six decomposition strategies and a direct baseline** under a shared experimental protocol. Give each method the same public task description. It builds a reusable solver, either Python code or a prompt program. Freeze the result, run it on held-out inputs, then inspect every model request, intermediate decision and score.

A small example shows why the trace matters. On our [routing task](docs/acceptance-v021.md), a prompt change made all five Parsel helpers reachable from the entry point, up from zero. The solver then passed **one fewer test**. You can inspect the two implementations side by side and measure composition separately from correctness.

<h4 align="center">Collaborating institutions</h4>
<p align="center">
  <a href="https://www.cityu.edu.hk/"><img align="middle" width="198" src="docs/assets/partners/cityuhk.svg" alt="City University of Hong Kong"></a>&nbsp;&nbsp;&nbsp;
  <a href="https://www.cuhk.edu.hk/"><img align="middle" width="126" src="docs/assets/partners/cuhk.svg" alt="The Chinese University of Hong Kong"></a>&nbsp;&nbsp;&nbsp;
  <a href="https://sengital.com/about/"><img align="middle" width="72" src="docs/assets/partners/sengital.png" alt="Sengital Group"></a>&nbsp;&nbsp;&nbsp;
  <a href="https://poffices.ai/"><img align="middle" width="138" src="docs/assets/partners/poffices.png" alt="Poffices.ai"></a>&nbsp;&nbsp;&nbsp;
  <img align="middle" width="55" src="docs/assets/partners/mindlab.svg" alt="MindLab">&nbsp;<strong>MindLab</strong>
</p>

## Quick start

**Inspect the real runs without installing anything.** [Download the standalone viewer](https://github.com/Arrrres2025/decomp-lab/releases/download/v0.2.1/decomp-lab-v0.2.1-review.html) and open it in a browser. The same file ships as `review-v021/index.html`. It contains 28 build attempts across two versions, including failures, and 139 recorded Qwen4 calls. The interface is in Chinese. The full English model requests are also [readable directly on GitHub](review-v021/prompts/README.md).

**Exercise all seven methods offline.** Use Python 3.11 or later from the source directory. The examples require only the standard library.

```sh
git clone https://github.com/Arrrres2025/decomp-lab.git
cd decomp-lab
python3 -B -m examples.try_methods
```

Expect `Built 21/21 solvers` across three synthetic tasks. This runs the actual method flows, prompt renderer, parser, composition and audit checks with **scripted responses**. It makes no model requests, executes no generated code and assigns no scores.

```sh
# Compare two methods on one task
python3 -B -m examples.try_methods parsel code_as_policies --task span

# Save all request bodies and scripted responses for a single method
python3 -B -m examples.try_methods least_to_most --task codes --json > trace.json

# Generate your own offline viewer in scratch/demo/index.html
python3 -B -m decomp_lab demo --out scratch/demo
```

In the `span` example, Parsel declares the helper first. Code as Policies discovers it while writing the entry function. Both retain the two implementations.

```text
parsel              plan_modules → bounds → span → compose
code_as_policies    span → bounds → compose
```

**Prefer an installed CLI?** Run `python3 -m pip install .` or install the wheel from the [release](https://github.com/Arrrres2025/decomp-lab/releases/tag/v0.2.1). Then use `decomp-lab list` and `decomp-lab demo --out scratch/demo`. The source checkout includes the additional examples, tests and historical batches.

## Registered methods

**When is the work decided?** A static plan fixes the work before implementation. A dynamic method can change what remains after seeing an intermediate result.

**What survives into the solver?** Holistic delivery writes one complete solution using the available context. Modular composition retains separately generated implementations and binds them by interface.

| Planning | Holistic delivery | Modular composition |
| --- | --- | --- |
| Static | Plan-and-Solve · MoT · Least-to-Most | Parsel |
| Dynamic | DecomP | Code as Policies |

Direct sits outside this matrix. It permits working notes and leaves decomposition unspecified. The classification describes the **adapters in this release**. For example, MoT produces a design tree, but only the final generation implements the solver.

| Implementation | Controlled mechanism | Original paper | Recorded calls |
| --- | --- | --- | --- |
| [Direct](decomp_lab/methods/direct.py) | Deliver once with no prescribed plan. | Project baseline | [Trace](review-v021/prompts/direct.md) |
| [Plan-and-Solve](decomp_lab/methods/plan_and_solve.py) | Plan and execute within one response. | [Plan-and-Solve Prompting: Improving Zero-Shot Chain-of-Thought Reasoning by Large Language Models](https://arxiv.org/abs/2305.04091) | [Trace](review-v021/prompts/plan_and_solve.md) |
| [MoT](decomp_lab/methods/mot.py) | Design a hierarchy, then generate from the whole tree. | [MoT: Modularization-of-Thought Prompting for Effective Code Generation](https://arxiv.org/abs/2503.12483) | [Trace](review-v021/prompts/mot.md) |
| [Least-to-Most](decomp_lab/methods/least_to_most.py) | List questions up front, answer in order and integrate the full history. | [Least-to-Most Prompting Enables Complex Reasoning in Large Language Models](https://arxiv.org/abs/2205.10625) | [Trace](review-v021/prompts/least_to_most.md) |
| [DecomP](decomp_lab/methods/decomp.py) | Delegate one question at a time until the router chooses to integrate. | [Decomposed Prompting: A Modular Approach for Solving Complex Tasks](https://arxiv.org/abs/2210.02406) | [Trace](review-v021/prompts/decomp.md) |
| [Parsel](decomp_lab/methods/parsel.py) | Declare a fixed dependency graph, implement dependencies first and bind by name. | [Parsel: Algorithmic Reasoning with Language Models by Composing Decompositions](https://arxiv.org/abs/2212.10561) | [Trace](review-v021/prompts/parsel.md) |
| [Code as Policies](decomp_lab/methods/code_as_policies.py) | Generate the entry first and recursively resolve missing calls. | [Code as Policies: Language Model Programs for Embodied Control](https://arxiv.org/abs/2209.07753) | [Trace](review-v021/prompts/code_as_policies.md) |

Each [adapter](decomp_lab/methods/) records its sources and changes. DecomP uses a single routing layer. Parsel omits candidate search. Code as Policies discovers Python calls statically. MoT and both modular methods extend the original ideas to text tasks. These adaptations support controlled comparisons and can produce different results from the original systems.

## Architecture

[![A shared interpreter turns a public task, registered method and policy into a frozen solver. Evaluation begins after the entire build batch closes.](docs/assets/architecture.svg)](docs/assets/architecture.svg)

1. **Lock the comparison.** The [batch controller](decomp_lab/batch.py) records the tasks, method versions, prompts, policy and scoring plan before the first request. See a [real lock file](acceptance-v021/lock.json).
2. **Build the solver.** A method yields steps. The [engine](decomp_lab/engine.py) checks their order and visible history. The [modular executor](decomp_lab/modular.py) limits each helper to its own specification and permitted interfaces. The [protocol](decomp_lab/protocol.py) and [provider](decomp_lab/provider.py) render and send requests.
3. **Seal the batch.** Preserve the solver or failure for every attempt. The [evaluator](decomp_lab/evaluation.py) then introduces held-out inputs. Text solvers execute as a single prompt or a dependency graph. Python solvers run against isolated tests.
4. **Audit the evidence.** The [auditor](decomp_lab/audit.py) reconstructs the requests and decisions from recorded responses. The [viewer](decomp_lab/web/) displays method-specific instructions, shared prompts, dependencies, scores and failures.

## Experimental controls

The intervention is the method's **planning, delegation, information flow, stopping rule and composition**. A method supplies a workflow and its required instructions. The engine owns the following conditions for the entire comparison.

| Control | Default protocol |
| --- | --- |
| Task and visibility | Same public specification at the root. Helpers receive only their allowed projection. Test inputs, answers and scores are unavailable during construction. |
| Model and decoding | `qwen4`, reasoning effort `none`, temperature 0, top-p 1, one sample, one repetition. The lock captures service-reported metadata. Independent weight verification requires external provenance. |
| Prompting | Shared templates by role, a working area before delivery and zero added demonstrations. Examples already in the task remain available equally. Structured tools encode planning decisions only. |
| Budget | Up to 32 build calls, 15 delegations, depth 8 and 16 runtime calls per text input. Each output is capped at 4,096 tokens and reduced to fit the remaining 32,768-token window. History stays intact. |
| Optimization | No candidate search, test feedback, repair, voting, automatic retry or forced expansion. A valid single-node solver stays in its assigned group. |
| Evaluation | Same preselected scorer, cases and environment per task. Failed builds stay in the denominator. Format and dependency diagnostics do not change the primary score. |

**Interpretation.** Equal limits allow different actual costs. Report construction and runtime calls and tokens separately. Reusing one solver on ten inputs still represents one build. A chain of Python references from the entry point establishes static reachability. A text edge records declared data flow. Neither proves that the solver relied on a helper. To isolate the effect of one design choice, run a within-method ablation and examine cost as well as accuracy.

[Default policy](docs/policy.example.json) · [Shared prompt files](decomp_lab/prompts/) · [Protocol details](docs/protocol.md) · [Modular interfaces](docs/modular.md)

## Reproduce the audit

```sh
python3 -B -m decomp_lab verify acceptance-v021
python3 -B -m decomp_lab changes acceptance-composite acceptance-v021 --out scratch/compare
python3 -B -m unittest discover -s tests -v
```

Open `scratch/compare/index.html`, select **版本对照** (version comparison), then choose Parsel on `routes` and inspect the seventh build call. Compare the [old](review-v021/previous/prompts/parsel.md) and [new](review-v021/prompts/parsel.md) entry implementations. On `ledger`, inspect the [Code as Policies trace](review-v021/prompts/code_as_policies.md) to see how an inconsistent helper specification stopped construction.

Verification replays recorded decisions and Python grading receipts without executing the submissions again. It can succeed even when a recorded solver failed. The current batch has **12 successful builds out of 14**. These public integration cases include answers and should be excluded from future unseen test sets. The sample is too small to rank methods.

## Run a local model

The `accept` command makes live requests. It requires a loopback server with Chat Completions, tool calls, explicit reasoning control, model metadata and server-root `/apply-template` and `/tokenize` endpoints for the default token counter. The bundled Python tasks also require Docker and a local evaluation image. The runner records the image ID and never pulls it automatically.

```sh
docker pull python:3.11.9-slim-bookworm
python3 -B -m decomp_lab accept --composite \
  --base-url http://127.0.0.1:18082/v1 \
  --policy docs/policy.example.json --out runs/first
```

This builds all seven methods on `routes` and `ledger`. Use `--methods direct parsel` to select a subset. Use a fresh output directory for each batch. Exit code 2 can signal a build failure, timeout or evaluation error. Inspect the retained records before starting another batch. Treat generated code as untrusted and use a dedicated isolated host.

The [benchmark guide](docs/benchmarks.md) covers BBH, BBEH, BigCodeBench and Stable. Supply benchmark data and specialized images separately. The source distribution contains the runnable adapters, synthetic tasks, recorded integration checks and tests.

## Register a method

Start with the [one-question example](examples/one_question.py). It changes DecomP's stopping rule and reuses the shared answer and delivery stages. Run it without changing the registry.

```sh
python3 -B -m examples.one_question
# one_question  |  route -> answer -> deliver  | scripted, unscored
```

1. Create a module under [`decomp_lab/methods/`](decomp_lab/methods/) that exports a [`Method`](decomp_lab/core.py) named `METHOD`. Give it a unique ID, version, sources, adaptation notes, timing, assembly type and five mechanism descriptions.
2. Implement `flow()` as a generator of `Step` objects. Reuse standard stages whenever possible. Declare any required planner instructions or schema in `Stage`. Keep model access, decoding, scoring and file access outside the method.
3. Import the module and append it to `METHODS = registry(...)` in the [registry](decomp_lab/methods/__init__.py). The CLI, dispatcher and viewer use that registry.
4. Add scripted paths for success, early stopping, invalid outputs and budget exhaustion. Compare shared messages byte for byte. Inspect the rendered trace before collecting new data.

See the [contributor walkthrough](CONTRIBUTING.md) for a copyable registration, testing checklist and guidance on new modular schedules. A registry change alters the code lock. Keep the original release available to verify earlier runs.

## License

Original code and documentation are available under the [MIT License](LICENSE). Third-party evaluation materials and institutional marks retain their respective terms. See [Third-party notices and logo sources](THIRD_PARTY_NOTICES.md).

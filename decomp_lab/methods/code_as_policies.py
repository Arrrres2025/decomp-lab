"""Code as Policies' hierarchical code generation with no demonstrations."""

from ..core import Method, Stage, Step


SOLVE = Stage(
    label="实现当前节点并发现新调用",
    instruction="""[Method]
Write the current implementation first. For separable operations use
calls to descriptive, as-yet undefined helper functions. A separate
generator will implement those functions recursively from their call
interfaces. Complete an indivisible operation directly. Do not provide
helper bodies in this reply.""",
    detail={
        "python": """Use direct, named calls. Make the argument expressions and
assignment targets informative. A short comment immediately before
a helper call can describe its contract. Built-ins and imported functions
are already available. When given call sites instead of a def header,
define the named helper with parameters compatible with those calls.""",
        "text": """Express a helper call as a named dependency. Each helper will
receive the original text input. Your prompt will receive the helper's
result under its name. Specify the helper's behavior and output format.
Helpers listed together in calls do not automatically receive one
another's results. For sequential operations, the consuming helper
must declare its own upstream calls recursively, so describe the
required upstream behavior in its specification.
Choose the calls for this module only. A leaf has no calls.""",
    },
    output="End decomposition when the implementation needs no unresolved helper calls.",
)


TEXT_CALLS = """[Submission Encoding]
In the solution section return one JSON object with exactly two fields:
- prompt (string), the complete system prompt for this module.
- calls (object), mapping each directly called helper name to a string
describing its task, input and expected result. Use plain Python
identifiers as keys. For a leaf, calls is an empty object. The name
main is reserved for the entry. Do not include helper implementations.

The requirements below apply only inside the prompt field. The
submission itself must contain the JSON object with both fields."""


def flow():
    # None denotes the public entry. The executor discovers new requirements
    # from each implementation and never gives the flow the model client.
    pending = [None]
    while pending:
        children = yield Step("solve_module", question=pending.pop())
        pending.extend(reversed(children))
    yield Step("compose")


METHOD = Method(
    id="code_as_policies",
    name="Code as Policies · Hierarchical",
    version="0.2.1",
    family="动态拆解 × 局部组合",
    timing="dynamic",
    assembly="modular",
    visibility="入口见原任务，子节点按调用点或命名调用规格展开",
    summary="入口先实现，解析未定义调用后递归补齐函数，按名称绑定原始实现。",
    mechanism={
        "规划": "逐节点先写当前实现。根据该实现需要的未定义函数决定后续子任务，无预先固定的全图。",
        "委派": "按发现顺序深度优先展开新调用，已知名称复用现有节点。",
        "信息传递": "入口接收原始规格。Python 子节点接收名称、调用表达式及可选的相邻注释，文本节点接收命名调用规格。无完整父实现或跨分支历史。",
        "停止": "没有未解析调用即停止。允许直接完成当前任务，单节点轨迹单独标记。",
        "组合": "保留每个父节点和子节点的原始实现，按名称把子函数绑定到调用点，或绑定文本提示词与命名结果。",
    },
    graph=("任务", "先生成当前实现", "识别未定义调用并递归补全", "按名绑定并封存"),
    sources=(
        "https://arxiv.org/abs/2209.07753",
        "https://github.com/google-research/google-research/tree/"
        "8c116f61a61b4339cbbae92be89ff83d9897d4b5/code_as_policies",
    ),
    changes=(
        "保留分层代码生成的未定义调用发现、递归补齐与名称绑定。去掉示范、机器人环境、重试和修复。"
        "通过静态语法与作用域分析取代构建期运行。文本使用显式未绑定调用的声明式图，属于跨域变体。"
    ),
    flow=flow,
    stages={"solve_module": SOLVE},
    extras={"text_calls": TEXT_CALLS},
)

"""Parsel's fixed dependency graph, one implementation per vertex, no search."""

from ..core import Method, Stage, Step


PLAN = Stage(
    label="固定接口与依赖图",
    instruction="""[Role]
Design the fixed graph of named functions for the public task.
Decompose the entry function into reusable helper functions. Specify
each helper's input, result, and behavior so it can be implemented from
its description and its direct dependencies' interfaces alone.

Complete all declarations now. Reuse an existing function by name when
needed in several places. The graph must be acyclic and every helper
must be reachable from the entry. Do not write any implementations.""",
    detail={
        "python": """The entry is the supplied Python function. Each helper declaration
also has a header field containing a complete Python def header ending
in a colon. Its function name must agree with the declaration key.""",
        "text": """The entry is named main. Each function is a prompt producing a
text result from the original input and the named results of its direct
dependencies. Each helper description must specify its own return format.
Use only description and requires in each declaration.""",
    },
    output="""[Output Requirements]
In the submission section write one JSON object with exactly two fields:
- requires is the array of names the entry directly calls.
- modules is an object keyed by unique helper names (plain Python
identifiers that do not shadow built-ins). Each value is a declaration with description (string)
and requires (array of direct dependency names, empty for a leaf),
plus header for Python tasks.
Do not declare the entry itself. Use an empty modules object and an
empty requires array only when the problem is indivisible.""",
)

SOLVE = Stage(
    label="按固定接口实现",
    instruction="""[Method]
Implement only this module. The supplied interfaces describe the functions
available to this module. Use them for their declared behavior.
Do not define those functions again or introduce new external calls.""",
    output="Keep the interfaces and dependencies fixed.",
    detail={
        "text": "Refer to dependency results by the input names given in interfaces.",
        "python": "Call dependencies directly by their declared names.",
    },
)


def flow():
    order = yield Step("plan_modules")
    for name in order:
        yield Step("solve_module", question=name)
    yield Step("compose")


METHOD = Method(
    id="parsel",
    name="Parsel · Fixed DAG",
    version="0.2.1",
    family="静态拆解 × 局部组合",
    timing="static",
    assembly="modular",
    visibility="自身规格与直接依赖接口，入口另见原任务",
    summary="先固定所有函数的描述、签名和依赖，按依赖顺序各实现一次，按名称绑定。",
    mechanism={
        "规划": "模型从公开任务一次生成有向无环依赖图。计划冻结后不修改节点集合。",
        "委派": "每个函数单独生成一次，依赖先于调用者。共享节点只实现一次。",
        "信息传递": "局部生成者看到子规格、直接依赖的描述与接口及公共类型信息。入口看到原任务。均不提供其他实现或问答历史。",
        "停止": "所有已声明节点各实现一次即结束。禁用自动补全、重新拆解、候选搜索和测试反馈。",
        "组合": "按接口将来源可追溯的实现绑定为程序或文本调用图。入口保留自己的实现，不再整体改写。",
    },
    graph=("任务", "固定全部接口与依赖", "按依赖序实现各节点", "按名绑定并封存"),
    sources=(
        "https://arxiv.org/abs/2212.10561",
        "https://github.com/ezelikman/parsel/tree/bc1687cab9e8a79249f0d3e3cb4f5826dba39a95",
    ),
    changes=(
        "固定 DAG 单候选变体。以模型生成的 JSON 接口图代替外给 Parsel 文件，不支持互递归图。"
        "保留按声明分工与依赖绑定，移除断言搜索、自测、自动扩展和失败回退。文本调用图是跨域扩展。"
    ),
    flow=flow,
    stages={"plan_modules": PLAN, "solve_module": SOLVE},
)

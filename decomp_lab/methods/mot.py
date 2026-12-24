"""Modularization-of-Thought 的两阶段构建流程。"""

from ..core import Method, Stage, Step


DESIGN = Stage(
    label="分层设计",
    instruction="""[Role]
You design modular solutions to a given task.

[Objective]
Following the task-specific requirements below, produce a Multi-Level
Reasoning (MLR) graph to guide the design of the complete solution.""",
    detail={
        "text": """Describe detailed operations as instructions a language model can
follow when it receives a new input.""",
        "python": "Detailed operations may be expressed in pseudocode.",
    },
    output="""[Method]
Organize the design as a hierarchy. High-level nodes describe the main
tasks. Intermediate-level nodes refine them into substeps. Detailed-level
nodes describe individual operations.

For each node, describe its purpose, the design choice and how to carry
it out. A simple node can have a brief description and no children if it
can be handled directly without complex control flow or boundary handling.

[Output Requirements]
Return the design as an indented text tree. Use the following node labels
and expand the branches as needed.

H1 [High-Level]: {overall task}
  H1.1 [High-Level]: {main task}
    I1.1 [Intermediate-Level]: {substep}
      D1.1 [Detailed-Level]: {individual operation}""",
)

MLR_INSTRUCTION = {
    "text": """Use the supplied Multi-Level Reasoning (MLR) graph to write a single
reusable system prompt. Group related instructions into sections where
appropriate. Simple operations may be described inline. The model using
the prompt will receive a new input without the graph.""",
    "python": """Use the supplied Multi-Level Reasoning (MLR) graph to guide the complete
implementation. Organize reusable or non-trivial parts into modular
functions where appropriate. Simple operations may be implemented inline.""",
}


def flow():
    design = yield Step("design")
    yield Step("deliver", design=design)


METHOD = Method(
    id="mot",
    name="MoT",
    timing="static", visibility="原始规格，交付时读取完整设计树",
    version="1.0.0",
    family="静态拆解 × 整体生成",
    summary="先生成多层推理图，再按整张图一次生成完整解。",
    mechanism={
        "规划": "用树形文本描述高层任务、中层步骤和细节操作，并解释各节点的用途、选择和实现方式。",
        "委派": "一次完成整张图的设计，图中节点不产生独立求解调用。",
        "信息传递": "交付者获得同一公开任务规格、完整设计图和对应任务的用图说明。",
        "停止": "简单节点可停止展开。整个构建流程在第二次调用后结束。",
        "组合": "文本按相关指令分组，代码按需组织模块化函数。简单操作可内联。",
    },
    graph=("任务", "构建分层设计树", "依据设计整体交付"),
    sources=(
        "https://arxiv.org/abs/2503.12483",
        "https://github.com/Wwstarry/Modularization_of_Thought/tree/"
        "49cff1ae2faf740215026deb9a0da9e0bacaf96e",
    ),
    changes=(
        "保留基础版两阶段流程。代码沿用公共库权限和提取规则，省去额外示例追踪、专用清洗和候选筛选。"
        "文本任务是本研究的扩展，交付可复用的系统提示词，后续答题时不再提供设计图。"
    ),
    flow=flow,
    stages={"design": DESIGN},
    extras=MLR_INSTRUCTION,
)

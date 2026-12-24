"""在一次交付调用中先规划再执行。"""

from ..core import Method, Step


PLAN = """[Method]
First understand the task and devise a plan for developing the requested solution.
Then carry out that plan step by step to produce the complete solution.

Write the plan in your working notes before the submission."""


def flow():
    yield Step("deliver", plan_first=True)


METHOD = Method(
    id="plan_and_solve",
    name="Plan-and-Solve",
    timing="static", visibility="原始规格，同次回复中先规划再执行",
    version="1.0.0",
    family="静态拆解 × 整体生成",
    summary="在同一回复中先写计划，再按计划逐步求解。",
    mechanism={
        "规划": "理解任务后先在草稿区写出求解计划。",
        "委派": "同一次调用执行计划，不单独委派。",
        "信息传递": "模型生成交付内容时能看到同一回复前文中的计划。",
        "停止": "计划与执行在一次调用内完成。",
        "组合": "按计划整体生成，只提交公共分隔标记后的内容。",
    },
    graph=("任务", "制定计划", "同次调用执行并交付"),
    sources=(
        "https://arxiv.org/abs/2305.04091",
        "https://github.com/AGI-Edgerunners/Plan-and-Solve-Prompting/blob/"
        "9d5a176f5b4de1011d426009ab6398dc76046e88/prompt.py#L101-L102",
    ),
    changes=(
        "将基础版 prompt_201 的规划和执行指令适配到构建任务。"
        "省去 PS+ 的专用计算提醒。明确要求写计划，使用公共交付格式，不单独校验计划标题。"
    ),
    flow=flow,
    stages={},
    extras={"plan": PLAN},
)

"""不指定拆解策略的单次调用基线。"""

from ..core import Method, Step


def flow():
    yield Step("deliver")


METHOD = Method(
    id="direct",
    name="Direct",
    timing="baseline", visibility="仅原始任务规格",
    version="1.0.0",
    family="直接求解基线",
    summary="用一次调用从公开任务规格生成完整交付物。",
    mechanism={
        "规划": "允许使用公共草稿区，不指定规划步骤。",
        "委派": "没有单独的子问题调用。",
        "信息传递": "求解者只接收公开任务规格。",
        "停止": "一次求解后结束。",
        "组合": "直接提交本次生成的完整解。",
    },
    graph=("任务", "整体求解并交付"),
    sources=(),
    changes="本实验的公共对照组。与其余方法共享草稿区和交付格式，模型可自行选择是否拆解。",
    flow=flow,
    stages={},
    extras={},
)

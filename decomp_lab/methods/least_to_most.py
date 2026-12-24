"""先固定全部子问题，再按顺序累积问答。"""

from ..core import Method, Stage, Step


LIST_QUESTIONS = Stage(
    label="列出有序子问题",
    instruction="""[Role]
You plan how to develop a reusable solution to a task.

[Input]
You will receive a task description, a description of its inputs,
and the expected outputs.

[Objective]
Following the task-specific requirements below, start from the
original goal and consider:

What do we need to know or determine first in order to develop
a solution to this task?

For each intermediate question, consider whether answering it
requires solving a simpler question first.

Arrange the resulting questions in an order that allows the
answers to simpler questions to be used when solving more
complex ones.

The answers to these questions should collectively help solve
the original task.""",
    output="""[Output Requirements]
Return only the ordered intermediate questions using the provided
structured output format. Leave the complete solution for the final step.""",
    tool={
        "type": "function",
        "function": {
            "name": "Subquestions",
            "description": "",
            "parameters": {
                "additionalProperties": False,
                "properties": {
                    "questions": {
                        "description": "Intermediate questions in solving order.",
                        "items": {"minLength": 1, "pattern": r"\S", "type": "string"},
                        "minItems": 1,
                        "type": "array",
                    },
                },
                "required": ["questions"],
                "type": "object",
            },
        },
    },
)


def flow():
    plan = yield Step("list_questions")
    history = ()
    for question in plan["questions"]:
        answer = yield Step("answer", history=history, question=question)
        history += ((question, answer),)
    yield Step("deliver", history=history)


METHOD = Method(
    id="least_to_most",
    name="Least-to-Most",
    timing="static", visibility="原始规格、当前问题与全部已答前缀，不提供未来问题",
    version="1.0.0",
    family="静态拆解 × 整体生成",
    summary="先按依赖关系列出所有问题，再从简单到复杂逐个求解。",
    mechanism={
        "规划": "从原始目标回推所需的前置问题，一次确定完整清单和顺序。",
        "委派": "按清单每次求解一个问题，保留原顺序和重复项。",
        "信息传递": "每步接收公开任务规格、当前问题和此前全部问答。后续问题暂不提供。",
        "停止": "清单耗尽后进入交付，不依据中间答案改写清单。",
        "组合": "交付者依据原任务和完整有序问答整体生成最终解。",
    },
    graph=("任务", "列出有序子问题", "依次求解并追加问答", "整合全部问答交付"),
    sources=(
        "https://arxiv.org/abs/2205.10625",
        "https://github.com/maitrix-org/llm-reasoners/tree/"
        "f94e5ac2cb9788c3d7d7dbf2173884ed4088e4b2/examples/Least-to-most/strategyQA",
    ),
    changes=(
        "将逐题拆解移到求解器构建阶段，采用零示范和结构化问题清单，最后单独调用公共求解者整合。"
        "代码链接为第三方参考，未引入额外采样、搜索或投票。"
    ),
    flow=flow,
    stages={"list_questions": LIST_QUESTIONS},
    extras={},
)

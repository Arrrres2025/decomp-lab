"""Decomposed Prompting 的单层委派与自主停止版本。"""

from ..core import Method, Stage, Step


ROUTE = Stage(
    label="选择委派或整合",
    instruction="""[Role]
You coordinate the development of a solution to the given task.

[Input]
You receive the original task and an ordered history of completed
questions and answers.

[Objective]
Following the task-specific requirements below, select the next action
based on the task and the answers received so far.

- solve delegates one intermediate question about developing the solution.
- integrate produces the complete deliverable using the original task and history.

Start by delegating a question. Once the history is sufficient, choose
integrate.""",
    output="""[Output Requirements]
Use the provided routing tool once. For each delegation, give one
question in the question field. For integrate, leave that field empty.
Do not answer the question yourself.""",
    tool={
        "type": "function",
        "function": {
            "name": "Route",
            "description": "",
            "parameters": {
                "additionalProperties": False,
                "properties": {
                    "handler": {
                        "description": "Choose one action.",
                        "enum": ["solve", "integrate"],
                        "type": "string",
                    },
                    "question": {
                        "description": "One assignment, or an empty string for integrate.",
                        "type": "string",
                    },
                },
                "required": ["handler", "question"],
                "type": "object",
            },
        },
    },
)


def flow():
    history = ()
    while True:
        decision = yield Step("route", history=history)
        handler, question = decision["handler"], decision["question"]
        if handler == "integrate":
            if question.strip():
                raise ValueError("integrate requires an empty question")
            if not history:
                raise ValueError("DecomP requires an initial delegation")
            break
        if handler != "solve" or not question.strip():
            raise ValueError("Expected solve with a nonempty question")
        answer = yield Step("answer", history=history, question=question)
        history += ((question, answer),)
    yield Step("deliver", history=history)


METHOD = Method(
    id="decomp",
    name="DecomP",
    timing="dynamic", visibility="原始规格和已完成的全部问答，求解时另见当前问题",
    version="1.0.0",
    family="动态拆解 × 整体生成",
    summary="根据已有回答逐次委派，由规划者判断何时结束并整合。",
    mechanism={
        "规划": "每轮读取原任务和已完成问答，决定下一步动作。",
        "委派": "一次 solve 只委派一个问题。回答后回到规划者，允许再次提出同一问题。",
        "信息传递": "规划者和求解者均可见完整有序问答。求解者另获得当前问题。",
        "停止": "至少完成一次委派。规划者认为信息充分时选择 integrate，停止提出新问题。",
        "组合": "交付者依据原任务和完整有序问答整体生成最终解。",
    },
    graph=("任务", "选择委派或整合", "求解并追加问答", "整合全部问答交付"),
    sources=(
        "https://arxiv.org/abs/2210.02406",
        "https://github.com/allenai/DecomP/tree/8b157f6fe9ff5676ae51bd054f1df7b015adf278",
    ),
    changes=(
        "单层整合版保留依回答决策和自主停止。将原法的多种命名处理器收敛为公共子问题求解和最终整合，"
        "用完整问答传递信息。结束后单独生成交付物，未启用递归委派或专用工具。"
    ),
    flow=flow,
    stages={"route": ROUTE},
    extras={},
)

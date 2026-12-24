# 新增方法与任务

## 一个可运行的无模型示例

以下例子检查接口能否容纳“规划器只委派一次，然后直接交付”的受控消融。它没有注册到七种受控方法中。示例保留原路由器首问和公共求解者，去掉后续模型停止决策。适用性要结合原方法及任务单独判断。

```python
from dataclasses import replace
from decomp_lab.core import Step
from decomp_lab.demo import example
from decomp_lab.engine import build
from decomp_lab.examples import examples
from decomp_lab.methods import METHODS


def flow():
    decision = yield Step("route")
    question = decision["question"]
    if decision["handler"] != "solve" or not question.strip():
        raise ValueError("Expected an initial assignment")
    answer = yield Step("answer", question=question)
    yield Step("deliver", history=((question, answer),))


parent = METHODS["decomp"]
variant = replace(
    parent, id="one_question", version="0.1.0", name="One question",
    family="单次委派消融", timing="static", summary="只生成一个子问题。",
    graph=("任务", "委派一次", "回答", "交付"),
    mechanism={**parent.mechanism, "规划": "只调用一次路由器。",
               "委派": "提出一个问题。", "停止": "获得第一个回答后直接整合。"},
    changes="仅用于检查固定一次委派。", flow=flow,
)
task = examples()[0]
record = build(task, variant, example(variant, task))
assert record["status"] == "built"
assert [s["role"] for s in record["calls"]] == ["route", "answer", "deliver"]
```

### 接入常规流程

1. 在 [methods](../decomp_lab/methods/) 下增加一个模块，导出 METHOD。声明论文及上游版本链接、保留与删改的机制、五项机制说明、图示标签和无参数 flow。将它加入 [METHODS](../decomp_lab/methods/__init__.py)，保证 ID 唯一。使用同一套阶段的流程可直接进入公共解释器和预览页。
2. flow 只产生 Step。执行器把解析后的模型返回交还给生成器。调用时只传所需历史、当前问题或设计树，模型参数由公共层生成。禁止从方法中访问模型客户端、测例、评分器或文件系统。此限制依靠接口与代码审查，项目不在本机隔离执行第三方插件。
3. 有方法专用规划器时，用 Stage 声明标签、目标、输出协议、可选结构化工具和必要的任务细节。中间阶段公用任务适配器。不能覆盖 answer、deliver 或 run。公共求解阶段使用同一系统消息和输入字段。额外发起的模型调用必须经执行器计入成本。
4. 用 [测试模板](../tests/test_flows.py) 加入固定回复、非法返回、最短与最长路径、超限和回放测试。模拟相同历史，逐字比较共享职责的请求。运行 `demo` 后人工核对真实渲染的系统与用户消息。登记新方法或更改提示词会改变实现锁，验收须使用独立目录。旧回执用其对应版本复核。

| 操作 | 返回给方法的对象 | 重要检查 |
|---|---|---|
| design | 原始设计文本 | 交付阶段须传入完整设计 |
| list_questions | questions 列表所在的字典 | 列表非空，顺序与重复项保留 |
| route | handler、question 字典 | 每个决策单独记账，DecomP 首步不能整合 |
| answer | 非空原始文本 | 问题只能来自已返回的清单或路由，历史必须等于已完成前缀 |
| deliver | 终止，交付物由公共解析器处理 | 整个流程只能提交一次，不能选择第二份候选 |
| plan_modules | 固定的依赖先行顺序 | 静态局部组合先校验完整声明和入口可达性 |
| solve_module | 静态完成当前节点，动态返回新发现的名称 | 执行器独立核对节点、可见范围、签名和预算 |
| compose | 停止并绑定 | 保留独立生成的实现，不再请求模型 |

### 新的局部组合方法

先判断是否能精确复用[静态](../decomp_lab/methods/parsel.py)或[动态](../decomp_lab/methods/code_as_policies.py)调度。若能，复用已有 flow 和节点接口，声明新版本、来源、机制差异及专属块。补充固定回复，检查局部视图、组合步骤、单节点路径及非法依赖。界面从注册清单生成分类，从实际调用产生绑定关系。核对图示与上游停止条件。

若方法需要兄弟实现可见、重访既有节点、有环依赖、状态写入或运行时再规划，应独立扩展[执行器](../decomp_lab/modular.py)、回放与预算测试。当前两种调度明确校验所需的下一步，无法通过给 flow 改个名字绕开范围检查。新增第三方方法属于受信任代码变更。实现文件和注册表计入批次锁，旧批次需用相应版本回放。

### 可选的局部验证

[diagnostics.py](../decomp_lab/diagnostics.py) 先回放已关闭的原始批次，再检查指定节点。验证结果单独返回，不写入主成绩，也不传给方法。以下 Python 示例只在本地有原评分镜像时可运行。文本示例使用已有回执。

```python
from decomp_lab.diagnostics import probe_python, probe_text

result = probe_python("acceptance", "streak", "parsel", "qualifies", [
    dict(args=[None, 3], expected=False),
    dict(args=[-2, 0], expected=False),
    dict(args=[3, 3], expected=True),
])
print(result["score"])
result = probe_text("acceptance-composite", "ledger", "code_as_policies",
                    "main", ["leo=8;maya=-8|0", "|0"])
print(result["passed"], result["total"])
```

Python 验证在原封存程序中直接调用指定函数，保留正常的依赖绑定。文本验证按输入顺序检查已有节点回复，缺失时计为未通过。功能共识选优、测试驱动修复和候选搜索会增加信息或算力，在当前主条件中不启用。

### 增加任务

文本输入契约为一个命名文本字段和最终输出约定。Python 契约为任务说明、函数头、预期行为和公共前置内容。参照 [examples.py](../decomp_lab/examples.py) 构造 Task，另存验收输入和预期输出。统一通过 [run](../decomp_lab/__main__.py) 预登记评分、执行配对构建并封存，然后评分。可在[评测说明](benchmarks.md)查看新评分器的接入步骤。增加新的交付类型还需要公共任务适配器、交付解析和隔离评分。

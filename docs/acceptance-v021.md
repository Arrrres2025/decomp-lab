# v0.2.1 配对验收与提示词差异

[版本对照页](../review-v021/index.html) · [v0.2.0 完整请求](../review-v021/previous/prompts/README.md) · [v0.2.1 完整请求](../review-v021/prompts/README.md) · [控制变量](protocol.md) · [诊断定义](modular.md)

**结论**　两处提示词边界已修订。运输题中 Parsel 的五个助手都进入了入口的静态引用路径，通过用例减少一条。Code as Policies 在运输题仍交付了单节点程序，在账本题尝试递归时出现同名异规格。没有证据说明本次改动普遍改善了组合效果。

## 验收设计

先在原回执的固定历史和输出预算下离线检查，再分别为七个方法重新构建两份自拟规格。每组保留唯一一次构建。两版均为本地 Qwen4、Thinking 关闭、temperature 0、top_p 1、n 1，单次输出上限 4096，窗口 32768，并发 2。没有增加示范、测试反馈、裁判、修复或重采样。不对未展开和失败样本补跑。只比较两个独立批次。未开展正式实验。

[旧锁](../acceptance-composite/lock.json)和[新锁](../acceptance-v021/lock.json)记录各自代码与模板。两份预登记评分计划、实际评测镜像、验收样本、公开规格和服务报告的元数据相同。服务未提供独立权重认证。新批有两份构建失败，命令按约定返回 2，构建与评测批次正常封存。两个失败各自的两条输入保留在分母，未运行答题模型。

| 版本 | 构建成功 | 构建调用 | 文本运行调用 | 总 token | routes 用例 | ledger 输入 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| v0.2.0 | 13/14 | 56 | 18 | 170,357 | 14/21 | 2/14 |
| v0.2.1 | 12/14 | 55 | 10 | 162,881 | 12/21 | 0/14 |

本次调用减少包含账本求解器未生成导致的运行缺失，不能解释为空间或时间效率改善。每题只做一次配对，不据此排名或归因。

| 方法 | routes 构建次数（旧 → 新） | routes 通过数（共 3 条） | ledger 构建次数（旧 → 新） | ledger 通过数（共 2 条） |
| --- | --- | --- | --- | --- |
| Direct | 1 → 1 | 2 → 2 | 1 → 1 | 0 → 0 |
| Plan-and-Solve | 1 → 1 | 2 → 2 | 1 → 1 | 0 → 0 |
| MoT | 2 → 2 | 1 → 1 | 2 → 2 | 0 → 0 |
| Least-to-Most | 10 → 10 | 2 → 2 | 11 → 11 | 0 → 0 |
| DecomP | 8 → 8 | 2 → 2 | 6 → 6 | 0 → 0 |
| Parsel | 7 → 7 | 2 → 1 | 1 → 1 | 均未构建 |
| Code as Policies | 1 → 1 | 3 → 2 | 4 → 3 | 2 → 未构建 |

## 运输题中的 Python 请求

[对齐 Parsel 入口](../review-v021/index.html#view=changes&task=routes&method=parsel&diff=1) · [新版第七步](../review-v021/prompts/parsel.md#L1223) · [对齐动态入口](../review-v021/index.html#view=changes&task=routes&method=code_as_policies&diff=1)

两种方法的实际入口系统消息均出现以下差异。函数头、前置代码、交付格式、方法说明和原始任务没有改变。整体生成保留原句，组合后的系统消息逐字不变。

```diff
-Place any additional imports and private helper
-functions inside the function body.
-
 [Module Interface]
-A dependency is an external function. Call it by name and leave its
-implementation to the separate generator. Only utilities private to
-this module belong inside its body. A leaf can be implemented directly.
+Place any additional imports inside the function body.
+Call external dependencies by name. Leave their implementations
+to the separate generator. Do not reimplement a declared or
+delegated operation inline or as a nested function.
+A leaf can be implemented directly.
```

![两版入口逐行对照](preview-021.png)

**Parsel** 的两个版本都先规划同一张有向无环图，继而生成五个助手和一个入口。七次用户消息完全一致。旧入口又写了三个嵌套函数，绕过 `compute_invoices`。新版[入口实现](../acceptance-v021/build/routes/parsel/seal.json#L84)直接调用该依赖。

```python
def invoices(roads, shipments):
    return compute_invoices(roads, shipments)
```

声明边静态引用从 4/5 变为 5/5，入口可达助手从 0/5 变为 5/5。逐例隔离复核发现，新版额外未通过第 2 条。阅读实现可见，空道路图下 `dijkstra` 直接读取 `adj[u]`，无法处理不在图中的起点，`parse_weight` 也没有剔除零重量。这里说明静态组合完整与求解正确是两件事。

**Code as Policies** 的两次输出均把 `dijkstra` 写为局部函数。没有未绑定调用，构建按原机制一次结束。新版的单围栏由公共解析器兼容记录，未获得额外生成。逐例复核显示第 1 条由通过转为未通过。新版用默认值为零的映射来比较最小正边权，使首次正权赋值条件不成立。详见[封存程序](../review-v021/prompts/code_as_policies.md#L896)。

## 账本题中的文本请求

[对齐两个 main](../review-v021/index.html#view=changes&task=ledger&method=code_as_policies&diff=1) · [新版第 3 次请求与响应](../review-v021/prompts/code_as_policies.md#L454)

Code as Policies 入口及子节点的接口说明新增了两句话，未加入具体示范。

```diff
+Helpers listed together in calls do not automatically receive one
+another's results. For sequential operations, the consuming helper
+must declare its own upstream calls recursively, so describe the
+required upstream behavior in its specification.
```

![账本任务的悬空引用和冲突原文入口](ledger-021.png)

- **v0.2.0** 交付三叶一入口的图。两条输入中，入口的三个直接依赖均按图传递，共 6/6。另有两处子规格要求读取未声明的兄弟输出。入口两次都没有原样转发 `format_output`，主分仍为 2/2。记录无法证明入口究竟采用了哪些信息。
- **v0.2.1** 入口仍列出三个助手。`parse_ledger` 实现后，`compute_account_nets` 又声明了三个调用。其 `parse_ledger` 描述与入口所定的汇率和交易行格式不一致，触发[已有的冲突检查](../decomp_lab/modular.py#L284)。同一回复中的 `format_output` 也与原声明不同。解释器遇到第一处即停止，第二处来自离线核对。没有自动合并，没有封存图，没有执行输入。因此不能把未运行记为悬空引用已消失。
- **Parsel** 的文本规划请求没有变化。两次计划都含入口不可达的节点，均在规划后停止。
- **五个整体生成方法** 每版都有 9/10 条回答属于多行且整串错配。另一次 Plan-and-Solve 对首条只输出了 `|0`。多行错配只标记需要检查的格式现象，没有做答案提取或改分。

## 固定历史回归与真实调用

[固定回执测试](../tests/test_v021.py)使用 v0.2.0 五份自拟规格的 155 次历史响应逐步重建。原五法的 114 次请求逐字一致。其余 41 次中，12 次 Python 模块实现只更换接口文字，5 次动态文本实现只增加依赖规则，另 24 次不变。固定响应下所有产物和绑定关系保持原样。另用脚本化四级文本链验证按直接依赖传值。

真实验收中，原五法两题的 **43 次构建调用**均保持相同阶段、系统提示词、工具和生成参数，其中 33 份完整请求相同。Least-to-Most 在账本题第 6 次和运输题第 5 次构建时，对相同请求给出了不同回答，各有 5 次后续请求的历史随之改变。DecomP 在账本题的交付文本也有变化。冻结后 10 次运行请求中 6 次相同。温度为零仍可能有输出差异，不应将所有下游变化归于提示词修订。

## 复核

```sh
python3 -B -m unittest discover -s tests -v
python3 -B -m decomp_lab verify acceptance-composite
python3 -B -m decomp_lab verify acceptance-v021
python3 -B -m decomp_lab changes acceptance-composite acceptance-v021 --out review-v021
python3 -B tests/ui/check_review.py review-v021
```

最后一条需要 Playwright 和 Chromium 或 Chrome。在 1440、390、320 像素宽度对齐核对了 139 份真实请求与响应、封存产物、异常名称和两次冲突声明。上述操作不调用模型。测试中的 Docker 测试只使用本地已有镜像。

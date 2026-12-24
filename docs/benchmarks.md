# 评测协议与数据集接入

v0.2 将公开任务规格、构建过程和验收输入分开。所有方法针对同一个 `Task` 接受同一评分器。评分器名称经 `Task.evaluator` 固定，规则版本和实现摘要由 [scorers.manifest](../decomp_lab/scorers.py) 生成。模型请求中只传公开规格和该阶段允许的信息。最终对封存的求解器评分，判分器不会调用构建方法，格式兼容不会触发再生成或选版。

## 加载小样本

在项目根目录运行以下代码只会读取本地文件。数据根目录可换成有同样结构的目录。Python 环境仅在读取 BigCodeBench 的 Parquet 时需要另装 `pyarrow`。

```python
from pathlib import Path
from decomp_lab.benchmarks import load_bbh, load_bbeh, load_bigcodebench, load_stable

root = Path("../references/benchmarks")
task, inputs = load_bbh(root, "logical_deduction_three_objects", [1, 2])
hard, hard_inputs = load_bbeh(root, "boolean_expressions", [1])
code, suite = load_bigcodebench(root, 905)
stable, smoke = load_stable(
    "../runs/stable-states-formal-20261223", 1, split="check", indices=[1, 2]
)
tasks = [task, hard, code, stable]
cases = {task.id: inputs, hard.id: hard_inputs, code.id: suite, stable.id: smoke}
```

文本任务与 Stable 使用从 1 开始的文件内位置，保留传入顺序。列表必须非空、无重复且不越界。BigCodeBench 用官方任务编号，905 指 `BigCodeBench/905`。同一任务族的多个文本输入共用一个冻结求解器。对构建阶段做统计推断时，应按共享求解器处理相关性。

| 规则 | 主指标 | 附加核查 |
| --- | --- | --- |
| `auto` 文本 · `trimmed_exact_v1` | 去掉回复两端空白后整串精确匹配 | 适合要求只返回结果的自拟题 |
| `bbh:<family>` | 项目既有 BBH 末行判分，涵盖 27 个任务族 | 整串匹配、原末行匹配、解析失败、规范化类型 |
| `bbeh` | 官方 BBEH 判分，涵盖完整版 23 个任务族 | 原始官方判定、整串匹配、解析失败 |
| `auto` 编程 · `typed_v2` | 严格区分值、类型及序列顺序，可按用例核对入参是否改变 | 逐例计数与整份程序是否全通过 |
| `stable` | 16 个任务的整题输出与入参保护，Python 3.12 | 分开加载每题 128 例 check 或 640 例 test |
| `bigcodebench:<id>` | 提交一次，整套原生测试全部通过计 1 | 镜像 ID、任务编号、题干和程序摘要 |

### 两种文本判分

[BBH](https://github.com/suzgunmirac/BIG-Bench-Hard) 的任务描述取自本项目原有的 `study/prompts/bbh.json`。沿用 `study/fp/scoring.py` 的 [末行判分](../decomp_lab/benchmarks/bbh_scoring.py) 及历史实验中 `compat.prepare` 的显式终答检查，并允许带数字编号的终答标签。选择题支持字母、带括号的字母及字母后与题干完全相符的选项正文。提取时不查看正确答案，不从推理段扫描候选。此规则是项目评分口径。[数据来源许可](../decomp_lab/benchmarks/BBH-LICENSE.txt)

[BBEH](https://github.com/google-deepmind/bbeh/tree/80d12ca916b7158f22293fcf3144f4d3d854d4be) 的 [官方脚本](../decomp_lab/benchmarks/bbeh_official.py) 保留原处理函数，移除了导入时打印的样例。原始文件 SHA-256 为 `4b4f06e5babb015de2ba639bae995a5526182ffb5b5890af54dfcf038580eb34`。原回复直接传入 `evaluate_correctness`，空答及执行失败按错误处理。任务描述沿用旧实验中冻结的家族描述，公共输出要求改为不举例的前缀约定。没有引入额外的示范或自测。[原始许可与数据子集说明](../decomp_lab/benchmarks/BBEH-LICENSE.txt)

两种判分均额外给出 `strict_correct`，表示去掉首尾空白后整串是否正确。将其作为诊断并保留主分，避免事后取高分。

### 编程题

[Python 批量评分](../decomp_lab/sandbox.py) 每份程序只启动一个本机已有的 Docker 镜像。仅使用不可变镜像 ID，禁网、只读根、非 root、禁挂载，限制 1 CPU、128 MiB、16 个进程。每个输入在新的子进程中执行。宿主逐个发送位置参数，收到当前结果后才发送下一条，不传标准答案。每个输入最多 5 秒，包含通讯时间，第一条还包含启动容器的时间。返回值编码上限 64 KiB。超时或底层故障可能中断后续用例，分母仍为整个用例集。

[类型编码](../decomp_lab/benchmarks/typed.py) 支持有限数值、字符串、空值、布尔值、列表、元组、集合、冻结集合以及可用这些可哈希对象作键的字典。保留入参字典的插入顺序。对输出按键值比较，避免把 `(1, 2)` 和 `[1, 2]`、`1` 和 `True`、整数键和字符串键混为一谈。入参保护核对调用前后的内容及顺序，无法识别调用中修改后又完整恢复的行为。Pandas、图形对象和外部文件行为由相应原生评分器处理。

Stable 复用已核验的 16 份公开整题规格和固定用例库。加载器校验分发清单中的协议、索引、压缩包与解压后内容摘要，再使用拒绝导入全局对象的读取器解码旧数据格式。只取整题输入和终答，不将中间状态发进构建。沿用旧项目的类型、顺序及入参保护约定，执行隔离方式已升级。这里没有启用基于局部测试的候选筛选，也未接入有限域穷举诊断。正式整题评分时按单个任务传入 `split="test", indices=range(1, 641)`，检查 640 例是否全部满足约定。check 与 test 请分别封存。

[BigCodeBench Complete v0.1.4](https://huggingface.co/datasets/bigcode/bigcodebench/tree/b74c0d0bf70d2c0bc459be537895cca163007f1a/data) 按 Apache 2.0 发布。公开规格沿用 `study/fp/specs.py`，Parquet 仅读任务编号和 Complete 题面，保留题面本来就有的文档示例。参考实现与测试不会发送给模型。复用旧 `bcb-distributed-20261223/node/score` 对应的镜像路由、固定随机种子 0 与原生 `check_correctness` 调用。整题结果在[隔离镜像](../decomp_lab/benchmarks/bigcodebench.py)中计算，评分环境内有本地的完整测试库，宿主接收状态和摘要，不导入生成的程序。镜像需预先在本地具备原生评测库和 `/opt/bcb/full-v0.1.4.jsonl`，不随代码分发。

| 原本机镜像名称 | 不可变镜像 ID | 路由 |
| --- | --- | --- |
| `resolve-bcb-ready:20261216` | `sha256:be12f1d6a321dbe176288105091865d2fd827b9fef44d9a81205404a7752b09c` | 1,128 个任务 |
| `resolve-bcb-official:compat111` | `sha256:d81615bfce65fc60ce1f5508634e3f2daf49f8291d44bc713396589781b63619` | 111 与 276 |

其余 10 个编号 101、176、205、272、314、363、590、774、1005、1012 缺少已验证路由，加载器明确拒绝。路由覆盖和历史 972 道冻结题单是不同口径。镜像和评测器发生变化时，先做对照测试并单独冻结版本。这里的 Python 隔离设计用于受控研究环境，不能保证抵御恶意提交。原生评测器的进程也会访问其测试数据。

## 注册自己的评分器

在受信任的 Python 模块中显式声明函数。下面的示例需要保存在可读的 Python 源文件中，注册时会计算该文件的摘要。

```python
from decomp_lab.scorers import Scorer, register

def same_casefold(raw, expected, *, question):
    answer = raw.strip().casefold()
    return {"answer": answer, "correct": answer == expected.casefold()}

register("custom:casefold", Scorer("1.0.0", same_casefold))
```

创建任务时传入 `evaluator="custom:casefold"`。评分和回放进程都应显式导入上述受信任模块，核心不会依据外部回执自动导入 Python。编程评分器额外声明一个无参镜像解析函数，使用 `Scorer(version, score_function, image_function)`。其评分回调接收 `source, entry, inputs, image`，只在隔离环境执行提交，返回与 [grade_python](../decomp_lab/sandbox.py) 同结构的结果。版本、回调符号与所在模块摘要一并进入清单。外部依赖、运行时状态和镜像构建来源需要另行固定。

发布审阅包前请检查数据许可和验收样本用途。完整运行记录可能包含真实输入与正确答案。按需只公开自拟示例或模拟回执。

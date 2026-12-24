# Decomp Lab · v0.2.1

[English](README.md) · [全部七种方法的离线示例](examples/try_methods.py)

在统一条件下比较 LLM 如何从一份公开任务规格构建可复用的求解器。方法控制规划、委派、信息传递、停止和组合。框架控制模型调用、可见信息、封存和评分。每次调用可回溯到发送的消息、工具、参数、原始响应和对应产物。

[打开离线审阅页](review-v021/index.html) · [按方法读完整请求](review-v021/prompts/README.md) · [架构图与代码](docs/architecture.md) · [实验协议](docs/protocol.md) · [验收与局限](docs/acceptance-v021.md) · [新增方法](docs/extend.md) · [评分器](docs/benchmarks.md)

![Parsel 两版入口、依赖和真实提示词的差异](docs/preview-021.png)

## 两条分类轴

构建开始时是否已确定求解步骤，局部实现是否通过接口进入最终产物，分别决定行和列。单次回复内先规划再执行也归入静态拆解。Direct 单列为基线。方法名链接到实现。

| 构建时序 | 整体生成 | 局部组合 |
| --- | --- | --- |
| 静态拆解 | [Plan-and-Solve](decomp_lab/methods/plan_and_solve.py) · [MoT](decomp_lab/methods/mot.py) · [Least-to-Most](decomp_lab/methods/least_to_most.py) | [Parsel · Fixed DAG](decomp_lab/methods/parsel.py) |
| 动态拆解 | [DecomP](decomp_lab/methods/decomp.py) | [Code as Policies · Hierarchical](decomp_lab/methods/code_as_policies.py) |

[Direct](decomp_lab/methods/direct.py) 允许自由草稿，不要求任何特定拆解。分类对应本项目锁定的**受控变体**。MoT 的设计树供最后一次生成参考。Parsel 先固定图，逐个实现并绑定。Code as Policies 从已有实现发现缺失的调用。原方法的搜索、反馈与专用工具等未纳入本组对照。两种局部组合方法的文本实现是跨域扩展。[上游依据、变更和可见性细节](docs/modular.md)

## 五分钟审查

下载后在浏览器打开 `review-v021/index.html`，无需联网。文件含两道自拟规格、七种方法、两个版本的 28 条构建记录与 139 份真实请求和响应。失败和未展开的轨迹均保留。

1. 打开「版本对照」，选择「运输清单与最短路径」和 Parsel。两侧均选第 7 次构建，核对入口实现、可达助手和系统提示词。引用完整度提高，但主分从 2/3 降至 1/3。
2. 选择「多币种收支核对」和 Code as Policies。左侧点击「子任务描述」检查未声明的上游引用，右侧展开两处同名冲突。第三次构建后停止，未调用答题模型。
3. 在「方法对比」中对照 Direct 和 Plan-and-Solve 的请求。再到「公平性核验」查看预算、附加格式诊断、失败分布与封存依据。

[本次验收和提示词差异](docs/acceptance-v021.md) · [旧版五题审阅页](review/index.html) · [v0.2.0 原始验收](docs/acceptance.md) · [v0.1 归档](legacy/v01/README.md)

## 离线使用

建议使用 Python 3.11.9。列举方法、生成模拟示例、回放与合并报告仅需 Python 3.11+ 标准库。可直接在源码目录运行，或使用 `python3 -m pip install .` 安装命令行入口 `decomp-lab`。

```sh
python3 -B -m decomp_lab list
python3 -B -m decomp_lab demo --out scratch/demo
python3 -B -m decomp_lab verify acceptance
python3 -B -m decomp_lab verify acceptance-composite
python3 -B -m decomp_lab verify acceptance-v021
python3 -B -m decomp_lab changes acceptance-composite acceptance-v021 --out review-v021
python3 -B -m decomp_lab combine acceptance acceptance-composite --out scratch/old-combined
python3 -B -m decomp_lab verify legacy/v01/acceptance
python3 -B -m unittest discover -s tests -v
```

`verify` 复核封存的原始批次。当前版本会重新导出 HTML、JSON 和分方法的 Markdown。旧版只读回放。`changes` 比较同题、同策略、同评分计划的两个版本，分别附上两套原始回执。Python 评分核对既有回执，不运行提交。合并报告用 `combine` 从原始批次重建，各批锁独立保留。测试中的 Docker 用例只运行合成程序，本地镜像缺失时跳过。浏览器测试可选，需要 Playwright 和 Chromium 或 Chrome。

```sh
python3 -B tests/ui/check_review.py review-v021
```

## 小规模真实验收

仅 CLI 的 `accept` 请求模型。默认模型为本地 Qwen4，要求回环端点支持 Chat Completions、工具、显式推理开关、模型目录以及服务器根路径的 `/apply-template` 和 `/tokenize`。自拟 Python 题需本地 Docker 镜像 `python:3.11.9-slim-bookworm`，程序不会自动拉取。下列命令用于**新建**独立批次。

```sh
python3 -B -m decomp_lab accept --base-url http://127.0.0.1:18082/v1 --out runs/basic
python3 -B -m decomp_lab accept --composite --out runs/composite
python3 -B -m decomp_lab accept --benchmarks ../references/benchmarks --out runs/benchmark-check
```

最后一条仅选 BBH 两个输入、BigCodeBench 一题。需本地数据、pyarrow 和已验证的评测镜像，见[评测说明](docs/benchmarks.md)。另可用 `--methods direct parsel` 固定子集，用 `--policy docs/policy.example.json` 统一配置条件，见[默认配置](docs/policy.example.json)。验收出现构建失败、超时或评测错误时返回 2 并保留可审阅的记录。成功退出不代表每个答案正确。

## 发布边界

源码包只附自拟题和模拟、历史验收资料。审阅页包含验收输入、正确答案、原始请求及响应。请勿将这些题再当作未见测试。基准题、私有镜像和真实服务均不随包分发。数据与评分代码的来源及许可见[评测说明](docs/benchmarks.md)。本项目原创代码采用 [MIT 许可证](LICENSE)。第三方材料和合作机构标识另见[来源说明](THIRD_PARTY_NOTICES.md)。

**English quick start.** Open `review-v021/index.html` locally to inspect seven controlled variants, actual traces and failures. Run `python3 -B -m decomp_lab verify acceptance-v021` to replay a sealed batch offline. These are integration checks. They do not support a ranking or identify the causal effect of either axis.

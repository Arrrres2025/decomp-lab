# 从任务规格到可审计的产物

建议先读 [build](../decomp_lab/engine.py#L64)。它接收公开任务、方法、调用通道和整批策略。对照 [Least-to-Most](../decomp_lab/methods/least_to_most.py) 和 [Parsel](../decomp_lab/methods/parsel.py) 的 `flow`，能看到两种方法如何用相同的调用通道生成不同形态的产物。

```mermaid
flowchart TD
    T["Task.public · 公开规格"] --> B
    P["Policy · 批次策略"] --> B
    M["METHODS · 方法注册表"] --> B
    C["评分器、验收输入及答案"] -->|"仅摘要与规则"| B["compare · 锁定协议、实现和评分计划"]
    B -->|"每份规格 × 方法 × 独立重复"| E["engine.build · 解释 flow"]
    subgraph A["整体生成"]
        H["按阶段校验完整历史"]
        F["deliver · 一次整体交付"]
        H --> F
    end
    subgraph D["局部组合"]
        S["静态 · 先声明依赖图"]
        Y["动态 · 先实现入口"]
        V["solve_module · 按可见范围生成一个节点"]
        N["compose · 确定性绑定"]
        S --> V
        Y --> V
        V -->|"剩余节点或未定义调用"| V
        V -->|"依赖已闭合"| N
    end
    E --> H
    E --> S
    E --> Y
    H -.-> X
    F -.-> X
    S -.-> X
    V -.-> X
    X["共享调用通道 · 请求渲染、预算、Journal"] <-->|"新请求或回放"| Q["LocalChat 或历史回执"]
    F --> L["每次构建 seal.json · 全批次 closed.json"]
    N --> L
    L --> R["evaluate · 只接收已封存的批次"]
    C --> R
    R --> U["文本 · 单提示词或依赖图"]
    U -.-> X
    R --> G["Python · 类型化沙箱或原生评测器"]
    G --> O["评分回执和评测封存"]
    U --> O
    O --> I["audit · 独立回放与核验"]
    I --> K["observations · 依赖和格式诊断"]
    K --> W["离线审阅页 · JSON · 提示词册"]
    K --> Z["changes · 同题跨版本对照"]
    V0["旧版独立回放和相同诊断"] --> Z
    I --> J["可选局部验证 · 不反馈"]
    classDef shared fill:#eef2ff,stroke:#4f46e5,color:#263469
    classDef plug fill:#e9faf5,stroke:#138468,color:#125446
    class E,B,X,L,R,I shared
    class M,H,S,Y,V plug
```

实线表示数据或控制流，虚线表示使用公共模型通道。失败也生成终态记录。全批封存前，评测器不运行任何已构建的求解器。图中没有由评分回到构建的边。

## 关键边界

| 代码 | 要检查的问题 |
| --- | --- |
| [core.py](../decomp_lab/core.py) · [注册表](../decomp_lab/methods/__init__.py) | `Task.public` 白名单、`Policy`、`Stage` 和 `Step`。方法必须描述五个机制维度 |
| [CLI 的 run](../decomp_lab/__main__.py) · [batch.py](../decomp_lab/batch.py) | 预先计算评分计划。锁定公共任务、策略、方法清单、提示与源文件摘要。每个重复独立编号 |
| [engine._holistic](../decomp_lab/engine.py#L98) · [protocol.render](../decomp_lab/protocol.py) | 校验已完成的全部问答、委派来源和顺序。最后一次整体交付后再产生步骤视为违约 |
| [modular.construct](../decomp_lab/modular.py#L228) · [modular._render](../decomp_lab/modular.py#L118) | 执行器据图、调用点和当前节点构造可见信息，核对生成器要求的下一个步骤。子节点拿不到其他节点的实现或历史 |
| [modular_python.py](../decomp_lab/modular_python.py) · [绑定](../decomp_lab/modular.py#L210) | 检查接口、全局符号和依赖，逐个保留已交付实现。绑定阶段没有模型重写机会 |
| [exchange](../decomp_lab/engine.py#L20) · [provider.py](../decomp_lab/provider.py) · [store.py](../decomp_lab/store.py) | 预算、参数、拒绝、待决调用、请求和响应摘要。模型客户端仅由公共层持有 |
| [evaluation.py](../decomp_lab/evaluation.py) · [run_text](../decomp_lab/modular.py#L303) · [scorers.py](../decomp_lab/scorers.py) | 每个新输入运行一次冻结的求解器。共享文本节点每输入只算一次。Python 在隔离环境评测 |
| [audit.py](../decomp_lab/audit.py) · [report.py](../decomp_lab/report.py) · [界面](../decomp_lab/web/) | 从回执重建请求与产物，核查可见性和成本，再由同一份 JSON 渲染流程、比较与诊断 |
| [observations.py](../decomp_lab/observations.py) | 只读分析两版已核验记录，生成依赖、冲突与格式诊断。观察代码的摘要进入审阅文件 |
| [diagnostics.py](../decomp_lab/diagnostics.py) | 可选的封存后节点检验。没有模型客户端、重写入口或选优逻辑 |

## 一次构建留下什么

```text
batch/
  scoring-plan.json                验收集摘要、各题评分器和实现摘要
  lock.json                        批次条件与评分计划摘要
  build/<task>/<trial>/
    calls/0000.json                每次构建回执
    seal.json                      终态、产物、模块、绑定关系与轨迹摘要
  closed.json                      全部构建记录的有序摘要
  evaluation/
    lock.json                      构建摘要、评分规则、实际镜像与输入摘要
    cases.json                     仅评测端读取的类型化输入和预期结果
    <task>/<trial>/input-0/        文本运行逐次回执
    <task>/<trial>/score.json      文本或 Python 结果
    closed.json                    评分封存
  index.html   review.json   prompts/    可重新导出的视图
```

原始回执、评分输入和封存清单共同用于重放。合并浏览时先分别验证原始批次，再检查条件一致与题目互斥。合并视图本身不能代替这些原件。内容摘要便于发现漂移，无法抵抗对全部本地记录同时重写。对外发布时应另行保存发行包摘要。

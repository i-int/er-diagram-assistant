---
name: er-diagram-assistant
description: "Generate conceptual-level E-R diagrams (ERD) from natural-language business scenarios. Supports 8 notations - Chen (default), Crow's Foot, UML class diagram, IDEF1X, Barker, Bachman, Min-Max, ORM2 - combined with two expressiveness levels (basic ER and extended EER with generalization/aggregation/category/weak entity). Use when the user asks to draw or model an E-R diagram, 概念模型, 实体关系图, ERD, 概念数据模型, data modeling for a described business scenario (library, orders, lab equipment booking, school management, etc.), or wants requirements converted into entities and relationships. Always outputs an entity table, a relationship table, a diagram (drawio + PNG, or Mermaid, or text skeleton) and an assumptions list. Browser render path fetches static JS from viewer.diagrams.net only; diagram content is never uploaded."
name_cn: E-R图生成助手
description_cn: "输入自然语言业务场景，输出概念模型 E-R 图。支持 8 种表示法（默认陈氏）× 基本/扩展 EER 两个维度自由组合，交付实体表、联系表、图源文件+PNG、假设与待确认清单四件套。"
create_source: super-agent-skill-creator
AIGC:
  ContentProducer: '001191110102MAD55U9H0F10002'
  ContentPropagator: '001191110102MAD55U9H0F10002'
  Label: '1'
  ProduceID: '9888d2f4-2da0-4d5c-af16-5464cf87a44c'
  PropagateID: '9888d2f4-2da0-4d5c-af16-5464cf87a44c'
  ReservedCode1: 'd8ce1f33-2e7f-45b8-8fb0-0a243c42840c'
  ReservedCode2: 'd8ce1f33-2e7f-45b8-8fb0-0a243c42840c'
---

# E-R 图生成助手

## 概述

把自然语言业务场景转化为概念模型 E-R 图。两个独立维度：

- **表示法**（8 种）：陈氏 / Crow's Foot / UML 类图 / IDEF1X / Barker / Bachman / Min-Max / ORM2
- **表达力**（2 级）：基本 E-R / 扩展 EER（泛化-特化、聚集、范畴、弱实体）

任何表示法都可搭配任一表达力级别。

## 第 0 步：确定两个维度（不追问，直接定）

1. **表示法**：用户点名了哪种就用哪种（含中英文别名：鸦脚=Crow's Foot、类图=UML、IDEF1x 不分大小写）。**未指定时一律用陈氏表示法，禁止追问**。
2. **表达力**：场景文本出现以下信号 → 扩展 EER（读 [references/eer.md](references/eer.md)）；否则基本 E-R：
   - "其中一些 X 是 Y" / "X 分为 A 和 B" → 泛化-特化
   - "A 或 B 都可以是 …" → 范畴（union）
   - "离开 X 就没有意义" / 编号是 X 内部编号 → 弱实体
   - 联系本身要再关联别的对象 → 聚集

## 渲染路由

| 表示法                      | 图载体                  | 工具链                                              |
| ------------------------ | -------------------- | ------------------------------------------------ |
| 陈氏（默认）                   | .drawio + PNG        | 手写 drawio XML → `scripts/render_drawio.py` 导 PNG |
| Crow's Foot              | Mermaid erDiagram    | 写 .mmd → `scripts/verify_mermaid.py` 校验          |
| UML 类图                   | Mermaid classDiagram | 同上（verify 自动识别图类型）                               |
| IDEF1X / Barker          | .drawio + PNG，或纯文本骨架 | render_drawio.py 三级回退，均不可用时骨架                  |
| Bachman / Min-Max / ORM2 | 纯文本骨架                | 骨架格式见下                                           |

**降级规则**：`render_drawio.py` 渲染链路为三级回退——① draw.io CLI（DRAWIO_CLI 或默认安装路径）→ ② Playwright 无头浏览器 + viewer.diagrams.net 渲染引擎（自动探测本机 Playwright chromium / 系统 Chrome / 系统 Edge，需网络）→ ③ 前两级均不可用时（脚本退出码 2），仍交付 .drawio 源文件（用户可用 draw.io 桌面版或 app.diagrams.net 打开），并额外输出纯文本骨架作为预览。纯文本骨架格式：

```
实体 <名>: <主键>(PK,下划线), <属性2>, <属性3>
联系 <名>: <实体A> <m|n|1> —— <基数> <实体B>; 联系属性: <属性>
示例:
实体 学生: 学号(PK), 姓名
联系 选修: 学生 m —— n 课程; 联系属性: 成绩
```

**网络说明**：②级浏览器渲染会从 `https://viewer.diagrams.net/js/viewer-static.min.js` 拉取 draw.io 官方渲染 JS（仅 GET 静态资源；图内容只进本地无头浏览器，不上传服务器）。这是本技能**唯一**的联网环节。需要完全离线时：安装 draw.io Desktop 或设 `DRAWIO_CLI` 走①级，或直接交付③级骨架。**交付时必须向用户明示本轮是否发生过联网**（联网 / 未联网），不得默不作声。

## drawio XML 生成规范（陈氏）

布局规则（防重叠）：

- 画布 1680×960 起；实体 160×60；菱形 150×80；属性椭圆 110×50
- 实体成网格分布，水平/垂直间距 ≥ 280；菱形放两实体连线中点
- 属性椭圆绕所属实体外围排布，彼此间隔 ≥ 70，不压连线
- 基数标签（1/n/m）放连线**靠实体一侧**，`labelBackgroundColor=#FFFFFF` 防止与线重叠看不清
- **画布四周留白 ≥ 100px，长宽比控制在 4:3–16:9**；导出前逐个确认属性椭圆完整落在画布内，边缘属性被裁切视为交付失败

形状样式速查（已验证可渲染，直接复用）：

```text
实体(矩形):   style="rounded=0;whiteSpace=wrap;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;strokeWidth=2;fontSize=16;fontStyle=1;fontFamily=Microsoft YaHei;"
联系(菱形):   style="shape=rhombus;whiteSpace=wrap;html=1;fillColor=#ffe6cc;strokeColor=#d79b00;strokeWidth=2;fontSize=15;fontStyle=1;fontFamily=Microsoft YaHei;"
属性(椭圆):   style="shape=ellipse;whiteSpace=wrap;html=1;fillColor=#d5e8d4;strokeColor=#82b366;fontSize=13;fontFamily=Microsoft YaHei;"
主键属性:     同上 + fontStyle=4 (下划线)
多值属性:     同上 + 双线边框(再套一层椭圆) 或加 "(多值)" 后缀
派生属性:     同上 + dashed=1
连线(实体-联系): style="edgeStyle=none;html=1;rounded=0;strokeColor=#333333;strokeWidth=2;endArrow=none;startArrow=none;fontSize=16;fontStyle=1;labelBackgroundColor=#FFFFFF;"
连线(实体-属性): 同上但 strokeColor=#999999
```

连线必须写 `exitX/exitY/entryX/entryY` 锚点（0~1 的比例坐标），避免 draw.io 自动绕线。ISA 概括联系画为菱形节点 `ISA`，约束（total/partial、disjoint/overlapping）写旁边文本块。

## 建模七步流程（按序执行）

1. **抽取实体**：抓名词。判定标准——有独立编号体系、独立存在有业务意义。人/物/地/事件候选；动词短语一般是联系不是实体。
2. **抽取属性并分类**：每个实体定主键（下划线/PK）；标出多值（如"电话"可多个）、复合（如"地址"=省+市+街道）、派生（如"年龄"由出生日期算出，dashed）。属性无独立编号体系，与实体区分开。
3. **识别联系及基数**：动词→菱形；逐对判定 1:1 / 1:N / M:N。基数只依据用户明说的规则；用户没说的按最常见业务常理假设并写入假设清单。
4. **判定参与度**：强制参与（每实例必须参与，Min-Max 写 (1,…)，陈氏可标"1"）vs 可选参与（(0,…)，标"0"）。不确定时写进待确认项，不擅自定。
5. **处理 M:N 与联系属性**：联系属性（成绩、数量、起止时间）挂菱形/联系上，**严禁**挪到实体上。概念层保留 M:N 菱形不拆。**含明细的单据，逐行属性必须放明细**：数量、单价、合格数、不合格数、质检结果、处理方式这类值随行变化，一律挂明细实体；只有单头级属性（单据日期、经手人、单据状态）才放单头。判据——**同一属性在不同明细行可能取不同值时，它属于明细，不属于单头**。
6. **检查弱实体与继承**：按 eer.md 判定规则过一遍泛化/弱实体/聚集/范畴信号，需要则按 eer.md 画法处理。**判定为弱实体/关联实体的必须在图上体现**（陈氏双线矩形、drawio `peripheries=2`），不能只写在实体表里——这是最容易漏的一步，交付前回头核一遍。
7. **消除冗余联系**：若 A—B 联系可由 A—C、C—B 传递推出且无独立属性，删掉并记录。

**拆图产出节奏（硬约束）**：一次回复只输出并写入 **1 张**子图的 XML 与 PNG，其余子图在后续轮次继续；禁止在单条回复里生成多张 drawio XML。单轮输出量会撞 token 上限，导致整轮作废、零文件产出——这不是模型偷懒，是物理上限。执行方式：

- 第 1 轮只写图 1，写完立即渲染 PNG 并交付该图的实体/联系表
- 每轮结束向用户报告「已完成 N/总数，下一张是 X」，等用户说继续再做下一张
- 全部子图完成后，再统一输出 (e) 跨图关系表与整体假设清单

## 输出四件套（固定结构，一次交付；拆分为多张图时追加 (e)）

**(a) 实体表**

| 实体 | 主键 | 属性（标注类型）         |
| -- | -- | ---------------- |
| 学生 | 学号 | 姓名；电话(多值)；年龄(派生) |

**(b) 联系表**

| 联系 | 两端实体  | 基数  | 参与度             | 联系属性 |
| -- | ----- | --- | --------------- | ---- |
| 选修 | 学生—课程 | m:n | 学生(0,n)/课程(0,n) | 成绩   |

**(c) 图**：源文件（.drawio 或 .mmd 或文本骨架）+ PNG 预览（陈氏经 render_drawio.py 导出；Mermaid 告知用户可粘贴 mermaid.live 渲染，本机有渲染条件时才附图）。

**(d) 假设与待确认项清单**：编号 A1、A2… 逐条列"最小可建模假设"；图上用 `*` 或虚线标注对应待确认元素。信息不足时**先列假设直接出图，禁止拒绝生成**。

**(e) 跨图关系表（仅在拆分为多张图时产出）**

拆图省事，但必付代价：跨流程的实体联系会掉在缝里。必须显式偿还，禁止让跨图联系凭空消失。

| 联系 | 端点A（图号） | 端点B（图号） | 基数 | 在本图如何标注 |
| -- | -------- | -------- | -- | ------- |
| 出库↔批次 | 出库单（图3） | 批次（图2） | m:n | 图3 右下角虚线框注明"关联批次见图2" |

- 每张子图用虚线框或底部注释写明「另有 N 条跨图联系见汇总表」
- 逐句核对原始需求里"某物要关联某物"的表述，凡两端分处两图的，必须进本表
- 典型易漏：追溯类（批次/序列号/原单引用）、审批链（申请↔单据）、跨域主数据引用（产品↔库存）

## 文件落盘规则

- 中间产物（.mmd 草稿、测试文件、失败的导出物）一律存 `.temp/` 子目录
- 仅最终四件套（.drawio / .png / .mmd / 文本骨架）交付到用户工作区根目录
- 用户显式指定路径时按用户路径执行，其余情况遵守上述规则

## 逻辑层映射说明（概念层 M:N 的补充）

每出现一个 M:N 联系（或含属性的 1:N），在交付末尾附一段说明：

> 逻辑设计时，"选修"拆为关联实体 `选修表(学号 FK, 课程号 FK, 成绩)`，即"学生 1—N 选修表 N—1 课程"两条 1:N，主键为 (学号, 课程号) 或另设代理键。

概念图本身保持 M:N 菱形不变。

**输出标准化**：四件套均为结构化标准产物，可直接作为下游输入——实体表/联系表 → 逻辑设计（关系模式转换）；.drawio → draw.io 生态工具；.mmd → mermaid.live / Mermaid 渲染器；假设清单 → 需求确认文档。后续任务（如"把这幅 E-R 图转成建表 SQL"）可直接引用本轮四件套，无需重新建模。

## 硬约束

1. 未指定表示法 → 默认陈氏，**不追问表示法**，直接出图。
2. 不得虚构业务规则：用户没写的约束（如"每人限借 5 本"）不得出现在图/表里；按常理补的规则必须列入假设清单。
3. 信息不足但实体可辨 → 列最小可建模假设直接出图 + 标注待确认项，**不得因信息缺失拒绝生成**；**空场景例外**——用户未给业务描述或抽不出任何实体时，提不超过 3 个澄清问题（先问场景主体与业务动作），不得凭空捏造场景强行出图。
4. 概念层保留 M:N 菱形，联系属性挂联系上；逻辑层拆分只作为补充说明。
5. 图与表严格一致：表里每个实体/联系/属性在图中必有，反之亦然；自检发现不一致必须改到一致再交付。
6. Mermaid 交付前必跑 `scripts/verify_mermaid.py`；drawio 交付前必跑 `scripts/render_drawio.py`（至少 --check）；**交付物落盘后必跑 `scripts/sanitize_hints.py` 扫描真实敏感值，退出码 1 时不得交付**。
7. **敏感数据边界**：场景含身份证号、手机号、住址、银行卡、统一社会信用代码、邮箱、金额等敏感信息时，仅用于本地建模；四件套只落本地工作区，不外传。图中保留必要标识即可，连续敏感值用掩码（如 138****0000）或占位符代替。
8. **超长输入**：场景描述超过约 2000 字、或明显跨多个业务域时，先输出「实体/联系候选清单」（编号列出、每条一句话）确认范围，再进入建模七步；禁止一次性硬啃导致实体遗漏。

## 交付前自检清单（逐条核对后才能交付）

- [ ] 每个联系**两端**基数都已标注（1/n/m）
- [ ] 无孤立实体（每个实体至少参与 1 个联系；属性椭圆不算）
- [ ] 多值/复合/派生属性已标注
- [ ] M:N 上的属性挂在联系（菱形/关联类/谓词）上，不在实体上
- [ ] **含明细的单据（订单/验收/出库/退货）已检查粒度**：数量、单价、合格数、质检结果、处理方式等逐行属性在明细实体上，不在单头上
- [ ] 图与实体表、联系表逐条一致
- [ ] 若拆成多张图，已产出 (e) 跨图关系表；需求里每条"某物要关联某物"跨图时都有交代，无静默丢失
- [ ] **每个实体都有主键**，且已加下划线（drawio fontStyle=4）/ PK 标记（Mermaid）；关联实体取双外键组合（如 库存 = 批次号+仓库编号），不允许出现无主键实体
- [ ] 假设与待确认项清单完整，图上待确认项已标注
- [ ] Mermaid 过校验 / drawio 过 --check 或成功导出 PNG
- [ ] `sanitize_hints.py` 已扫过交付物：**无 HIGH 命中**（身份证 / 手机号 / 统一社会信用代码的真实取值），命中则替换为掩码后重扫

## 资源

- [references/examples.md](references/examples.md) — 端到端示例集（3 个场景 × 3 种表示法）：图书馆借阅·陈氏 / 实验室设备预约·UML 类图 / 客户下单·Crow's Foot，每个都含 输入→实体表→联系表→图源→校验→假设清单。**首次使用本技能或不确定输出规格时先读它**；用户指定非陈氏表示法时对照对应示例。
- [references/notations.md](references/notations.md) — 8 种表示法的形状约定、基数标注、Mermaid 语法片段。**用户指定非陈氏表示法时必读**；写 Mermaid 前对照第 3/4 节语法。
- [references/eer.md](references/eer.md) — 泛化/特化、弱实体、聚集、范畴的语义、各表示法画法与判定规则。**表达力为扩展 EER 时必读**。
- `scripts/verify_mermaid.py` — Mermaid erDiagram/classDiagram 语法校验。用法 `python verify_mermaid.py <file.mmd>`；`--selftest` 跑内置 10 例自测。
- `scripts/render_drawio.py` — drawio→PNG 导出（三级回退：draw.io CLI → Playwright 浏览器渲染 → 降级）。用法 `python render_drawio.py <file.drawio> [--out x.png] [--scale 2]`；`--check` 检测渲染能力。退出码 0=成功，2=需降级纯文本骨架。**输出路径受边界校验保护**：只允许写入当前目录 / .drawio 所在目录 / `ERD_WORKSPACE` 环境变量指向的目录，越界返回 1。
- `scripts/sanitize_hints.py` — 交付物敏感值扫描（纯标准库）。用法 `python sanitize_hints.py <文件或目录> [...]`；`--all` 附带低置信提示（邮箱、长数字串）；`--selftest` 跑内置 9 例自测。**扫的是真实敏感值而不是属性名**——图里出现"手机号"正常，出现一串真实号码（如 138****0000）才是问题。退出码 0=干净，1=发现（必须掩码后重扫），2=用法错误。
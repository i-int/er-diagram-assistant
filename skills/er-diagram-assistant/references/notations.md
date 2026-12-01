---
AIGC:
  ContentProducer: '001191110102MAD55U9H0F10002'
  ContentPropagator: '001191110102MAD55U9H0F10002'
  Label: '1'
  ProduceID: '7518c499-6bf4-4b10-9ed3-11d4d3532caf'
  PropagateID: '7518c499-6bf4-4b10-9ed3-11d4d3532caf'
  ReservedCode1: 'a8e1553d-ed0b-494e-9fb4-fd17808a9b2c'
  ReservedCode2: 'a8e1553d-ed0b-494e-9fb4-fd17808a9b2c'
---

# E-R 表示法速查（8 种）

> 按需加载：当用户指定非默认表示法，或需要确认某表示法的语法细节时阅读本文件。
> 用户未指定表示法时直接用陈氏表示法，不追问。

## 目录

1. 决策总表（表示法 × 表达力 × 渲染工具）
2. 陈氏（Chen）——默认
3. Crow's Foot（鸦爪）
4. UML 类图
5. IDEF1X
6. Barker
7. Bachman
8. Min-Max
9. ORM2

---

## 1. 决策总表

| 表示法 | 基数标注位置 | 联系表示 | 主键标注 | 渲染工具 |
|--------|------------|---------|---------|---------|
| 陈氏 | 连线两端标 1/N/M | 菱形 | 属性椭圆下划线 | draw.io（.drawio + PNG） |
| Crow's Foot | 线端鸦爪符号 | 无独立菱形，靠线型+角色名 | PK 标记 / 下划线 | Mermaid erDiagram |
| UML 类图 | 多重度 `1..*` | 关联线（可命名） | 属性前 `PK` | Mermaid classDiagram |
| IDEF1X | 线端圆点/装饰 | 标识/非标识联系 | 主键置顶加 `FK` | draw.io 或纯文本骨架 |
| Barker | 线端"爪"（一杠三点） | 线上写联系名 | `#`/`*`/`o` 前缀 | draw.io 或纯文本骨架 |
| Bachman | 线端箭头 | 线上联系名 | 属性加下划线 | 纯文本骨架 |
| Min-Max | 连线两端标 `(min,max)` | 线上联系名 | 按所属表示法定 | 纯文本骨架 |
| ORM2 | 角色 readings + 频率约束 | 谓词（事实表） | 实体加下划线参考模式 | 纯文本骨架 |

表达力维度（与表示法独立）：基本 E-R 用 1-8 节语法即可；需要泛化/特化、聚集、范畴、弱实体时，阅读 [eer.md](eer.md)。

---

## 2. 陈氏（Chen）——默认

**形状约定**：矩形=实体，菱形=联系，椭圆=属性，连线无箭头，基数标在连线两端（靠实体一侧）。

**规则**：
- 1:N —— "1"端标 1，"N"端标 n；M:N —— 两端标 m 和 n
- 主键属性加下划线（draw.io 中用 `fontStyle=4`）
- M:N 联系属性（如"成绩"）挂椭圆连到菱形上，不挂到实体
- 参与度：强制参与可标"1"（最小为1），可选参与标"0"；不确定时不标，写进假设清单
- 弱实体：双矩形 + 识别联系双菱形（详见 eer.md）

**渲染**：生成 .drawio XML（mxGraphModel），然后运行 `scripts/render_drawio.py` 导出 PNG；CLI 不可用时降级为纯文本骨架（仍交付 .drawio 源文件）。

**draw.io 最小片段**（记忆锚点，完整示例见 SKILL.md 工作流）：

```
实体:   style="rounded=0;..."                     矩形
联系:   style="shape=rhombus;..."                 菱形
属性:   style="shape=ellipse;..."                 椭圆；主键加 fontStyle=4
连线:   style="edgeStyle=none;endArrow=none;..."  无箭头，label 写基数
```

**纯文本骨架**（降级格式）：

```
实体 系: 系号(PK), 系名
联系 设置: 系 1 —N 教研室
联系 选修: 学生 M —N 课程; 联系属性: 成绩
```

---

## 3. Crow's Foot（鸦爪）

**形状约定**：矩形=实体（内列属性），连线=联系（无菱形），线端鸦爪符号表达基数与可选性。

**鸦爪符号**（Mermaid erDiagram 已封装，直接用以下语法）：

| Mermaid 语法 | 左端 | 右端 | 含义 |
|---|---|---|---|
| `\|\|` | `\|\|` | 恰好 1 | 强制 1 |
| `o\|` | `o\|` | 0 或 1 | 可选 1 |
| `}\|` | `}\|` | 1 或多 | 强制多 |
| `}o` | `}o` | 0 或多 | 可选多 |

**Mermaid erDiagram 语法**：

```mermaid
erDiagram
    STUDENT ||--o{ ENROLLMENT : "选修"
    COURSE  ||--o{ ENROLLMENT : "被选修"
    ENROLLMENT {
        string student_id PK
        string course_id  PK
        numeric grade
    }
```

**规则**：
- M:N 在鸦爪中直接拆为关联实体（ENROLLMENT）+ 两条 1:N；联系属性放进关联实体
- 属性行内 `PK` = 主键，`FK` = 外键，`UK` = 唯一键
- 校验用 `scripts/verify_mermaid.py`（自动检测 erDiagram 头）

---

## 4. UML 类图

**形状约定**：矩形三段式（类名 / 属性 / 操作），关联线 + 多重度，`--|>` 空心三角=泛化。

**Mermaid classDiagram 语法**：

```mermaid
classDiagram
    class Student {
        +studentId : string «PK»
        +name : string
    }
    class Course {
        +courseId : string «PK»
        +credit : int
    }
    Student "1" --> "0..*" Course : 选修
```

**规则**：
- 概念模型阶段省略操作段；属性前 `«PK»` 标主键
- 多重度：`1`、`0..1`、`1..*`、`*`、`0..*`
- M:N 允许直接画关联线（不必先拆），**联系属性的两种等价画法按图载体选择，不自由发挥**：
  - **画法 A（关联类）**：独立类框 + `..` 虚线连到关联线上，类上标 `<<关联类>>` 注记；本机渲染已验证可行，**仅适用于 .drawio / 手绘，不得写进 .mmd**（Mermaid 无 association class 语法）
  - **画法 B（拆独立类）**：把联系拆为独立类，两条 `1 --> "0..*"` 指过去，联系属性落在该类上；`verify_mermaid.py` 零警告，`examples.md` 示例 2 即此画法
  - **决策规则**：目标载体是 Mermaid → 只能画法 B；载体是 .drawio → A/B 二选一。无论选哪种，必须把「选择 + 理由」写入假设清单，并说明与陈氏「菱形上挂属性」的位置差异
- 泛化用 `Student <|-- GraduateStudent`；校验用 `scripts/verify_mermaid.py`

---

## 5. IDEF1X

**形状约定**：方角矩形=独立实体，圆角矩形=依赖（弱）实体；实线=标识联系（父实体主键迁移为子实体主键的一部分），虚线=非标识联系；线端圆点/装饰表基数；外来键标 `FK`。

**纯文本骨架**：

```
实体 DEPARTMENT(独立): dept_id(PK), dept_name
实体 EMPLOYEE(独立): emp_id(PK), dept_id(FK), name
标识联系: DEPARTMENT 1 ——o< EMPLOYEE  (实线, dept_id 迁移为 FK 并入 PK)
非标识联系: EMPLOYEE 1 ----o< TASK (虚线, FK 不入 PK)
```

**要点**：识别联系（实线）只用于弱实体；普通外键引用用非标识联系（虚线）。有 draw.io 环境时可用其 IDEF1X 形状库画图。

---

## 6. Barker（Oracle Bakers 记法）

**形状约定**：圆角矩形=实体；属性前缀：`*`=必填，`o`=可选，`#`=唯一标识（主键）；线端"爪"类似鸦爪（一竖杠=1，三爪=多，圆圈=可选）。

**纯文本骨架**：

```
实体 DEPARTMENT: #dept_id, *dept_name
实体 EMPLOYEE: #emp_id, *name, o#emp_no, *dept_id(FK)
联系: DEPARTMENT ==1==< EMPLOYEE  (每名员工必须属于一个部门)
```

**要点**：线上两端写参与角色短句；两端均强制时用双线联系。有 draw.io 环境时可用 Barker 形状库。

---

## 7. Bachman

**形状约定**：实体矩形，属性椭圆或列在实体内，联系为带名字的连线，线端单箭头指向"1"端，双箭头/无箭头表多端；属性可加下划线表主键。

**纯文本骨架**：

```
实体 STUDENT: 学号(PK, 下划线), 姓名
实体 COURSE: 课程号(PK), 课程名
联系 选修: STUDENT ←→ COURSE  (STUDENT 端 1, COURSE 端 N ... 按场景定)
```

**要点**：箭头指向基数"1"的一方；M:N 直接连线并在旁标注 m:n。

---

## 8. Min-Max

**形状约定**：在每条连线两端标注 `(min, max)` 对，精确表达参与约束（既是表示法也是约束标注方式，常叠加在其他表示法上）。

**纯文本骨架**：

```
实体 STUDENT —— 选修 —— COURSE
STUDENT 端: (0, n)   每门课被 0..n 个学生选
COURSE  端: (1, m)   每个学生至少选 1 门课
```

**要点**：`(1,1)` = 强制且唯一；`(0,1)` = 可选且至多一；`(0,n)`/`(1,n)` = 多。Min-Max 常作为陈氏/鸦爪图的补充标注层。

---

## 9. ORM2

**形状约定**：椭圆=实体类型（内含参考模式即主键，加下划线），事实谓词=两端为角色框的连线（矩形角色框），频率约束 `(min..max)` 标在角色上，圈加叉=排他约束。

**纯文本骨架**:

```
实体 Student[学号] —— 就读 —— 班级[班级号]
谓词: Student (1..1) 就读 (0..n) Class
谓词: Student (0..n) 选修 (0..n) Course; 值对象 成绩 挂在"选修"上
```

**要点**：ORM2 不区分属性与实体——属性是"值对象"，只在事实句中充当角色；联系属性表达为值类型参与谓词。M:N 无需拆分。

---

## 通用提醒（全表示法）

1. 概念层一律保留 M:N 联系（不拆表），联系属性挂在联系/谓词/关联类上；逻辑层映射说明统一按 SKILL.md 第 7 步给出。
2. 基数标注完不完整、图与表是否一致，交付前跑 SKILL.md 的自检清单。
3. 每种表示法交付四件套结构完全相同，只是"图"的载体不同（drawio / Mermaid / 纯文本）。

> AI生成
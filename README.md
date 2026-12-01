[![selftest](https://github.com/i-int/er-diagram-assistant/actions/workflows/selftest.yml/badge.svg)](https://github.com/i-int/er-diagram-assistant/actions/workflows/selftest.yml)

# E-R 图生成助手（er-diagram-assistant）

一个给 AI Agent 用的 **Skill**：输入一段自然语言业务场景，输出概念模型 E-R 图四件套——实体表、联系表、图源文件（+PNG 预览）、假设与待确认清单。

支持 **8 种表示法 × 2 级表达力** 自由组合：

| 维度 | 取值 |
| --- | --- |
| 表示法 | 陈氏（默认）、Crow's Foot、UML 类图、IDEF1X、Barker、Bachman、Min-Max、ORM2 |
| 表达力 | 基本 E-R、扩展 EER（泛化-特化 / 聚集 / 范畴 / 弱实体） |

## 特点

- **零追问出图**：未指定表示法时默认陈氏直接出图，信息不足列最小可建模假设，不拒绝生成。
- **概念层纯度**：M:N 联系保留菱形、联系属性挂联系上，逻辑层拆分只作补充说明。
- **图与表强一致**：交付前逐条自检（基数、主键、多值/派生属性、单据明细粒度、跨图关系）。
- **可验证**：三条免依赖自检脚本，纯 Python 标准库，无第三方包。

## 目录结构

```
skills/er-diagram-assistant/
├── SKILL.md                 # 技能主文件（含建模七步、drawio 规范、自检清单）
├── references/
│   ├── examples.md          # 3 个端到端示例（3 种表示法）
│   ├── notations.md         # 8 种表示法的形状/基数/Mermaid 语法
│   └── eer.md               # 泛化、弱实体、聚集、范畴的画法与判定
└── scripts/
    ├── verify_mermaid.py    # Mermaid erDiagram / classDiagram 语法校验
    ├── render_drawio.py     # .drawio → PNG 导出（三级回退）
    └── sanitize_hints.py    # 交付物敏感值扫描（身份证/手机号/银行卡/统一社会信用代码）
```

## 安装

把 `skills/er-diagram-assistant` 整个目录放到你的 Agent 技能目录下即可。

**Claude Code（用户级，全局生效）**

```bash
# macOS / Linux
mkdir -p ~/.claude/skills && cp -r skills/er-diagram-assistant ~/.claude/skills/

# Windows PowerShell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.claude\skills" | Out-Null
Copy-Item -Recurse skills\er-diagram-assistant "$env:USERPROFILE\.claude\skills\"
```

需要只对某个项目生效时，放到项目根目录的 `.claude/skills/` 下。其他支持 `SKILL.md` 约定的 Agent 框架同理：保持目录名与 frontmatter 里的 `name` 一致。

## 使用

装上后直接用自然语言触发，例如：

> 帮我画图书馆借阅系统的 E-R 图
> 用 Crow's Foot 表示法给实验室设备预约建模
> 学生分成本科生和研究生，画扩展 EER

## 依赖

| 组件 | 必需 | 说明 |
| --- | --- | --- |
| Python 3.8+ | 是 | 三个脚本均只用标准库 |
| draw.io Desktop | 可选 | 有则走本地 CLI 导出 PNG，完全离线 |
| Playwright + Chromium | 可选 | 无 draw.io 时用无头浏览器渲染（需联网，见下） |

两者都没有时不会失败：脚本退出码 2，技能自动降级为交付 `.drawio` 源文件 + 纯文本骨架预览。

## 联网行为

PNG 渲染链路只有第 ② 级会联网，且仅 `GET https://viewer.diagrams.net/js/viewer-static.min.js`（draw.io 官方渲染引擎静态资源）。**图内容只进本地无头浏览器，不上传任何服务器。** 追求完全离线：安装 draw.io Desktop，或设置 `DRAWIO_CLI` 环境变量指向可执行文件，走第 ① 级。

## 自检

```bash
python skills/er-diagram-assistant/scripts/verify_mermaid.py --selftest     # 10 例
python skills/er-diagram-assistant/scripts/sanitize_hints.py --selftest     # 9 例
python skills/er-diagram-assistant/scripts/render_drawio.py --check         # 探测渲染能力
```

前两条退出码 0 即通过；`--check` 返回 2 表示本机无渲染途径（属正常，会降级）。

> 注：直接用 `sanitize_hints.py` 扫 `scripts/` 目录会命中脚本内置的自测样本（检测器必须自带样例），这是预期行为，不影响 `--selftest` 通过。

## 出处与 AIGC 标识

本技能的初版由**天翼 AI** 的 `super-agent-skill-creator` 生成，`SKILL.md` 的 YAML frontmatter 保留了平台写入的 AIGC 隐式标识字段（`AIGC.ContentProducer` / `ProduceID` / `Label` 等）。

按《人工智能生成合成内容标识办法》及 GB 45438—2025 的要求，生成合成内容的隐式标识不得删除、篡改、伪造或隐匿，因此**请勿在二次分发时移除该字段**。它不是隐私数据：`ContentProducer` 是服务提供者编码，`ProduceID` 是内容编号，均不含个人信息。

## License

[MIT](LICENSE)

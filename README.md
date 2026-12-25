# canvascheck

[![CI](https://github.com/uppercrusteve/canvascheck/actions/workflows/ci.yml/badge.svg)](https://github.com/uppercrusteve/canvascheck/actions/workflows/ci.yml)

> **TL;DR** — canvascheck is a zero-dependency Python 3.10+ CLI and library that statically checks the structure and connections of a JSON Canvas (`.canvas`) file from disk or stdin. It reports explainable, rule-coded findings in Chinese text or `--json`, with exit codes **0** (no errors or warnings), **1** (errors or warnings present), **2** (input or JSON error). It is read-only: it never edits a canvas, never launches or renders Obsidian, never touches the network, and is **not** an official validator.

**canvascheck 是什么？** 一个面向 Obsidian 风格 `.canvas`（JSON Canvas）文件的本地静态体检器：读出 JSON，检查顶层结构、节点几何与类型必填字段、颜色、边端点与方位/箭头枚举、重复 id、悬空引用、孤立节点、重复边、自环与有向环，然后用带规则代码、JSON 路径、原因说明的中文报告或机器可读 `--json` 告诉你哪里可能有问题。它不修改画布，不需要安装或打开 Obsidian，也不是官方校验器。

## 做什么

- 读取 `.canvas` JSON（**文件路径**或 **stdin**；UTF-8，容忍 BOM），只读、离线、零第三方依赖，仅使用 Python 标准库。
- 用 **43 条确定性规则**（`CC001`–`CC403`）给出可解释问题：规则代码、分级（`fatal` / `high` / `medium` / `low`）、JSON 路径（如 `$.nodes[2].x`）、中文原因。
- 按 `errors` / `warnings` / `info` 三个桶输出：`high` → errors（错误）、`medium` → warnings（警告）、`low` → info（提示）；`fatal` 只用于输入/JSON 级错误。
- 输出中文人读报告（默认）或 `--json`（包含 `errors`、`warnings`、`info`、`summary`）。
- 统计：节点总数、边总数、组数、孤立节点数、按 `type` 的 `counts`（`text` / `file` / `link` / `group`，未知类型按原文追加）。
- 可选有向环检测：默认启用，确定性迭代式 DFS；`--no-cycles` 可关闭（不产生 `CC403`）。
- 清晰的退出码：`0` = 没有错误/警告（允许 `info`）；`1` = 存在任意错误或警告；`2` = 输入读取/解码/为空或 JSON 解析失败。
- 78 个 `unittest` 测试；CI 矩阵覆盖 Python 3.10 / 3.12 / 3.13。

**明确不做**

- 不打开、不启动、不渲染、不修改、不修复、不格式化 Obsidian 或任何 `.canvas` 文件；不写入任何画布（只读入内存）。
- 不是 Obsidian、JSON Canvas 或任何上游项目的官方校验器，也不代表它们的立场；不声称"通过 canvascheck 就能在 Obsidian 里正确渲染"。
- 不检查排版视觉效果：节点重叠、越界、连线走线、`group` 是否真的在几何上包含子节点、文本是否溢出等都不在范围内。
- 不校验 `subpath`、`background`、`backgroundStyle`、边的 `label` 等可选字段的类型或语义；不检查 URL 语法、链接可达性、`file` 指向的文件是否存在、Markdown 内容。
- 不检测重复的 JSON 键（由标准解析器后者覆盖前者）；不做版本推断（JSON Canvas 没有版本字段）。
- 不联网、不发送遥测、不调用模型、不读取画布之外的任何数据。

## 怎么跑

要求 **Python ≥ 3.10**，运行期零依赖，无需 `pip install`。在仓库根目录直接运行：

```bash
python -m canvascheck --version
python -m canvascheck --help

# 体检自带示例：干净画布 -> 退出码 0
python -m canvascheck examples/demo.canvas

# 体检带问题的示例：错误 + 警告 + 提示 -> 退出码 1
python -m canvascheck examples/broken.canvas

# 机器可读 JSON（errors / warnings / info / summary）
python -m canvascheck --json examples/demo.canvas
python -m canvascheck --json examples/broken.canvas

# 从 stdin 读取；省略 PATH 与写 - 等价
type notes.canvas | python -m canvascheck
type notes.canvas | python -m canvascheck --json
type notes.canvas | python -m canvascheck --no-cycles

# 退出码：0=无错误/警告（允许提示） 1=有错误或警告 2=输入/JSON 错误
python -m canvascheck notes.canvas; echo "exit=$?"

# 可选安装出 `canvascheck` 命令（不安装也能用 python -m canvascheck）
python -m pip install .
canvascheck examples/demo.canvas
```

也可以作为库使用（全部是纯函数，返回 `Report`）：

```python
from canvascheck import check_document, check_text, check_path

report = check_path("examples/demo.canvas")          # 读文件；读取失败返回 fatal Report（exit_code == 2）
report = check_text('{"nodes": [], "edges": []}')    # 解析并校验文本
report = check_document({"nodes": [...], "edges": [...]}, detect_cycles=False)

print(report.exit_code)      # 0 / 1 / 2
print(report.ok)             # exit_code == 0
print(report.to_dict())      # 与 --json 相同的结构
print(report.format_text())  # 中文人读报告
print(report.errors, report.warnings, report.info)
```

`examples/demo.canvas`（干净画布）默认输出：

```text
canvascheck 0.1.0 — JSON Canvas 静态结构体检（非官方校验器，只读，不打开 Obsidian）
来源: examples/demo.canvas

未发现任何问题。

统计: 节点 6（text 2 / file 1 / link 1 / group 2） · 边 4 · 组 2 · 孤立节点 0
结论: 通过 — 0 个错误, 0 个警告, 0 个提示 · 退出码 0
退出码: 0=无错误/警告（允许提示） · 1=存在错误或警告 · 2=输入或 JSON 无法解析
```

`examples/broken.canvas` 的节选（完整输出共 6 个错误、6 个警告、1 个提示）：

```text
错误 (6)
  [CC203] $.nodes[2].id
      节点 id "question" 重复（首次出现在 $.nodes[0]）
  [CC213] $.nodes[4].height
      节点 height 必须大于 0（实际为 -40）
  [CC307] $.edges[1].toNode
      边的 toNode 指向未定义的节点 "ghost"（悬空引用）
  ...
警告 (6)
  [CC216] $.nodes[3].color
      color 无效：字符串 "coral"；应为预设 "1".."6" 或十六进制颜色（如 "#FF8800"）
  [CC402] $.nodes[4]
      孤立节点 "negative"：没有任何边引用它（group 容器不参与此规则）
  [CC403] $.edges
      检测到有向环（2 个节点）："source" → "loop" → "source"
  ...
提示 (1)
  [CC313] $.edges[4]
      自环：节点 "loop" 的边指向自身（仅提示）

统计: 节点 8（text 5 / file 1 / link 1 / group 1） · 边 6 · 组 1 · 孤立节点 2
结论: 未通过 — 6 个错误, 6 个警告, 1 个提示 · 退出码 1
```

`--json` 输出示例（`examples/demo.canvas`）：

```json
{
  "tool": "canvascheck",
  "version": "0.1.0",
  "source": "examples/demo.canvas",
  "errors": [],
  "warnings": [],
  "info": [],
  "summary": {
    "ok": true,
    "exitCode": 0,
    "errors": 0,
    "warnings": 0,
    "info": 0,
    "total": 0,
    "nodes": 6,
    "edges": 4,
    "groups": 2,
    "orphans": 0,
    "orphanIds": [],
    "counts": {
      "text": 2,
      "file": 1,
      "link": 1,
      "group": 2
    }
  }
}
```

## 规则与分级

### 分级、输出桶与退出码

| 级别 | `severity` | JSON 所在桶 | `level` | 文本报告标题 | 对退出码的影响 |
| --- | --- | --- | --- | --- | --- |
| 致命（仅输入/JSON） | `fatal` | `errors` | `error` | 输入错误（stderr 单行） | 退出码 **2**，体检未执行 |
| 高（错误） | `high` | `errors` | `error` | 错误 | 退出码 **1** |
| 中（警告） | `medium` | `warnings` | `warning` | 警告 | 退出码 **1** |
| 低（提示） | `low` | `info` | `info` | 提示 | 不影响；**只有 info 时退出码为 0** |

| 退出码 | 含义 |
| --- | --- |
| `0` | 没有任何 error 或 warning；允许存在 info（如重复边 `CC312`、自环 `CC313`、未知类型 `CC205` 等低级别提示） |
| `1` | 至少存在一条 error（`high`）或 warning（`medium`） |
| `2` | 输入/JSON 错误：文件或 stdin 无法读取、非 UTF-8、输入为空（`CC001`）、JSON 解析失败（`CC002`）；或命令行用法错误（argparse 默认退出 2）。`--json` 时 stdout 仍输出结构化 JSON（`errors` 含 `fatal`，`summary.exitCode = 2`）；文本模式只在 stderr 输出一行 `canvascheck: 输入错误 [CCxxx] ...` |

### 规则表（43 条）

**输入与解析**

| 规则 | 级别 | 触发条件与说明 |
| --- | --- | --- |
| `CC001` | `fatal` | 文件无法读取（不存在、是目录、无权限）、stdin 读取失败、字节不是有效 UTF-8、输入为空或只有空白/BOM。 |
| `CC002` | `fatal` | JSON 语法错误（给出第几行第几列附近与解析器消息），或嵌套层级过深。 |

**顶层结构**

| 规则 | 级别 | 触发条件与说明 |
| --- | --- | --- |
| `CC101` | `high` | 顶层不是 JSON 对象（实际为数组、字符串、数值、`null` 或布尔）。 |
| `CC102` | `high` | `nodes` 存在但不是数组；按空处理，且不再追加 `CC401`。 |
| `CC103` | `high` | `edges` 存在但不是数组。 |
| `CC104` | `medium` | 缺少 `nodes` 字段，按空数组处理（宽松）。 |
| `CC105` | `medium` | 缺少 `edges` 字段，按空数组处理（宽松）。 |

**节点通用字段**（对每个节点对象都检查，包括未知 `type` 的节点）

| 规则 | 级别 | 触发条件与说明 |
| --- | --- | --- |
| `CC201` | `high` | 节点条目不是对象。 |
| `CC202` | `high` | 节点 `id` 缺失、不是字符串，或是空/纯空白字符串。 |
| `CC203` | `high` | 节点 `id` 与更早的节点重复（在重复出现的条目上报一次，消息给出首次下标）。 |
| `CC204` | `high` | 节点 `type` 缺失、不是字符串，或是空/纯空白字符串。 |
| `CC205` | `low` | 未知节点 `type`（不是 `text` / `file` / `link` / `group`）：**前向兼容**，按不透明节点保留并跳过类型专属检查，只报 info，不阻塞退出码；仍计入 `counts`。 |
| `CC206` | `high` | `x` 存在但不是有限数值（字符串、布尔、`null`、数组、对象、`NaN`、`Infinity` 等）。 |
| `CC207` | `high` | `y` 存在但不是有限数值。 |
| `CC208` | `high` | 缺少 `width`。 |
| `CC209` | `high` | 缺少 `height`。 |
| `CC210` | `high` | `width` 存在但不是有限数值。 |
| `CC211` | `high` | `height` 存在但不是有限数值。 |
| `CC212` | `high` | `width ≤ 0`。 |
| `CC213` | `high` | `height ≤ 0`。 |
| `CC214` | `medium` | 缺少 `x`：按 `0` 处理（宽松，仅警告）。 |
| `CC215` | `medium` | 缺少 `y`：按 `0` 处理（宽松，仅警告）。 |
| `CC216` | `medium` | `color`（节点或边）不是预设 `"1"`..`"6"`，也不是十六进制颜色。十六进制宽松接受 `#` 后 3/4/6/8 位十六进制数字（大小写均可；规范示例为 6 位 `#RRGGBB`）。 |

**节点类型专属字段**

| 规则 | 级别 | 触发条件与说明 |
| --- | --- | --- |
| `CC217` | `high` | `text` 节点缺少 `text`，或 `text` 不是字符串（空字符串 `""` 仍算字符串，允许作为占位卡片）。 |
| `CC218` | `high` | `file` 节点缺少 `file`，或 `file` 不是非空字符串（空白字符串也算无效）。 |
| `CC219` | `high` | `link` 节点缺少 `url`，或 `url` 不是非空字符串。只检查存在性与非空，不校验 URL 语法。 |
| `CC220` | `medium` | `group` 节点的 `label`（可选）存在但不是字符串；该值被忽略。 |

**边**

| 规则 | 级别 | 触发条件与说明 |
| --- | --- | --- |
| `CC301` | `high` | 边条目不是对象。 |
| `CC302` | `high` | 边 `id` 缺失、不是字符串，或是空/纯空白字符串。 |
| `CC303` | `high` | 边 `id` 与更早的边重复（消息给出首次下标）。 |
| `CC304` | `high` | `fromNode` 缺失、不是字符串，或是空/纯空白字符串。 |
| `CC305` | `high` | `toNode` 缺失、不是字符串，或是空/纯空白字符串。 |
| `CC306` | `high` | `fromNode` 指向未定义的节点（悬空引用）。 |
| `CC307` | `high` | `toNode` 指向未定义的节点（悬空引用）。 |
| `CC308` | `high` | `fromSide` 存在但不是 `top` / `right` / `bottom` / `left` 之一（大小写敏感）。 |
| `CC309` | `high` | `toSide` 存在但不是 `top` / `right` / `bottom` / `left` 之一（大小写敏感）。 |
| `CC310` | `high` | `fromEnd` 存在但不是 `none` / `arrow` 之一（大小写敏感）。 |
| `CC311` | `high` | `toEnd` 存在但不是 `none` / `arrow` 之一（大小写敏感）。 |
| `CC312` | `low` | 重复边：同一有向端点对 `(fromNode, toNode)` 已出现过（仅 info，不影响退出码；反向边 `b → a` 不算 `a → b` 的重复）。 |
| `CC313` | `low` | 自环：`fromNode == toNode`（仅 info，不影响退出码，也不使该节点被判为孤立；不进入环检测，避免与 `CC403` 重复报告）。 |

**图级质量**

| 规则 | 级别 | 触发条件与说明 |
| --- | --- | --- |
| `CC401` | `medium` | `nodes` 为合法数组（或缺失）且没有任何节点：空画布。 |
| `CC402` | `medium` | 孤立节点：**非 `group`** 节点没有任何边把它的 `id` 用作合法端点（`fromNode` 或 `toNode`）。`group` 是空间容器，成员关系由几何包含而非边表达，因此不参与孤立判定。 |
| `CC403` | `medium` | 有向环：按节点定义顺序、边出现顺序做迭代式三色 DFS，遇到回边报告一条环（如 `"a" → "b" → "c" → "a"`）；同一环经旋转归一化去重；`--no-cycles` 可关闭。 |

### 统计口径与取舍

- `counts` 固定包含 `text` / `file` / `link` / `group` 四个键（没有则为 0）；未知 `type` 按原文追加键名；缺失/非法 `type` 的条目不进入 `counts`，但仍计入 `summary.nodes`。
- `nodes` 是 `nodes` 数组条目总数，`edges` 是 `edges` 数组条目总数（都包含非法条目）；`groups = counts["group"]`；`orphans` 是 `CC402` 的条数，`orphanIds` 按节点首次定义顺序列出。
- 边只在其 `fromNode`/`toNode` 是合法非空字符串时才用于"被引用"判定与环检测；两端都存在且有效时才判定重复边/自环。
- **宽松**：缺少 `x`/`y` 仅警告并按 0 处理；未知节点 `type` 仅 info；十六进制颜色接受 3/4/6/8 位；`text` 允许空字符串；重复边与自环仅 info。
- **严格**：`width`/`height` 缺失或非正即 error；`side`/`end` 枚举大小写敏感；悬空引用、重复 id 为 error；`group.label` 类型不对为 warning。

## 与 JSON Canvas 的关系与诚实边界

- JSON Canvas 是 Obsidian 生态提出的开放画布格式（公开规范由 `obsidianmd/jsoncanvas` 维护，MIT）。canvascheck **不是** 官方校验器，未获 Obsidian、JSON Canvas 或 `obsidianmd` 的认可或背书；规则代码 `CCxxx`、级别与报告文案都是本项目自拟的，不属于该规范。
- **不打开、不启动、不渲染、不修改 Obsidian 或任何 `.canvas` 文件**：只把字节读入内存做静态分析，不写回、不格式化、不修复、不生成画布；不联网。
- **不是完整规范实现**：不校验 `subpath`、`background`、`backgroundStyle`、边的 `label` 等可选字段；不验证 URL、文件是否存在、Markdown/HTML 内容、节点重叠或越界、`group` 与子节点的几何包含、折叠状态与渲染效果。结构体检通过只说明"按本工具的规则未发现结构/连线问题"，不代表画布在 Obsidian 中显示正确或内容无误。
- **宽松点（有意）**：缺少 `x`/`y` 按 0 并仅警告；未知 `type` 只报 info 并跳过类型专属检查；十六进制颜色接受 CSS 风格的 3/4/6/8 位；`text` 允许空字符串。
- **JSON 解析边界**：Python 标准 `json` 会宽松接受 `Infinity`、`-Infinity`、`NaN` 常量（严格 JSON 不允许，也无法表达 NaN 字面量）。canvascheck 在规则层把坐标/尺寸中的非有限数值按 `CC206`/`CC207`/`CC210`/`CC211` 报为 error（退出码 1，而非解析错误 2），且输出 `--json` 使用 `allow_nan=False`，绝不输出 `NaN`/`Infinity` 常量；出现在其他字段里的这类常量按类型不符处理。
- **重复 JSON 键**不在检测范围（标准解析器保留最后一个值）；JSON Canvas 没有版本字段，本工具不做版本校验；自拟规则若与官方规范冲突，以官方规范为准。

## 上游

问题域灵感来自 2026-12-26 开源雷达 B 档条目 [`obsidianmd/obsidian-skills`](https://github.com/obsidianmd/obsidian-skills)（快照记录：MIT，★59907，开放格式 Markdown / Bases / JSON Canvas）。本项目**只借鉴"知识图谱画布的质量体检"这一问题域**，没有复制上游的代码、技能说明、模板、规范正文、资源或标识，也没有克隆或抓取上游仓库；它不是上游的替代品，也不打开 Obsidian。快照字段与许可边界详见 [upstream.md](upstream.md)。

## 许可

本项目以 **MIT** 许可发布，完整文本见 [LICENSE](LICENSE)。Copyright (c) 2026 uppercrusteve。上游 `obsidianmd/obsidian-skills` 的雷达快照许可为 MIT；由于未复制其作品，本项目不是其衍生作品。

## 原创

实现定位、43 条规则的代码/分级/措辞、宽松与严格取舍、迭代式 DFS 环检测与去重、统计口径、JSON 结构、中文文本报告、CLI、两份额外示例画布、78 个 `unittest` 测试与 CI 配置均为 canvascheck 独立设计；仓库中不含上游或 JSON Canvas 规范的原文、代码或资源。`nodes`、`fromNode`、`arrow` 等字段名属于公开格式的通用接口词汇。

## 测试与 CI

不需要 pytest，直接使用标准库：

```bash
python -m unittest discover -s tests -t . -v
```

共 **78 个测试**（4 个文件）：

| 测试文件 | 数量 | 覆盖重点 |
| --- | --- | --- |
| `tests/test_rules.py` | 35 | 合法 text/file/link/group + 边通过；缺失 x/y 警告；科学计数大坐标；全部合法颜色形式；顶层/数组结构；节点 id/type/几何/颜色/类型必填字段；边 id、悬空 from/to、side/end、重复边、自环；`Infinity`/`NaN` 常量 |
| `tests/test_cli.py` | 23 | 进程内与子进程 CLI；文件 / stdin / `-`；`--json` 结构；退出码 0/1/2；坏 JSON、空输入、空文件、超长整数字面量、缺失文件/目录、非法 UTF-8；BOM；UTF-8 管道输出；`--no-cycles`/`--cycles`；`--version`/`--help`/未知参数；`check_path`/`check_bytes` |
| `tests/test_graph.py` | 15 | 空画布；group 不算孤立；孤立节点与 `orphanIds`；悬空端点仍算引用；DFS 环告警；关闭环检测；平行边去重；多环；自环不重复计入环；1200 节点深链不触发递归上限；无环长链；未定义端点不参与成环 |
| `tests/test_catalog.py` | 5 | 43 条规则目录形状；每个登记规则均被夹具触发且 `severity`/`level` 与所在桶一致；mega 画布分桶断言；fatal 输入错误；`Report.to_dict()` 必备键与计数一致 |

CI 配置见 [.github/workflows/ci.yml](.github/workflows/ci.yml)：在 `push` 到 `main` 与 `pull_request` 时运行；`permissions: contents: read`；`concurrency` 按工作流+ref 分组并 `cancel-in-progress: true`；任务 `timeout-minutes: 10`；测试矩阵为 Python **3.10 / 3.12 / 3.13**；除单元测试外还做 CLI 冒烟（demo 退出 0、broken 退出 1、坏 JSON 退出 2）。README 顶部 CI badge 指向该工作流。**当前仅为本地交付、仓库尚未发布**，未推送代码、未调用 GitHub、未触发任何真实 CI 运行。

## 目录结构

```text
canvascheck/
├── .github/workflows/ci.yml   # CI：3.10 / 3.12 / 3.13，contents: read，timeout，concurrency
├── .gitignore
├── LICENSE                    # MIT
├── README.md                  # 本文件（做什么 / 怎么跑 / 上游 / 许可 / 原创 / 规则 / 边界）
├── upstream.md                # 上游来源、许可边界与原创声明
├── pyproject.toml             # 打包与 canvascheck 控制台脚本（运行期零依赖）
├── examples/
│   ├── demo.canvas            # 干净画布：6 节点、4 边、0 问题 -> 退出码 0
│   └── broken.canvas          # 问题画布：6 错误、6 警告、1 提示 -> 退出码 1
├── canvascheck/
│   ├── __init__.py            # 公共 API
│   ├── __main__.py            # python -m canvascheck
│   ├── model.py               # RULES 规则目录、Issue/Stats/Report
│   ├── core.py                # 校验逻辑、DFS 环检测、输入层
│   ├── report.py              # 中文文本报告
│   └── cli.py                 # 参数解析、stdout/stderr 与退出码
└── tests/
    ├── __init__.py
    ├── helpers.py             # 夹具、断言与进程内/子进程 CLI 辅助
    ├── test_rules.py
    ├── test_cli.py
    ├── test_graph.py
    └── test_catalog.py
```

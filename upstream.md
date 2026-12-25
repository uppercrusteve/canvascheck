# 上游来源记录

## 雷达快照（2026-12-26）

canvascheck 的问题域来自当日开源雷达的 B 档条目。以下字段照录自任务/雷达快照，星标数只是当日记录，不代表实时数据；本项目没有联网复核这些元数据。

| 字段 | 快照值 |
| --- | --- |
| 上游仓库 | [`obsidianmd/obsidian-skills`](https://github.com/obsidianmd/obsidian-skills) |
| 许可证（SPDX） | MIT |
| 星标数 | 59907 |
| 雷达等级 | B |
| 领域描述 | 开放格式 Markdown / Bases / JSON Canvas |

## 采用了什么，没有采用什么

- **只借鉴问题域**：知识图谱画布（JSON Canvas）在长期维护中容易出现结构失配、悬空连线、孤立卡片、重复边与有向环等质量问题，值得做一个静态、可解释的体检工具。这是通用工程思路。
- **没有复制**上游仓库的代码、技能说明（SKILL.md）、Markdown/Bases 模板、JSON Canvas 规范正文、示例画布、图片、测试、命名或标识。没有克隆、下载或抓取上游仓库来抄写实现。
- **没有复制 JSON Canvas 规范正文**：JSON Canvas 是公开的开放格式（规范维护者为 `obsidianmd/jsoncanvas`，MIT）。canvascheck 只按公开格式的通用约定检查字段名与结构（`nodes`/`edges`、`text`/`file`/`link`/`group`、`fromSide`/`fromEnd` 等），规则文案、规则阈值取舍、提示语、报告格式与全部代码均为本项目原创；本仓库不含规范原文。
- **不是替代品，也不是官方工具**：canvascheck 不打开、不渲染、不编辑 Obsidian，不安装任何插件，不执行上游的任何技能，也不代表 Obsidian、JSON Canvas 或 `obsidianmd/obsidian-skills` 的立场。未使用上游名称、商标或标识作为背书，也未暗示上游作者审阅或认可本项目。

## 许可证边界

上游项目依据 MIT 发布（以上为雷达快照元数据；本项目未分发其源码或衍生作品）。canvascheck 的原创代码、规则、测试、示例与文档由本项目以 **MIT** 许可发布，完整文本见 [LICENSE](LICENSE)。由于未复制上游作品，本项目不是上游的衍生作品；若将来需要引用上游代码或规范正文，应另行保留其许可证与归属声明。

## 原创声明

实现定位、规则分级与代码表（CC001–CC403）、宽松/严格取舍、迭代式 DFS 环检测与去重、JSON 结构、中文文本报告、CLI、示例画布、78 个 `unittest` 测试与 CI 配置均为 canvascheck 独立设计。规则中出现的字段名（如 `nodes`、`fromNode`、`arrow`）属于 JSON Canvas 这一开放格式的通用接口词汇，不来自对任何上游文档的复制。

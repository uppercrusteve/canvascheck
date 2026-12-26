"""数据模型与规则目录（规则代码、级别的单一事实来源）。"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

__version__ = "0.1.0"

# 规则目录：代码 -> (severity, 中文标题)
# severity: fatal（输入/JSON 错误，退出码 2）| high（错误）| medium（警告）| low（提示）
RULES: dict[str, tuple[str, str]] = {
    "CC001": ("fatal", "输入无法读取/解码或为空"),
    "CC002": ("fatal", "JSON 解析失败"),
    "CC101": ("high", "顶层不是 JSON 对象"),
    "CC102": ("high", "nodes 不是数组"),
    "CC103": ("high", "edges 不是数组"),
    "CC104": ("medium", "缺少 nodes 字段（按空数组处理）"),
    "CC105": ("medium", "缺少 edges 字段（按空数组处理）"),
    "CC201": ("high", "节点条目不是对象"),
    "CC202": ("high", "节点 id 缺失、为空或不是字符串"),
    "CC203": ("high", "节点 id 重复"),
    "CC204": ("high", "节点 type 缺失或不是非空字符串"),
    "CC205": ("low", "未知节点 type（前向兼容提示）"),
    "CC206": ("high", "节点 x 不是有限数值"),
    "CC207": ("high", "节点 y 不是有限数值"),
    "CC208": ("high", "节点缺少 width"),
    "CC209": ("high", "节点缺少 height"),
    "CC210": ("high", "节点 width 不是有限数值"),
    "CC211": ("high", "节点 height 不是有限数值"),
    "CC212": ("high", "节点 width 不大于 0"),
    "CC213": ("high", "节点 height 不大于 0"),
    "CC214": ("medium", "节点缺少 x（默认 0）"),
    "CC215": ("medium", "节点缺少 y（默认 0）"),
    "CC216": ("medium", "color 不是预设或十六进制颜色"),
    "CC217": ("high", "text 节点缺少字符串 text"),
    "CC218": ("high", "file 节点缺少非空字符串 file"),
    "CC219": ("high", "link 节点缺少非空字符串 url"),
    "CC220": ("medium", "group 节点 label 不是字符串"),
    "CC301": ("high", "边条目不是对象"),
    "CC302": ("high", "边 id 缺失、为空或不是字符串"),
    "CC303": ("high", "边 id 重复"),
    "CC304": ("high", "边 fromNode 缺失、为空或不是字符串"),
    "CC305": ("high", "边 toNode 缺失、为空或不是字符串"),
    "CC306": ("high", "fromNode 悬空（指向未定义节点）"),
    "CC307": ("high", "toNode 悬空（指向未定义节点）"),
    "CC308": ("high", "fromSide 非法"),
    "CC309": ("high", "toSide 非法"),
    "CC310": ("high", "fromEnd 非法"),
    "CC311": ("high", "toEnd 非法"),
    "CC312": ("low", "重复边（同向端点对已出现）"),
    "CC313": ("low", "自环（fromNode == toNode）"),
    "CC401": ("medium", "画布没有任何节点"),
    "CC402": ("medium", "孤立节点（没有任何边引用）"),
    "CC403": ("medium", "检测到有向环"),
}

# 规则 severity -> 对外分级名称
SEVERITY_LEVEL: dict[str, str] = {
    "fatal": "error",
    "high": "error",
    "medium": "warning",
    "low": "info",
}


@dataclass(frozen=True)
class Issue:
    """一条可解释的问题记录。"""

    code: str
    severity: str
    path: str
    message: str

    @property
    def level(self) -> str:
        """error / warning / info。"""
        return SEVERITY_LEVEL[self.severity]

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule": self.code,
            "severity": self.severity,
            "level": self.level,
            "path": self.path,
            "message": self.message,
        }


@dataclass
class Stats:
    """画布统计。nodes/edges 为数组条目数；counts 按 type 原文计数（含未知类型）。"""

    nodes: int = 0
    edges: int = 0
    groups: int = 0
    orphans: int = 0
    orphan_ids: list[str] = field(default_factory=list)
    counts: dict[str, int] = field(
        default_factory=lambda: {"text": 0, "file": 0, "link": 0, "group": 0}
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "nodes": self.nodes,
            "edges": self.edges,
            "groups": self.groups,
            "orphans": self.orphans,
            "orphanIds": list(self.orphan_ids),
            "counts": dict(self.counts),
        }


@dataclass
class Report:
    """一次体检的完整结果。"""

    source: str
    errors: list[Issue] = field(default_factory=list)
    warnings: list[Issue] = field(default_factory=list)
    info: list[Issue] = field(default_factory=list)
    stats: Stats = field(default_factory=Stats)
    fatal: bool = False

    @property
    def exit_code(self) -> int:
        """0=无错误/警告（允许提示）；1=存在错误或警告；2=输入/JSON 错误。"""
        if self.fatal:
            return 2
        return 1 if (self.errors or self.warnings) else 0

    @property
    def ok(self) -> bool:
        return self.exit_code == 0

    def to_dict(self) -> dict[str, Any]:
        s = self.stats
        return {
            "tool": "canvascheck",
            "version": __version__,
            "source": self.source,
            "errors": [issue.to_dict() for issue in self.errors],
            "warnings": [issue.to_dict() for issue in self.warnings],
            "info": [issue.to_dict() for issue in self.info],
            "summary": {
                "ok": self.ok,
                "exitCode": self.exit_code,
                "errors": len(self.errors),
                "warnings": len(self.warnings),
                "info": len(self.info),
                "total": len(self.errors) + len(self.warnings) + len(self.info),
                "nodes": s.nodes,
                "edges": s.edges,
                "groups": s.groups,
                "orphans": s.orphans,
                "orphanIds": list(s.orphan_ids),
                "counts": dict(s.counts),
            },
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2, allow_nan=False)

    def format_text(self) -> str:
        from .report import format_report

        return format_report(self)

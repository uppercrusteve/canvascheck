"""中文人读报告渲染（纯文本，不含 ANSI 颜色，适合重定向到文件或日志）。"""

from __future__ import annotations

from .model import Report, __version__

_BANNER = "canvascheck {version} — JSON Canvas 静态结构体检（非官方校验器，只读，不打开 Obsidian）"
_EXIT_LEGEND = (
    "退出码: 0=无错误/警告（允许提示） · 1=存在错误或警告 · 2=输入或 JSON 无法解析"
)


def format_report(report: Report) -> str:
    """把 Report 渲染为带规则代码、JSON 路径、统计与退出码的中文文本。"""
    lines: list[str] = []
    lines.append(_BANNER.format(version=__version__))
    lines.append(f"来源: {report.source}")
    lines.append("")

    if not (report.errors or report.warnings or report.info):
        lines.append("未发现任何问题。")
        lines.append("")

    for title, items in (
        ("错误", report.errors),
        ("警告", report.warnings),
        ("提示", report.info),
    ):
        if not items:
            continue
        lines.append(f"{title} ({len(items)})")
        for issue in items:
            lines.append(f"  [{issue.code}] {issue.path}")
            lines.append(f"      {issue.message}")
        lines.append("")

    s = report.stats
    counts = " / ".join(f"{name} {count}" for name, count in s.counts.items())
    lines.append(
        f"统计: 节点 {s.nodes}（{counts}） · 边 {s.edges} · 组 {s.groups} · 孤立节点 {s.orphans}"
    )

    if report.fatal:
        lines.append(f"结论: 输入错误 — 未完成体检 · 退出码 {report.exit_code}")
    else:
        verdict = "通过" if report.exit_code == 0 else "未通过"
        lines.append(
            f"结论: {verdict} — {len(report.errors)} 个错误, {len(report.warnings)} 个警告, "
            f"{len(report.info)} 个提示 · 退出码 {report.exit_code}"
        )
    lines.append(_EXIT_LEGEND)
    return "\n".join(lines)

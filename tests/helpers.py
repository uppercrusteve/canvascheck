"""测试辅助：构造画布夹具、收集规则代码、在进程内/子进程中调用 CLI。"""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from canvascheck import check_bytes, check_document, check_path, check_text  # noqa: E402
from canvascheck.cli import main  # noqa: E402
from canvascheck.model import Report  # noqa: E402


# ---------------------------------------------------------------------------
# 画布夹具
# ---------------------------------------------------------------------------


def text_node(nid: str = "t1", **over: Any) -> dict[str, Any]:
    node: dict[str, Any] = {
        "id": nid,
        "type": "text",
        "x": 0,
        "y": 0,
        "width": 200,
        "height": 100,
        "text": "hello",
    }
    node.update(over)
    return node


def file_node(nid: str = "f1", **over: Any) -> dict[str, Any]:
    node: dict[str, Any] = {
        "id": nid,
        "type": "file",
        "x": 0,
        "y": 0,
        "width": 200,
        "height": 100,
        "file": "notes/a.md",
    }
    node.update(over)
    return node


def link_node(nid: str = "l1", **over: Any) -> dict[str, Any]:
    node: dict[str, Any] = {
        "id": nid,
        "type": "link",
        "x": 0,
        "y": 0,
        "width": 200,
        "height": 100,
        "url": "https://example.com",
    }
    node.update(over)
    return node


def group_node(nid: str = "g1", **over: Any) -> dict[str, Any]:
    node: dict[str, Any] = {
        "id": nid,
        "type": "group",
        "x": -100,
        "y": -100,
        "width": 600,
        "height": 500,
        "label": "资料区",
    }
    node.update(over)
    return node


def edge(
    eid: str = "e1", src: str = "t1", dst: str = "f1", **over: Any
) -> dict[str, Any]:
    item: dict[str, Any] = {"id": eid, "fromNode": src, "toNode": dst}
    item.update(over)
    return item


def canvas(
    nodes: Iterable[Any] | None = None, edges: Iterable[Any] | None = None
) -> dict[str, Any]:
    return {
        "nodes": [] if nodes is None else list(nodes),
        "edges": [] if edges is None else list(edges),
    }


def pair(*extra_nodes: dict[str, Any]) -> dict[str, Any]:
    """两个相连的 text 节点：无孤立、无环、无警告的干净底板。"""
    return canvas(
        [text_node("a"), text_node("b"), *extra_nodes], [edge("e0", "a", "b")]
    )


# ---------------------------------------------------------------------------
# 断言辅助
# ---------------------------------------------------------------------------


def codes(report: Report) -> list[str]:
    """按 errors -> warnings -> info 的桶顺序列出规则代码。"""
    return [
        i.code
        for bucket in (report.errors, report.warnings, report.info)
        for i in bucket
    ]


def bucket_codes(report: Report, bucket: str) -> list[str]:
    return [i.code for i in getattr(report, bucket)]


def assert_clean(test, report: Report) -> None:
    test.assertEqual(report.errors, [], f"unexpected errors: {codes(report)}")
    test.assertEqual(report.warnings, [], f"unexpected warnings: {codes(report)}")
    test.assertEqual(report.exit_code, 0)
    test.assertTrue(report.ok)


# ---------------------------------------------------------------------------
# CLI 调用
# ---------------------------------------------------------------------------


def run_inproc(
    argv: list[str], stdin_bytes: bytes | None = None
) -> tuple[int, str, str]:
    """进程内运行 cli.main，捕获 stdout/stderr，可注入二进制 stdin。"""
    out, err = io.StringIO(), io.StringIO()
    old_stdin = sys.stdin
    try:
        if stdin_bytes is not None:
            sys.stdin = io.TextIOWrapper(io.BytesIO(stdin_bytes), encoding="utf-8")
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
    finally:
        sys.stdin = old_stdin
    return code, out.getvalue(), err.getvalue()


def run_proc(args: list[str], stdin_bytes: bytes | None = None) -> tuple[int, str, str]:
    """子进程运行 `python -m canvascheck`，返回 (returncode, stdout, stderr) 文本。"""
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    completed = subprocess.run(
        [sys.executable, "-m", "canvascheck", *args],
        input=stdin_bytes,
        capture_output=True,
        cwd=str(ROOT),
        env=env,
        timeout=120,
    )
    return (
        completed.returncode,
        completed.stdout.decode("utf-8"),
        completed.stderr.decode("utf-8", errors="replace"),
    )


def strict_json(text: str) -> Any:
    """按严格 JSON 解析：遇到 NaN / Infinity / -Infinity 常量直接失败。"""

    def reject(constant: str) -> Any:
        raise AssertionError(
            f"non-standard JSON constant leaked into output: {constant}"
        )

    return json.loads(text, parse_constant=reject)


def parse_stdin_json(payload: dict[str, Any], **kwargs: Any) -> Report:
    return check_text(json.dumps(payload, ensure_ascii=False), **kwargs)


__all__ = [
    "ROOT",
    "Report",
    "assert_clean",
    "bucket_codes",
    "canvas",
    "check_bytes",
    "check_document",
    "check_path",
    "check_text",
    "codes",
    "edge",
    "file_node",
    "group_node",
    "link_node",
    "pair",
    "parse_stdin_json",
    "run_inproc",
    "run_proc",
    "strict_json",
    "text_node",
]

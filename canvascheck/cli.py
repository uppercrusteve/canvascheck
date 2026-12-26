"""命令行入口：读取 .canvas 文件或 stdin，输出中文报告或 JSON，并返回退出码。"""

from __future__ import annotations

import argparse
import sys

from .core import check_bytes, check_path, input_error
from .model import Report, __version__

_EXIT_EPILOG = (
    "退出码: 0 = 无错误/警告（允许提示）; 1 = 存在错误或警告; 2 = 输入/JSON 错误"
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="canvascheck",
        description=(
            "静态体检 JSON Canvas (.canvas) 文件的结构与连线：只读、离线、零依赖，"
            "不修改画布，不打开 Obsidian，也不是官方校验器。"
        ),
        epilog=_EXIT_EPILOG,
    )
    parser.add_argument(
        "path",
        nargs="?",
        default="-",
        help=".canvas 文件路径；省略或写 - 时从 stdin 读取",
    )
    parser.add_argument(
        "--json",
        dest="as_json",
        action="store_true",
        help="输出机器可读 JSON（errors / warnings / info / summary）",
    )
    parser.add_argument(
        "--cycles",
        dest="cycles",
        action="store_true",
        default=True,
        help="启用有向环检测（默认启用；显式给出等同缺省行为）",
    )
    parser.add_argument(
        "--no-cycles",
        dest="cycles",
        action="store_false",
        help="跳过有向环检测（不产生 CC403 警告）",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"canvascheck {__version__}",
    )
    return parser


def _configure_streams() -> None:
    """被重定向时统一用 UTF-8 输出；控制台输出时仅放宽编码错误处理。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            if stream is None or not hasattr(stream, "reconfigure"):
                continue
            if not stream.isatty():
                stream.reconfigure(encoding="utf-8", errors="replace")
            else:
                stream.reconfigure(errors="replace")
        except Exception:
            # 流不可重配（例如测试里的 StringIO）时保持原样
            pass


def _read_stdin_bytes() -> bytes | None:
    stream = sys.stdin
    if stream is None:
        return b""
    try:
        buffer = getattr(stream, "buffer", None)
        if buffer is not None:
            return buffer.read()
        return stream.read().encode("utf-8")
    except (OSError, ValueError):
        return None


def _inspect(path: str | None, *, detect_cycles: bool) -> Report:
    if path in (None, "-"):
        raw = _read_stdin_bytes()
        if raw is None:
            return input_error("CC001", "无法从 stdin 读取输入", "<stdin>")
        return check_bytes(raw, source="<stdin>", detect_cycles=detect_cycles)
    return check_path(path, detect_cycles=detect_cycles)


def _write(text: str) -> None:
    sys.stdout.write(text + "\n")
    sys.stdout.flush()


def main(argv: list[str] | None = None) -> int:
    """CLI 主函数：返回 0 / 1 / 2（不直接调用 sys.exit，便于库内调用与测试）。"""
    _configure_streams()
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:  # --help / --version / 用法错误
        code = exc.code
        if code is None:
            return 0
        return code if isinstance(code, int) else 1

    report = _inspect(args.path, detect_cycles=args.cycles)

    if args.as_json:
        _write(report.to_json())
    elif report.fatal:
        issue = report.errors[0]
        sys.stderr.write(f"canvascheck: 输入错误 [{issue.code}] {issue.message}\n")
    else:
        _write(report.format_text())
    return report.exit_code


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())

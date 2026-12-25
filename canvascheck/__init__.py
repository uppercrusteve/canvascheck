"""canvascheck —— 只读的 JSON Canvas (.canvas) 静态结构与连线体检工具。

独立第三方工具：不是 Obsidian / JSON Canvas 官方校验器，
不会打开、渲染或修改任何画布，也不发送网络请求。
"""

from .core import check_bytes, check_document, check_path, check_text, input_error
from .model import RULES, Issue, Report, Stats, __version__

__all__ = [
    "__version__",
    "RULES",
    "Issue",
    "Report",
    "Stats",
    "check_bytes",
    "check_document",
    "check_path",
    "check_text",
    "input_error",
]

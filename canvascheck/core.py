"""JSON Canvas 文档的确定性静态检查（纯逻辑：不修改画布、不联网）。"""

from __future__ import annotations

import json
import math
import re
from typing import Any, Callable, Iterator

from .model import RULES, Issue, Report, Stats

KNOWN_TYPES = ("text", "file", "link", "group")
COLOR_PRESETS = ("1", "2", "3", "4", "5", "6")
SIDES = ("top", "right", "bottom", "left")
ENDS = ("none", "arrow")

# 宽松接受 CSS 风格的 3/4/6/8 位十六进制颜色（规范示例为 6 位 #RRGGBB）
_HEX_COLOR = re.compile(
    r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$"
)

_MISSING = object()
_MAX_SHOWN = 48
_BUCKETS = {"fatal": "errors", "high": "errors", "medium": "warnings", "low": "info"}

Adder = Callable[[str, str, str], None]


# ---------------------------------------------------------------------------
# 值的可读描述（只用于消息文本，绝不把原始值写入 JSON 输出）
# ---------------------------------------------------------------------------


def _q(value: str) -> str:
    """带引号、截断且转义控制字符的字符串，适合放进中文消息。"""
    shown = value if len(value) <= _MAX_SHOWN else value[:_MAX_SHOWN] + "…"
    return json.dumps(shown, ensure_ascii=False)


def _fmt_number(value: int | float) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        try:
            text = str(value)
        except ValueError:  # 超过解释器整数字符串位数上限的极端值
            return "<超大整数>"
        return text if len(text) <= _MAX_SHOWN else text[:_MAX_SHOWN] + "…"
    if math.isnan(value):
        return "NaN"
    if math.isinf(value):
        return "Infinity" if value > 0 else "-Infinity"
    return repr(value)


def _type_label(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "布尔值"
    if isinstance(value, (int, float)):
        return "数值"
    if isinstance(value, str):
        return "字符串"
    if isinstance(value, list):
        return "数组"
    if isinstance(value, dict):
        return "对象"
    return type(value).__name__


def _value_desc(value: Any) -> str:
    if value is _MISSING:
        return "缺失"
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "布尔值 " + ("true" if value else "false")
    if isinstance(value, (int, float)):
        return "数值 " + _fmt_number(value)
    if isinstance(value, str):
        if value == "":
            return "空字符串"
        if value.strip() == "":
            return "空白字符串"
        return "字符串 " + _q(value)
    if isinstance(value, list):
        return "数组"
    if isinstance(value, dict):
        return "对象"
    return type(value).__name__


def _is_finite_number(value: Any) -> bool:
    """JSON 的 number：排除 bool；整数任意精度均有限；浮点须 isfinite。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    if isinstance(value, int):
        return True
    return math.isfinite(value)


def _is_nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _valid_color(value: Any) -> bool:
    return isinstance(value, str) and (
        value in COLOR_PRESETS or bool(_HEX_COLOR.match(value))
    )


def _check_color(code: str, path: str, value: Any, add: Adder) -> None:
    if not _valid_color(value):
        add(
            code,
            path,
            f'color 无效：{_value_desc(value)}；应为预设 "1".."6" 或十六进制颜色（如 "#FF8800"）',
        )


# ---------------------------------------------------------------------------
# 主校验入口
# ---------------------------------------------------------------------------


def check_document(
    doc: Any, *, source: str = "<memory>", detect_cycles: bool = True
) -> Report:
    """校验已解析的 JSON 文档（通常为 dict），返回 Report；不修改入参。"""
    errors: list[Issue] = []
    warnings: list[Issue] = []
    info: list[Issue] = []
    stats = Stats()

    def add(code: str, path: str, message: str) -> None:
        severity = RULES[code][0]
        issue = Issue(code=code, severity=severity, path=path, message=message)
        {"errors": errors, "warnings": warnings, "info": info}[
            _BUCKETS[severity]
        ].append(issue)

    # ---- 顶层结构 ---------------------------------------------------------
    if not isinstance(doc, dict):
        add("CC101", "$", f"顶层必须是 JSON 对象（实际为 {_type_label(doc)}）")
        return Report(
            source=source, errors=errors, warnings=warnings, info=info, stats=stats
        )

    if "nodes" not in doc:
        add("CC104", "$", "缺少 nodes 字段，按空数组处理")
        nodes: list[Any] = []
        nodes_usable = True
    elif not isinstance(doc["nodes"], list):
        add(
            "CC102",
            "$.nodes",
            f"nodes 必须是数组（实际为 {_type_label(doc['nodes'])}）",
        )
        nodes = []
        nodes_usable = False
    else:
        nodes = doc["nodes"]
        nodes_usable = True

    if "edges" not in doc:
        add("CC105", "$", "缺少 edges 字段，按空数组处理")
        edges: list[Any] = []
    elif not isinstance(doc["edges"], list):
        add(
            "CC103",
            "$.edges",
            f"edges 必须是数组（实际为 {_type_label(doc['edges'])}）",
        )
        edges = []
    else:
        edges = doc["edges"]

    # ---- 节点 -------------------------------------------------------------
    counts: dict[str, int] = {name: 0 for name in KNOWN_TYPES}
    node_index: dict[str, int] = {}  # 合法且首次出现的 id -> 下标（保序）
    node_order: list[str] = []

    for i, node in enumerate(nodes):
        base = f"$.nodes[{i}]"
        if not isinstance(node, dict):
            add("CC201", base, f"节点条目必须是对象（实际为 {_type_label(node)}）")
            continue

        # id
        if "id" not in node:
            add("CC202", f"{base}.id", "节点缺少 id 字段（必须是非空字符串）")
        else:
            nid = node["id"]
            if not _is_nonempty_str(nid):
                add(
                    "CC202",
                    f"{base}.id",
                    f"节点 id 必须是非空字符串（实际为 {_value_desc(nid)}）",
                )
            elif nid in node_index:
                add(
                    "CC203",
                    f"{base}.id",
                    f"节点 id {_q(nid)} 重复（首次出现在 $.nodes[{node_index[nid]}]）",
                )
            else:
                node_index[nid] = i
                node_order.append(nid)

        # type
        ntype: str | None = None
        if "type" not in node:
            add(
                "CC204",
                f"{base}.type",
                "节点缺少 type 字段（应为 text、file、link 或 group）",
            )
        else:
            raw_type = node["type"]
            if not _is_nonempty_str(raw_type):
                add(
                    "CC204",
                    f"{base}.type",
                    f"节点 type 必须是非空字符串（实际为 {_value_desc(raw_type)}）",
                )
            else:
                ntype = raw_type
                if ntype not in KNOWN_TYPES:
                    add(
                        "CC205",
                        f"{base}.type",
                        f"未知节点类型 {_q(ntype)}：按前向兼容处理为不透明节点，仅校验通用字段",
                    )
                    counts[ntype] = counts.get(ntype, 0) + 1
                else:
                    counts[ntype] += 1

        # 坐标 x / y（缺失时宽松地按 0 处理，仅警告）
        if "x" not in node:
            add("CC214", f"{base}.x", "节点缺少 x，按 0 处理（宽松规则）")
        elif not _is_finite_number(node["x"]):
            add(
                "CC206",
                f"{base}.x",
                f"节点 x 必须是有限数值（实际为 {_value_desc(node['x'])}）",
            )
        if "y" not in node:
            add("CC215", f"{base}.y", "节点缺少 y，按 0 处理（宽松规则）")
        elif not _is_finite_number(node["y"]):
            add(
                "CC207",
                f"{base}.y",
                f"节点 y 必须是有限数值（实际为 {_value_desc(node['y'])}）",
            )

        # 尺寸 width / height（必填、有限、> 0）
        for dim, missing_code, invalid_code, nonpos_code in (
            ("width", "CC208", "CC210", "CC212"),
            ("height", "CC209", "CC211", "CC213"),
        ):
            if dim not in node:
                add(missing_code, f"{base}.{dim}", f"节点缺少必填字段 {dim}")
                continue
            value = node[dim]
            if not _is_finite_number(value):
                add(
                    invalid_code,
                    f"{base}.{dim}",
                    f"节点 {dim} 必须是有限数值（实际为 {_value_desc(value)}）",
                )
            elif value <= 0:
                add(
                    nonpos_code,
                    f"{base}.{dim}",
                    f"节点 {dim} 必须大于 0（实际为 {_fmt_number(value)}）",
                )

        # 颜色（节点）
        if "color" in node:
            _check_color("CC216", f"{base}.color", node["color"], add)

        # 类型专属字段
        if ntype == "text":
            if "text" not in node:
                add(
                    "CC217", f"{base}.text", "text 类型节点缺少 text 字段（应为字符串）"
                )
            elif not isinstance(node["text"], str):
                add(
                    "CC217",
                    f"{base}.text",
                    f"text 类型节点的 text 必须是字符串（实际为 {_value_desc(node['text'])}）",
                )
        elif ntype == "file":
            if "file" not in node:
                add(
                    "CC218",
                    f"{base}.file",
                    "file 类型节点缺少 file 字段（应为非空字符串）",
                )
            elif not _is_nonempty_str(node["file"]):
                add(
                    "CC218",
                    f"{base}.file",
                    f"file 类型节点的 file 必须是非空字符串（实际为 {_value_desc(node['file'])}）",
                )
        elif ntype == "link":
            if "url" not in node:
                add(
                    "CC219",
                    f"{base}.url",
                    "link 类型节点缺少 url 字段（应为非空字符串）",
                )
            elif not _is_nonempty_str(node["url"]):
                add(
                    "CC219",
                    f"{base}.url",
                    f"link 类型节点的 url 必须是非空字符串（实际为 {_value_desc(node['url'])}）",
                )
        elif ntype == "group":
            if "label" in node and not isinstance(node["label"], str):
                add(
                    "CC220",
                    f"{base}.label",
                    f"group 节点的 label 应为字符串（实际为 {_value_desc(node['label'])}），已忽略",
                )

    # ---- 边 ---------------------------------------------------------------
    referenced: set[str] = set()  # 被任何边的合法端点字符串引用过的 id
    adjacency: dict[str, list[str]] = {}  # 有向邻接表（仅用于环检测）
    seen_pairs: dict[tuple[str, str], int] = {}
    edge_index: dict[str, int] = {}

    for j, edge in enumerate(edges):
        base = f"$.edges[{j}]"
        if not isinstance(edge, dict):
            add("CC301", base, f"边条目必须是对象（实际为 {_type_label(edge)}）")
            continue

        # id
        eid: str | None = None
        if "id" not in edge:
            add("CC302", f"{base}.id", "边缺少 id 字段（必须是非空字符串）")
        else:
            raw_id = edge["id"]
            if not _is_nonempty_str(raw_id):
                add(
                    "CC302",
                    f"{base}.id",
                    f"边 id 必须是非空字符串（实际为 {_value_desc(raw_id)}）",
                )
            elif raw_id in edge_index:
                add(
                    "CC303",
                    f"{base}.id",
                    f"边 id {_q(raw_id)} 重复（首次出现在 $.edges[{edge_index[raw_id]}]）",
                )
            else:
                edge_index[raw_id] = j
                eid = raw_id

        # 端点
        endpoint: dict[str, str | None] = {"fromNode": None, "toNode": None}
        for key, invalid_code, dangling_code, label in (
            ("fromNode", "CC304", "CC306", "起点"),
            ("toNode", "CC305", "CC307", "终点"),
        ):
            if key not in edge:
                add(
                    invalid_code,
                    f"{base}.{key}",
                    f"边缺少 {key} 字段（{label}节点 id，非空字符串）",
                )
                continue
            raw = edge[key]
            if not _is_nonempty_str(raw):
                add(
                    invalid_code,
                    f"{base}.{key}",
                    f"边的 {key} 必须是非空字符串（实际为 {_value_desc(raw)}）",
                )
                continue
            endpoint[key] = raw
            referenced.add(raw)
            if raw not in node_index:
                add(
                    dangling_code,
                    f"{base}.{key}",
                    f"边的 {key} 指向未定义的节点 {_q(raw)}（悬空引用）",
                )

        # 连接方位与端点形状（大小写敏感）
        for key, code in (("fromSide", "CC308"), ("toSide", "CC309")):
            if key in edge and (
                not isinstance(edge[key], str) or edge[key] not in SIDES
            ):
                add(
                    code,
                    f"{base}.{key}",
                    f"边的 {key} 无效：{_value_desc(edge[key])}；必须是 top、right、bottom、left 之一",
                )
        for key, code in (("fromEnd", "CC310"), ("toEnd", "CC311")):
            if key in edge and (
                not isinstance(edge[key], str) or edge[key] not in ENDS
            ):
                add(
                    code,
                    f"{base}.{key}",
                    f"边的 {key} 无效：{_value_desc(edge[key])}；必须是 none 或 arrow",
                )

        # 颜色（边与节点同一规则）
        if "color" in edge:
            _check_color("CC216", f"{base}.color", edge["color"], add)

        src, dst = endpoint["fromNode"], endpoint["toNode"]
        if src is not None and dst is not None:
            if src == dst:
                add("CC313", base, f"自环：节点 {_q(src)} 的边指向自身（仅提示）")
            else:
                pair = (src, dst)
                if pair in seen_pairs:
                    add(
                        "CC312",
                        base,
                        f"重复边：{_q(src)} → {_q(dst)} 已出现在 $.edges[{seen_pairs[pair]}]（仅提示）",
                    )
                else:
                    seen_pairs[pair] = j
                if detect_cycles and src in node_index and dst in node_index:
                    adjacency.setdefault(src, []).append(dst)

    # ---- 图级统计与质量 ------------------------------------------------------
    stats.nodes = len(nodes)
    stats.edges = len(edges)
    stats.counts = counts
    stats.groups = counts.get("group", 0)

    if nodes_usable and not nodes:
        add("CC401", "$.nodes", "画布没有任何节点（空画布）")

    orphan_ids: list[str] = []
    for nid in node_order:
        entry = nodes[node_index[nid]]
        if entry.get("type") == "group":
            # group 是空间容器，成员关系由几何包含表达而非边，不按孤立节点告警
            continue
        if nid not in referenced:
            orphan_ids.append(nid)
            add(
                "CC402",
                f"$.nodes[{node_index[nid]}]",
                f"孤立节点 {_q(nid)}：没有任何边引用它（group 容器不参与此规则）",
            )
    stats.orphans = len(orphan_ids)
    stats.orphan_ids = orphan_ids

    if detect_cycles and adjacency:
        for cycle in _find_cycles(node_order, adjacency):
            chain = " → ".join(_q(nid) for nid in cycle)
            add("CC403", "$.edges", f"检测到有向环（{len(cycle) - 1} 个节点）：{chain}")

    return Report(
        source=source, errors=errors, warnings=warnings, info=info, stats=stats
    )


# ---------------------------------------------------------------------------
# 环检测：迭代式三色 DFS（不递归，深图也不会触发 RecursionError）
# ---------------------------------------------------------------------------


def _find_cycles(
    order: list[str], adjacency: dict[str, list[str]]
) -> Iterator[list[str]]:
    """按节点定义顺序、边出现顺序做确定性 DFS；遇到回边即报告一条环。

    自环不进入 adjacency，由 CC313（info）单独报告，不重复计入 CC403。
    同一环若因平行边被多次发现，只报告一次（按旋转归一化去重）。
    """
    position = {nid: idx for idx, nid in enumerate(order)}
    color: dict[str, int] = {}  # 0/缺省=未访问, 1=在当前路径上, 2=已完成
    reported: set[tuple[str, ...]] = set()

    for start in order:
        if color.get(start, 0) != 0 or start not in adjacency:
            continue
        color[start] = 1
        path = [start]
        stack = [iter(adjacency.get(start, ()))]
        while stack:
            try:
                nxt = next(stack[-1])
            except StopIteration:
                finished = path.pop()
                stack.pop()
                color[finished] = 2
                continue
            state = color.get(nxt, 0)
            if state == 0:
                color[nxt] = 1
                path.append(nxt)
                stack.append(iter(adjacency.get(nxt, ())))
            elif state == 1:
                ring = path[path.index(nxt) :]
                pivot = min(range(len(ring)), key=lambda k: position[ring[k]])
                key = tuple(ring[pivot:] + ring[:pivot])
                if key not in reported:
                    reported.add(key)
                    yield ring + [nxt]


# ---------------------------------------------------------------------------
# 输入层
# ---------------------------------------------------------------------------


def input_error(code: str, message: str, source: str = "<memory>") -> Report:
    """构造输入级致命错误报告（退出码 2）。code 只能是 RULES 中的 fatal 规则。"""
    severity, _title = RULES[code]
    return Report(
        source=source,
        errors=[Issue(code=code, severity=severity, path="$", message=message)],
        fatal=True,
    )


def check_text(
    text: str | None, *, source: str = "<memory>", detect_cycles: bool = True
) -> Report:
    """解析并校验 JSON 文本。空文本/非法 JSON 返回 fatal 报告（退出码 2）。"""
    if text is None or not text.strip():
        return input_error("CC001", "输入为空：没有可解析的 JSON 内容", source)
    if text.startswith("\ufeff"):
        text = text.lstrip("\ufeff")
        if not text.strip():
            return input_error("CC001", "输入为空：只有 BOM，没有 JSON 内容", source)
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as exc:
        return input_error(
            "CC002",
            f"JSON 解析失败：第 {exc.lineno} 行第 {exc.colno} 列附近（{exc.msg}）",
            source,
        )
    except RecursionError:
        return input_error("CC002", "JSON 解析失败：嵌套层级过深", source)
    except ValueError as exc:  # 例如 Python 3.11+ 对超长整数字面量的 ValueError
        return input_error("CC002", f"JSON 解析失败：{_q(str(exc))}", source)
    return check_document(doc, source=source, detect_cycles=detect_cycles)


def check_bytes(
    raw: bytes, *, source: str = "<stdin>", detect_cycles: bool = True
) -> Report:
    """按 UTF-8（容忍 BOM）解码字节后校验；解码失败返回 fatal 报告（退出码 2）。"""
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        return input_error(
            "CC001", f"输入不是有效的 UTF-8 文本（字节偏移 {exc.start}）", source
        )
    return check_text(text, source=source, detect_cycles=detect_cycles)


def check_path(path: str, *, detect_cycles: bool = True) -> Report:
    """读取本地文件并校验；读取失败返回 fatal 报告（退出码 2）。只读，不写回。"""
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError as exc:
        reason = exc.strerror or str(exc)
        return input_error(
            "CC001", f"无法读取文件 {_q(str(path))}：{reason}", str(path)
        )
    return check_bytes(raw, source=str(path), detect_cycles=detect_cycles)

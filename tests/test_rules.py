"""规则级测试：结构、节点、类型专属字段、边与颜色。"""

from __future__ import annotations

import unittest

from tests.helpers import (
    assert_clean,
    bucket_codes,
    canvas,
    check_document,
    check_text,
    codes,
    edge,
    file_node,
    group_node,
    link_node,
    strict_json,
    text_node,
)


class ValidCanvasTests(unittest.TestCase):
    def test_valid_full_canvas_with_all_node_types_passes(self):
        doc = canvas(
            nodes=[
                group_node("g1", label="阅读区", color="4"),
                text_node("t1", color="#FF8800", x=10, y=20, width=240, height=120),
                file_node("f1", color="#abc", x=300, y=20, file="papers/method.md"),
                link_node(
                    "l1",
                    color="#11223344",
                    x=600,
                    y=20,
                    url="https://jsoncanvas.org/spec/1.0/",
                ),
                text_node("t2", color="6", x=300, y=220, text="总结"),
            ],
            edges=[
                edge(
                    "e1",
                    "t1",
                    "f1",
                    fromSide="right",
                    toSide="left",
                    fromEnd="none",
                    toEnd="arrow",
                ),
                edge(
                    "e2",
                    "t1",
                    "l1",
                    fromSide="bottom",
                    toSide="left",
                    fromEnd="none",
                    toEnd="arrow",
                ),
                edge(
                    "e3",
                    "f1",
                    "t2",
                    fromSide="bottom",
                    toSide="top",
                    fromEnd="none",
                    toEnd="arrow",
                ),
                edge(
                    "e4",
                    "l1",
                    "t2",
                    fromSide="bottom",
                    toSide="top",
                    fromEnd="none",
                    toEnd="arrow",
                ),
            ],
        )
        report = check_document(doc, source="valid.canvas")
        assert_clean(self, report)
        self.assertEqual(report.info, [])
        self.assertEqual(report.stats.nodes, 5)
        self.assertEqual(report.stats.edges, 4)
        self.assertEqual(report.stats.groups, 1)
        self.assertEqual(report.stats.orphans, 0)
        self.assertEqual(
            report.stats.counts, {"text": 2, "file": 1, "link": 1, "group": 1}
        )
        # 报告不修改输入
        self.assertEqual(doc["nodes"][0]["id"], "g1")

    def test_missing_xy_is_warning_and_defaults_to_zero(self):
        a = {"id": "a", "type": "text", "width": 100, "height": 50, "text": "A"}
        b = {"id": "b", "type": "text", "width": 100, "height": 50, "text": "B"}
        report = check_document(canvas([a, b], [edge("e1", "a", "b")]))
        self.assertEqual(report.errors, [])
        self.assertEqual(
            bucket_codes(report, "warnings"), ["CC214", "CC215", "CC214", "CC215"]
        )
        self.assertEqual(report.info, [])
        self.assertEqual(report.exit_code, 1)
        self.assertIn("按 0 处理", report.warnings[0].message)
        self.assertEqual([i.severity for i in report.warnings], ["medium"] * 4)
        self.assertEqual([i.level for i in report.warnings], ["warning"] * 4)

    def test_large_and_scientific_notation_coordinates_accepted(self):
        raw = (
            '{"nodes":['
            '{"id":"a","type":"text","x":1e308,"y":-2.5e-7,"width":1E+3,"height":2.5e2,"text":"A"},'
            '{"id":"b","type":"link","x":-1e-300,"y":9.9e+150,"width":0.5,"height":1.25e1,'
            '"url":"https://example.com/a"}'
            '],"edges":[{"id":"e1","fromNode":"a","toNode":"b"}]}'
        )
        report = check_text(raw, source="sci.canvas")
        assert_clean(self, report)
        self.assertEqual(report.info, [])
        self.assertEqual(report.stats.nodes, 2)
        self.assertEqual(report.stats.orphans, 0)

    def test_every_valid_color_form_is_accepted(self):
        for color in [
            "#fff",
            "#abcd",
            "#FF8800",
            "#11223344",
            "1",
            "2",
            "3",
            "4",
            "5",
            "6",
        ]:
            with self.subTest(color=color):
                doc = canvas(
                    [text_node("a", color=color), text_node("b")], [edge("e", "a", "b")]
                )
                report = check_document(doc)
                assert_clean(self, report)
                self.assertEqual(report.info, [])

    def test_fractional_positive_dimensions_accepted(self):
        report = check_document(
            canvas(
                [text_node("a", width=0.5, height=0.25), text_node("b")],
                [edge("e", "a", "b")],
            )
        )
        assert_clean(self, report)


class StructureTests(unittest.TestCase):
    def test_top_level_must_be_object(self):
        for value in ([], "text", 3, None, True):
            with self.subTest(value=value):
                report = check_document(value)
                self.assertEqual(codes(report), ["CC101"])
                self.assertEqual(report.errors[0].severity, "high")
                self.assertEqual(report.errors[0].level, "error")
                self.assertEqual(report.errors[0].path, "$")
                self.assertEqual(report.exit_code, 1)
        for raw in ("[]", "null", '"canvas"'):
            with self.subTest(raw=raw):
                report = check_text(raw)
                self.assertEqual(bucket_codes(report, "errors"), ["CC101"])
                self.assertEqual(report.exit_code, 1)

    def test_nodes_must_be_array(self):
        for bad in ({}, "abc", 5, None):
            with self.subTest(bad=bad):
                report = check_document({"nodes": bad, "edges": []})
                self.assertEqual(bucket_codes(report, "errors"), ["CC102"])
                self.assertEqual(report.warnings, [])  # 类型错误时不再追加空画布警告
                self.assertEqual(report.exit_code, 1)
                self.assertEqual(report.stats.nodes, 0)

    def test_edges_must_be_array(self):
        report = check_document({"nodes": [group_node("g1")], "edges": {"e": 1}})
        self.assertEqual(bucket_codes(report, "errors"), ["CC103"])
        self.assertEqual(report.warnings, [])
        self.assertEqual(report.exit_code, 1)
        self.assertEqual(report.stats.edges, 0)

    def test_missing_arrays_are_treated_as_empty_with_notices(self):
        cases = [
            ({}, ["CC104", "CC105", "CC401"]),
            ({"nodes": []}, ["CC105", "CC401"]),
            ({"edges": []}, ["CC104", "CC401"]),
        ]
        for doc, expected in cases:
            with self.subTest(doc=doc):
                report = check_document(doc)
                self.assertEqual(report.errors, [])
                self.assertEqual(bucket_codes(report, "warnings"), expected)
                self.assertEqual(report.exit_code, 1)
                self.assertEqual(report.stats.nodes, 0)
                self.assertEqual(report.stats.edges, 0)


class NodeTests(unittest.TestCase):
    def test_node_entry_must_be_object(self):
        report = check_document(canvas([1, "x", None, []], []))
        self.assertEqual(
            bucket_codes(report, "errors"), ["CC201", "CC201", "CC201", "CC201"]
        )
        self.assertEqual(report.warnings, [])
        self.assertEqual(
            [i.path for i in report.errors],
            ["$.nodes[0]", "$.nodes[1]", "$.nodes[2]", "$.nodes[3]"],
        )
        self.assertEqual(report.exit_code, 1)
        self.assertEqual(report.stats.nodes, 4)

    def test_node_id_invalid_forms(self):
        base = {"type": "text", "x": 0, "y": 0, "width": 10, "height": 10, "text": "x"}
        cases = [
            dict(base),
            dict(base, id=""),
            dict(base, id="   "),
            dict(base, id=7),
            dict(base, id=None),
            dict(base, id=True),
            dict(base, id=["a"]),
        ]
        for node in cases:
            with self.subTest(node=node):
                report = check_document(canvas([node], []))
                self.assertEqual(bucket_codes(report, "errors"), ["CC202"])
                self.assertEqual(report.errors[0].path, "$.nodes[0].id")
                self.assertIn("非空字符串", report.errors[0].message)
                self.assertEqual(report.warnings, [])
                self.assertEqual(report.exit_code, 1)

    def test_duplicate_node_id_reported_at_second_occurrence(self):
        doc = canvas(
            [text_node("dup"), text_node("dup", text="second"), text_node("other")],
            [edge("e1", "dup", "other")],
        )
        report = check_document(doc)
        self.assertEqual(bucket_codes(report, "errors"), ["CC203"])
        issue = report.errors[0]
        self.assertEqual(issue.path, "$.nodes[1].id")
        self.assertIn('"dup"', issue.message)
        self.assertIn("$.nodes[0]", issue.message)
        self.assertEqual(report.warnings, [])
        self.assertEqual(report.stats.orphans, 0)
        self.assertEqual(report.exit_code, 1)

    def test_type_missing_or_not_nonempty_string(self):
        cases = [
            {"id": "a", "x": 0, "y": 0, "width": 10, "height": 10},
            text_node("a", type=""),
            text_node("a", type="   "),
            text_node("a", type=5),
            text_node("a", type=None),
            text_node("a", type=True),
        ]
        for node in cases:
            with self.subTest(type=node.get("type", "<missing>")):
                report = check_document(
                    canvas([node, text_node("b")], [edge("e1", "a", "b")])
                )
                self.assertEqual(bucket_codes(report, "errors"), ["CC204"])
                self.assertEqual(report.errors[0].path, "$.nodes[0].type")
                self.assertEqual(report.warnings, [])
                self.assertEqual(report.exit_code, 1)

    def test_unknown_type_is_info_only_and_forward_compatible(self):
        unknown = {
            "id": "u",
            "type": "embed",
            "x": 0,
            "y": 0,
            "width": 320,
            "height": 180,
        }
        report = check_document(
            canvas([text_node("a"), unknown], [edge("e1", "a", "u")])
        )
        self.assertEqual(report.errors, [])
        self.assertEqual(report.warnings, [])
        self.assertEqual(bucket_codes(report, "info"), ["CC205"])
        self.assertEqual(report.info[0].severity, "low")
        self.assertEqual(report.info[0].level, "info")
        self.assertEqual(report.info[0].path, "$.nodes[1].type")
        self.assertIn('"embed"', report.info[0].message)
        self.assertEqual(report.exit_code, 0)
        self.assertTrue(report.ok)
        self.assertEqual(report.stats.nodes, 2)
        self.assertEqual(
            report.stats.counts,
            {"text": 1, "file": 0, "link": 0, "group": 0, "embed": 1},
        )

    def test_unknown_type_still_gets_generic_checks(self):
        unknown = {"id": "u", "type": "future-widget", "x": 0, "y": 0, "height": 10}
        report = check_document(
            canvas([unknown, text_node("b")], [edge("e1", "u", "b")])
        )
        self.assertEqual(bucket_codes(report, "errors"), ["CC208"])
        self.assertEqual(bucket_codes(report, "info"), ["CC205"])
        self.assertEqual(report.exit_code, 1)

    def test_xy_must_be_finite_numbers(self):
        doc = canvas(
            [text_node("a", x="10", y=None), text_node("b", x=True, y=[1])],
            [edge("e1", "a", "b")],
        )
        report = check_document(doc)
        self.assertEqual(
            bucket_codes(report, "errors"), ["CC206", "CC207", "CC206", "CC207"]
        )
        self.assertEqual(
            [i.path for i in report.errors],
            ["$.nodes[0].x", "$.nodes[0].y", "$.nodes[1].x", "$.nodes[1].y"],
        )
        self.assertIn("布尔值 true", report.errors[2].message)
        self.assertEqual(report.warnings, [])
        self.assertEqual(report.exit_code, 1)

    def test_width_height_missing_is_error(self):
        a = {"id": "a", "type": "text", "text": "A", "x": 0, "y": 0}
        doc = canvas([a, text_node("b")], [edge("e1", "a", "b")])
        report = check_document(doc)
        self.assertEqual(bucket_codes(report, "errors"), ["CC208", "CC209"])
        self.assertEqual(
            [i.path for i in report.errors], ["$.nodes[0].width", "$.nodes[0].height"]
        )
        self.assertEqual(report.warnings, [])
        self.assertEqual(report.exit_code, 1)

    def test_width_height_wrong_type_is_error(self):
        doc = canvas(
            [
                text_node("a", width="100", height=None),
                text_node("b", width=True, height=[1]),
            ],
            [edge("e1", "a", "b")],
        )
        report = check_document(doc)
        self.assertEqual(
            bucket_codes(report, "errors"), ["CC210", "CC211", "CC210", "CC211"]
        )
        self.assertEqual(report.warnings, [])
        self.assertEqual(report.exit_code, 1)

    def test_width_height_must_be_positive(self):
        doc = canvas(
            [text_node("a", width=0, height=0), text_node("b", width=-25, height=-0.5)],
            [edge("e1", "a", "b")],
        )
        report = check_document(doc)
        self.assertEqual(
            bucket_codes(report, "errors"), ["CC212", "CC213", "CC212", "CC213"]
        )
        self.assertIn("必须大于 0", report.errors[0].message)
        self.assertIn("-25", report.errors[2].message)
        self.assertEqual(report.exit_code, 1)

    def test_infinity_and_nan_constants_are_parsed_then_rejected_as_non_finite(self):
        raw = (
            '{"nodes":['
            '{"id":"a","type":"text","text":"x","x":Infinity,"y":NaN,"width":-Infinity,"height":100},'
            '{"id":"b","type":"text","text":"y","x":0,"y":0,"width":10,"height":10}'
            '],"edges":[{"id":"e1","fromNode":"a","toNode":"b"}]}'
        )
        report = check_text(raw, source="inf.canvas")
        self.assertEqual(bucket_codes(report, "errors"), ["CC206", "CC207", "CC210"])
        self.assertIn("Infinity", report.errors[0].message)
        self.assertIn("NaN", report.errors[1].message)
        self.assertIn("-Infinity", report.errors[2].message)
        self.assertEqual(report.warnings, [])
        self.assertEqual(report.exit_code, 1)
        # 输出的 JSON 必须能被严格解析器接受，绝不泄漏 NaN/Infinity 常量
        payload = strict_json(report.to_json())
        self.assertEqual(payload["summary"]["errors"], 3)
        self.assertEqual(payload["summary"]["exitCode"], 1)

    def test_invalid_colors_warn(self):
        for color in [
            "7",
            "0",
            "red",
            "#GGGGGG",
            "FF0000",
            "#12345",
            5,
            None,
            "",
            True,
        ]:
            with self.subTest(color=color):
                doc = canvas(
                    [text_node("a", color=color), text_node("b")], [edge("e", "a", "b")]
                )
                report = check_document(doc)
                self.assertEqual(report.errors, [])
                self.assertEqual(bucket_codes(report, "warnings"), ["CC216"])
                self.assertEqual(report.warnings[0].path, "$.nodes[0].color")
                self.assertIn("预设", report.warnings[0].message)
                self.assertEqual(report.exit_code, 1)

    def test_text_node_requires_string_text(self):
        base = {"id": "a", "type": "text", "x": 0, "y": 0, "width": 10, "height": 10}
        cases = [
            dict(base),
            dict(base, text=5),
            dict(base, text=None),
            dict(base, text=["a"]),
        ]
        for node in cases:
            with self.subTest(text=node.get("text", "<missing>")):
                doc = canvas([node, text_node("b")], [edge("e1", "a", "b")])
                report = check_document(doc)
                self.assertEqual(bucket_codes(report, "errors"), ["CC217"])
                self.assertEqual(report.errors[0].path, "$.nodes[0].text")
                self.assertEqual(report.warnings, [])
                self.assertEqual(report.exit_code, 1)
        # 空字符串仍是字符串：允许作为占位卡片
        clean = check_document(
            canvas([text_node("a", text=""), text_node("b")], [edge("e1", "a", "b")])
        )
        assert_clean(self, clean)

    def test_file_node_requires_nonempty_string_file(self):
        base = {"id": "a", "type": "file", "x": 0, "y": 0, "width": 10, "height": 10}
        cases = [
            dict(base),
            dict(base, file=""),
            dict(base, file="   "),
            dict(base, file=7),
            dict(base, file=None),
        ]
        for node in cases:
            with self.subTest(file=node.get("file", "<missing>")):
                doc = canvas([node, text_node("b")], [edge("e1", "a", "b")])
                report = check_document(doc)
                self.assertEqual(bucket_codes(report, "errors"), ["CC218"])
                self.assertEqual(report.errors[0].path, "$.nodes[0].file")
                self.assertEqual(report.warnings, [])
                self.assertEqual(report.exit_code, 1)

    def test_link_node_requires_nonempty_string_url(self):
        base = {"id": "a", "type": "link", "x": 0, "y": 0, "width": 10, "height": 10}
        cases = [
            dict(base),
            dict(base, url=""),
            dict(base, url="  "),
            dict(base, url=42),
            dict(base, url=None),
        ]
        for node in cases:
            with self.subTest(url=node.get("url", "<missing>")):
                doc = canvas([node, text_node("b")], [edge("e1", "a", "b")])
                report = check_document(doc)
                self.assertEqual(bucket_codes(report, "errors"), ["CC219"])
                self.assertEqual(report.errors[0].path, "$.nodes[0].url")
                self.assertEqual(report.warnings, [])
                self.assertEqual(report.exit_code, 1)

    def test_group_label_is_optional_but_must_be_string(self):
        no_label = group_node("g1")
        no_label.pop("label")
        assert_clean(self, check_document(canvas([no_label], [])))
        assert_clean(
            self, check_document(canvas([group_node("g1", label="阅读区")], []))
        )
        assert_clean(self, check_document(canvas([group_node("g1", label="")], [])))
        for bad in (5, None, True, ["x"]):
            with self.subTest(label=bad):
                report = check_document(canvas([group_node("g1", label=bad)], []))
                self.assertEqual(report.errors, [])
                self.assertEqual(bucket_codes(report, "warnings"), ["CC220"])
                self.assertEqual(report.warnings[0].path, "$.nodes[0].label")
                self.assertEqual(report.exit_code, 1)


class EdgeFieldTests(unittest.TestCase):
    def test_edge_entry_must_be_object(self):
        report = check_document(canvas([group_node("g1")], [None, "e", 3]))
        self.assertEqual(bucket_codes(report, "errors"), ["CC301", "CC301", "CC301"])
        self.assertEqual(
            [i.path for i in report.errors], ["$.edges[0]", "$.edges[1]", "$.edges[2]"]
        )
        self.assertEqual(report.warnings, [])
        self.assertEqual(report.exit_code, 1)

    def test_edge_id_invalid_forms(self):
        nodes = [group_node("g1"), text_node("t1")]
        cases = [
            {"fromNode": "g1", "toNode": "t1"},
            {"id": "", "fromNode": "g1", "toNode": "t1"},
            {"id": "   ", "fromNode": "g1", "toNode": "t1"},
            {"id": 5, "fromNode": "g1", "toNode": "t1"},
            {"id": None, "fromNode": "g1", "toNode": "t1"},
            {"id": True, "fromNode": "g1", "toNode": "t1"},
        ]
        for item in cases:
            with self.subTest(edge=item):
                report = check_document(canvas(nodes, [item]))
                self.assertEqual(bucket_codes(report, "errors"), ["CC302"])
                self.assertEqual(report.errors[0].path, "$.edges[0].id")
                self.assertEqual(report.warnings, [])
                self.assertEqual(report.exit_code, 1)

    def test_duplicate_edge_id(self):
        doc = canvas(
            [group_node("g1"), text_node("t1"), text_node("t2")],
            [edge("e1", "g1", "t1"), edge("e1", "t1", "t2")],
        )
        report = check_document(doc)
        self.assertEqual(bucket_codes(report, "errors"), ["CC303"])
        self.assertEqual(report.errors[0].path, "$.edges[1].id")
        self.assertIn("$.edges[0]", report.errors[0].message)
        self.assertEqual(report.warnings, [])
        self.assertEqual(report.info, [])
        self.assertEqual(report.exit_code, 1)

    def test_edge_endpoints_missing_or_not_nonempty_string(self):
        nodes = [group_node("g1"), text_node("t1")]
        edges = [
            {"id": "e1", "toNode": "t1"},
            {"id": "e2", "fromNode": "t1"},
            {"id": "e3", "fromNode": 7, "toNode": "g1"},
            {"id": "e4", "fromNode": "g1", "toNode": "  "},
        ]
        report = check_document(canvas(nodes, edges))
        self.assertEqual(
            bucket_codes(report, "errors"), ["CC304", "CC305", "CC304", "CC305"]
        )
        self.assertEqual(
            [i.path for i in report.errors],
            [
                "$.edges[0].fromNode",
                "$.edges[1].toNode",
                "$.edges[2].fromNode",
                "$.edges[3].toNode",
            ],
        )
        # 端点字段本身无效时，不应再误报悬空引用
        self.assertNotIn("CC306", codes(report))
        self.assertNotIn("CC307", codes(report))
        self.assertEqual(report.warnings, [])
        self.assertEqual(report.exit_code, 1)

    def test_dangling_fromnode_and_tonode_are_high_errors(self):
        doc = canvas(
            [text_node("a"), text_node("b")],
            [edge("e1", "a", "ghost"), edge("e2", "phantom", "b")],
        )
        report = check_document(doc)
        self.assertEqual(bucket_codes(report, "errors"), ["CC307", "CC306"])
        self.assertEqual(report.errors[0].path, "$.edges[0].toNode")
        self.assertIn('"ghost"', report.errors[0].message)
        self.assertEqual(report.errors[1].path, "$.edges[1].fromNode")
        self.assertIn('"phantom"', report.errors[1].message)
        self.assertEqual([i.severity for i in report.errors], ["high", "high"])
        self.assertEqual(report.warnings, [])
        self.assertEqual(report.exit_code, 1)

    def test_invalid_side_and_end_values(self):
        bad = edge(
            "e1",
            "a",
            "b",
            fromSide="middle",
            toSide="TOP",
            fromEnd="diamond",
            toEnd=1,
        )
        report = check_document(canvas([text_node("a"), text_node("b")], [bad]))
        self.assertEqual(
            bucket_codes(report, "errors"), ["CC308", "CC309", "CC310", "CC311"]
        )
        self.assertEqual(
            [i.path for i in report.errors],
            [
                "$.edges[0].fromSide",
                "$.edges[0].toSide",
                "$.edges[0].fromEnd",
                "$.edges[0].toEnd",
            ],
        )
        self.assertEqual(report.warnings, [])
        self.assertEqual(report.info, [])
        self.assertEqual(report.exit_code, 1)
        for key, code in (("fromSide", "CC308"), ("toSide", "CC309")):
            with self.subTest(key=key):
                rep = check_document(
                    canvas(
                        [text_node("a"), text_node("b")],
                        [edge("e1", "a", "b", **{key: None})],
                    )
                )
                self.assertEqual(bucket_codes(rep, "errors"), [code])
        for key, code in (("fromEnd", "CC310"), ("toEnd", "CC311")):
            with self.subTest(key=key):
                rep = check_document(
                    canvas(
                        [text_node("a"), text_node("b")],
                        [edge("e1", "a", "b", **{key: "ARROW"})],
                    )
                )
                self.assertEqual(bucket_codes(rep, "errors"), [code])

    def test_edge_color_uses_same_rule_as_node_color(self):
        good = canvas(
            [text_node("a"), text_node("b")], [edge("e1", "a", "b", color="#00FF00")]
        )
        assert_clean(self, check_document(good))
        bad = canvas(
            [text_node("a"), text_node("b")], [edge("e1", "a", "b", color="7")]
        )
        report = check_document(bad)
        self.assertEqual(report.errors, [])
        self.assertEqual(bucket_codes(report, "warnings"), ["CC216"])
        self.assertEqual(report.warnings[0].path, "$.edges[0].color")
        self.assertEqual(report.exit_code, 1)

    def test_duplicate_edges_are_info_only_and_do_not_fail(self):
        doc = canvas(
            [text_node("a"), text_node("b")],
            [edge("e1", "a", "b"), edge("e2", "a", "b")],
        )
        report = check_document(doc)
        self.assertEqual(report.errors, [])
        self.assertEqual(report.warnings, [])
        self.assertEqual(bucket_codes(report, "info"), ["CC312"])
        self.assertEqual(report.info[0].severity, "low")
        self.assertEqual(report.info[0].path, "$.edges[1]")
        self.assertIn("$.edges[0]", report.info[0].message)
        self.assertEqual(report.exit_code, 0)
        self.assertTrue(report.ok)

        triples = check_document(
            canvas(
                [text_node("a"), text_node("b")],
                [edge("e1", "a", "b"), edge("e2", "a", "b"), edge("e3", "a", "b")],
            )
        )
        self.assertEqual(bucket_codes(triples, "info"), ["CC312", "CC312"])
        self.assertEqual(triples.exit_code, 0)

    def test_reverse_edges_are_not_duplicate_info(self):
        doc = canvas(
            [text_node("a"), text_node("b")],
            [edge("e1", "a", "b"), edge("e2", "b", "a")],
        )
        report = check_document(doc)
        self.assertEqual(report.errors, [])
        self.assertEqual(bucket_codes(report, "warnings"), ["CC403"])
        self.assertEqual(report.info, [])
        self.assertEqual(report.exit_code, 1)

    def test_self_loop_is_info_only_not_orphan_not_cycle(self):
        doc = canvas([text_node("a")], [edge("e1", "a", "a")])
        report = check_document(doc)
        self.assertEqual(report.errors, [])
        self.assertEqual(report.warnings, [])
        self.assertEqual(bucket_codes(report, "info"), ["CC313"])
        self.assertEqual(report.info[0].severity, "low")
        self.assertEqual(report.info[0].path, "$.edges[0]")
        self.assertIn("自环", report.info[0].message)
        self.assertIn('"a"', report.info[0].message)
        self.assertNotIn("CC403", codes(report))
        self.assertEqual(report.stats.orphans, 0)
        self.assertEqual(report.exit_code, 0)
        self.assertTrue(report.ok)


if __name__ == "__main__":
    unittest.main()

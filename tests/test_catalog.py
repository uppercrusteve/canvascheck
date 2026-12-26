"""规则目录一致性：每个登记规则都能被夹具触发、级别与报告桶一致。"""

from __future__ import annotations

import re
import unittest

from tests.helpers import (
    bucket_codes,
    canvas,
    check_document,
    check_text,
    codes,
    edge,
    group_node,
)


def mega_canvas() -> dict:
    """一份故意触发全部非结构类规则的画布。"""
    nodes = [
        1,  # CC201
        {},  # CC202/CC204/CC214/CC215/CC208/CC209
        {
            "id": "",
            "type": "text",
            "text": "x",
            "x": 0,
            "y": 0,
            "width": 10,
            "height": 10,
        },  # CC202
        {
            "id": "dup",
            "type": "text",
            "text": "x",
            "x": 0,
            "y": 0,
            "width": 10,
            "height": 10,
        },
        {
            "id": "dup",
            "type": "bogus",
            "x": 0,
            "y": 0,
            "width": 10,
            "height": 10,
        },  # CC203, CC205
        {
            "id": "geom",
            "type": "text",
            "text": 5,
            "x": "left",
            "y": None,
            "width": -1,
            "height": "tall",
        },
        # ^ CC206, CC207, CC212, CC211, CC217
        {
            "id": "badnum",
            "type": "group",
            "label": 7,
            "x": 0,
            "y": 0,
            "width": "wide",
            "height": True,
        },
        # ^ CC210, CC211, CC220
        {
            "id": "file1",
            "type": "file",
            "file": "",
            "x": 0,
            "y": 0,
            "width": 10,
            "height": 10,
        },  # CC218
        {
            "id": "link1",
            "type": "link",
            "url": 5,
            "x": 0,
            "y": 0,
            "width": 10,
            "height": 10,
        },  # CC219
        {
            "id": "grp",
            "type": "group",
            "label": "ok",
            "x": 0,
            "y": 0,
            "width": 10,
            "height": 10,
            "color": "red",
        },  # CC216
        {
            "id": "neg",
            "type": "text",
            "text": "n",
            "x": 0,
            "y": 0,
            "width": 0,
            "height": -3,
        },
        # ^ CC212, CC213 (+ CC402)
        {
            "id": "lonely",
            "type": "text",
            "text": "alone",
            "x": 0,
            "y": 0,
            "width": 10,
            "height": 10,
        },
        # ^ CC402
    ]
    edges = [
        "oops",  # CC301
        {"fromNode": "dup", "toNode": "dup"},  # CC302 + CC313
        {"id": "e-dup", "fromNode": "dup", "toNode": "link1"},
        {"id": "e-dup", "fromNode": "dup", "toNode": "file1"},  # CC303
        {"id": "e-bad-from", "toNode": "dup"},  # CC304
        {"id": "e-bad-to", "fromNode": "dup"},  # CC305
        {"id": "e-dang-from", "fromNode": "ghost", "toNode": "dup"},  # CC306
        {"id": "e-dang-to", "fromNode": "dup", "toNode": "wraith"},  # CC307
        {
            "id": "e-side",
            "fromNode": "dup",
            "toNode": "link1",
            "fromSide": "middle",
            "toSide": "TOP",
        },
        # ^ CC308, CC309 (+ CC312)
        {
            "id": "e-end",
            "fromNode": "dup",
            "toNode": "file1",
            "fromEnd": "diamond",
            "toEnd": 5,
        },
        # ^ CC310, CC311 (+ CC312)
        {"id": "e-loop", "fromNode": "geom", "toNode": "geom"},  # CC313
        {"id": "e-return", "fromNode": "link1", "toNode": "dup"},  # CC403
    ]
    return canvas(nodes, edges)


class RuleCatalogTests(unittest.TestCase):
    def test_rule_catalog_shape_and_severity_vocabulary(self):
        from canvascheck import RULES

        self.assertGreaterEqual(len(RULES), 40)
        allowed = {"fatal", "high", "medium", "low"}
        for code, value in RULES.items():
            with self.subTest(code=code):
                self.assertRegex(code, r"^CC\d{3}$")
                self.assertEqual(len(value), 2)
                severity, title = value
                self.assertIn(severity, allowed)
                self.assertIsInstance(title, str)
                self.assertTrue(title.strip())

    def test_every_registered_rule_is_reachable_and_has_consistent_severity(self):
        from canvascheck.model import RULES

        reports = [
            check_document(mega_canvas(), source="mega"),
            check_document([], source="top"),
            check_document({"nodes": {}, "edges": []}, source="nodes"),
            check_document({"nodes": [group_node("g")], "edges": {}}, source="edges"),
            check_document({}, source="missing"),
            check_text("", source="empty"),
            check_text("{bad", source="badjson"),
        ]
        seen: set[str] = set()
        for report in reports:
            for bucket in (report.errors, report.warnings, report.info):
                for issue in bucket:
                    expected_severity, _title = RULES[issue.code]
                    self.assertEqual(issue.severity, expected_severity, msg=issue.code)
                    self.assertEqual(
                        issue.level,
                        {
                            "fatal": "error",
                            "high": "error",
                            "medium": "warning",
                            "low": "info",
                        }[expected_severity],
                    )
                    seen.add(issue.code)
        self.assertEqual(sorted(set(RULES) - seen), [], "未触发任何夹具的规则代码")
        self.assertEqual(sorted(seen - set(RULES)), [], "出现了未登记的规则代码")

    def test_mega_canvas_bucket_membership(self):
        report = check_document(mega_canvas(), source="mega")
        errors = set(bucket_codes(report, "errors"))
        warnings = set(bucket_codes(report, "warnings"))
        info = set(bucket_codes(report, "info"))
        self.assertEqual(
            errors,
            {
                "CC201",
                "CC202",
                "CC203",
                "CC204",
                "CC206",
                "CC207",
                "CC208",
                "CC209",
                "CC210",
                "CC211",
                "CC212",
                "CC213",
                "CC217",
                "CC218",
                "CC219",
                "CC301",
                "CC302",
                "CC303",
                "CC304",
                "CC305",
                "CC306",
                "CC307",
                "CC308",
                "CC309",
                "CC310",
                "CC311",
            },
        )
        self.assertEqual(
            warnings, {"CC214", "CC215", "CC216", "CC220", "CC402", "CC403"}
        )
        self.assertEqual(info, {"CC205", "CC312", "CC313"})
        self.assertEqual(report.exit_code, 1)
        self.assertTrue(all(i.severity == "high" for i in report.errors))
        self.assertTrue(all(i.severity == "medium" for i in report.warnings))
        self.assertTrue(all(i.severity == "low" for i in report.info))

    def test_fatal_input_errors_are_exit_2_and_flagged_fatal(self):
        for report, code in ((check_text(""), "CC001"), (check_text("{bad"), "CC002")):
            with self.subTest(code=code):
                self.assertTrue(report.fatal)
                self.assertEqual(report.exit_code, 2)
                self.assertFalse(report.ok)
                self.assertEqual([i.code for i in report.errors], [code])
                self.assertEqual(report.errors[0].severity, "fatal")
                self.assertEqual(report.warnings, [])
                self.assertEqual(report.info, [])
                payload = report.to_dict()
                self.assertEqual(payload["summary"]["exitCode"], 2)
                self.assertIn("summary", payload)
                self.assertIn("errors", payload)

    def test_report_dict_has_required_top_level_keys(self):
        report = check_document(mega_canvas(), source="mega")
        payload = report.to_dict()
        for key in (
            "tool",
            "version",
            "source",
            "errors",
            "warnings",
            "info",
            "summary",
        ):
            self.assertIn(key, payload)
        self.assertEqual(payload["source"], "mega")
        for key in (
            "ok",
            "exitCode",
            "errors",
            "warnings",
            "info",
            "nodes",
            "edges",
            "groups",
            "orphans",
            "counts",
        ):
            self.assertIn(key, payload["summary"])
        self.assertEqual(payload["summary"]["errors"], len(payload["errors"]))
        self.assertEqual(payload["summary"]["warnings"], len(payload["warnings"]))
        self.assertEqual(payload["summary"]["info"], len(payload["info"]))
        # 缺失/非法 type 的条目无法按类型计数，因此 counts 之和不超过节点条目数
        self.assertLessEqual(
            sum(payload["summary"]["counts"].values()), payload["summary"]["nodes"]
        )
        self.assertRegex(report.format_text(), r"结论: 未通过")
        self.assertRegex(report.to_json(), re.compile(r'"exitCode": 1'))


if __name__ == "__main__":
    unittest.main()

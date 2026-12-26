"""图级规则测试：空画布、孤立节点、有向环（DFS）、统计口径。"""

from __future__ import annotations

import unittest

from tests.helpers import (
    assert_clean,
    bucket_codes,
    canvas,
    check_document,
    codes,
    edge,
    group_node,
    text_node,
)


class OrphanAndEmptyTests(unittest.TestCase):
    def test_empty_canvas_warns_and_has_zero_counts(self):
        report = check_document({"nodes": [], "edges": []})
        self.assertEqual(report.errors, [])
        self.assertEqual(bucket_codes(report, "warnings"), ["CC401"])
        self.assertEqual(report.warnings[0].path, "$.nodes")
        self.assertIn("没有任何节点", report.warnings[0].message)
        self.assertEqual(report.info, [])
        self.assertEqual(report.exit_code, 1)
        self.assertEqual(report.stats.nodes, 0)
        self.assertEqual(report.stats.edges, 0)
        self.assertEqual(report.stats.groups, 0)
        self.assertEqual(report.stats.orphans, 0)
        self.assertEqual(report.stats.orphan_ids, [])
        self.assertEqual(
            report.stats.counts, {"text": 0, "file": 0, "link": 0, "group": 0}
        )

    def test_group_nodes_are_containers_not_orphans(self):
        report = check_document(canvas([group_node("g1"), group_node("g2")], []))
        assert_clean(self, report)
        self.assertEqual(report.info, [])
        self.assertEqual(report.stats.nodes, 2)
        self.assertEqual(report.stats.groups, 2)
        self.assertEqual(report.stats.orphans, 0)
        self.assertEqual(report.stats.orphan_ids, [])

    def test_isolated_nodes_warn_and_are_counted(self):
        doc = canvas(
            nodes=[
                text_node("a"),
                text_node("b"),
                text_node("c"),
                group_node("zone"),
                {"id": "u", "type": "embed", "x": 0, "y": 0, "width": 10, "height": 10},
            ],
            edges=[edge("e1", "a", "b")],
        )
        report = check_document(doc)
        self.assertEqual(report.errors, [])
        self.assertEqual(bucket_codes(report, "warnings"), ["CC402", "CC402"])
        self.assertEqual(bucket_codes(report, "info"), ["CC205"])
        self.assertEqual(
            [i.path for i in report.warnings], ["$.nodes[2]", "$.nodes[4]"]
        )
        self.assertIn('"c"', report.warnings[0].message)
        self.assertIn('"u"', report.warnings[1].message)
        self.assertEqual(report.stats.orphans, 2)
        self.assertEqual(report.stats.orphan_ids, ["c", "u"])
        self.assertEqual(report.stats.groups, 1)
        self.assertEqual(report.exit_code, 1)

    def test_group_connected_by_edge_is_also_fine(self):
        doc = canvas([text_node("a"), group_node("g1")], [edge("e1", "a", "g1")])
        report = check_document(doc)
        assert_clean(self, report)
        self.assertEqual(report.stats.orphans, 0)

    def test_self_loop_reference_prevents_orphan(self):
        doc = canvas([text_node("solo")], [edge("e1", "solo", "solo")])
        report = check_document(doc)
        self.assertEqual(report.errors, [])
        self.assertEqual(report.warnings, [])
        self.assertEqual(bucket_codes(report, "info"), ["CC313"])
        self.assertEqual(report.stats.orphans, 0)

    def test_node_without_valid_id_is_not_reported_as_orphan(self):
        broken = {"type": "text", "text": "x", "x": 0, "y": 0, "width": 1, "height": 1}
        report = check_document(canvas([broken, group_node("g")], []))
        self.assertEqual(bucket_codes(report, "errors"), ["CC202"])
        self.assertEqual(report.warnings, [])
        self.assertEqual(report.stats.orphans, 0)

    def test_dangling_endpoint_still_marks_defined_side_as_referenced(self):
        doc = canvas([text_node("a"), text_node("b")], [edge("e1", "a", "ghost")])
        report = check_document(doc)
        self.assertEqual(bucket_codes(report, "errors"), ["CC307"])
        self.assertEqual(bucket_codes(report, "warnings"), ["CC402"])
        self.assertEqual(report.stats.orphan_ids, ["b"])


class CycleTests(unittest.TestCase):
    def test_cycle_detected_by_dfs_as_warning(self):
        doc = canvas(
            [text_node("a"), text_node("b"), text_node("c"), text_node("d")],
            [
                edge("e1", "a", "b"),
                edge("e2", "b", "c"),
                edge("e3", "c", "a"),
                edge("e4", "d", "a"),
            ],
        )
        report = check_document(doc)
        self.assertEqual(report.errors, [])
        self.assertEqual(bucket_codes(report, "warnings"), ["CC403"])
        issue = report.warnings[0]
        self.assertEqual(issue.severity, "medium")
        self.assertEqual(issue.level, "warning")
        self.assertEqual(issue.path, "$.edges")
        self.assertIn("有向环", issue.message)
        self.assertIn("（3 个节点）", issue.message)
        self.assertIn('"a" → "b" → "c" → "a"', issue.message)
        self.assertEqual(report.info, [])
        self.assertEqual(report.stats.orphans, 0)
        self.assertEqual(report.exit_code, 1)

    def test_cycle_detection_can_be_disabled(self):
        doc = canvas(
            [text_node("a"), text_node("b"), text_node("c"), text_node("d")],
            [
                edge("e1", "a", "b"),
                edge("e2", "b", "c"),
                edge("e3", "c", "a"),
                edge("e4", "d", "a"),
            ],
        )
        report = check_document(doc, detect_cycles=False)
        assert_clean(self, report)
        self.assertEqual(report.info, [])

    def test_cycle_report_is_deduplicated_across_parallel_edges(self):
        doc = canvas(
            [text_node("a"), text_node("b")],
            [edge("e1", "a", "b"), edge("e2", "a", "b"), edge("e3", "b", "a")],
        )
        report = check_document(doc)
        self.assertEqual(report.errors, [])
        self.assertEqual(bucket_codes(report, "warnings"), ["CC403"])
        self.assertEqual(bucket_codes(report, "info"), ["CC312"])
        self.assertIn('"a" → "b" → "a"', report.warnings[0].message)
        self.assertEqual(report.exit_code, 1)

    def test_multiple_distinct_cycles_are_reported(self):
        doc = canvas(
            [text_node("a"), text_node("b"), text_node("c")],
            [
                edge("e1", "a", "b"),
                edge("e2", "b", "a"),
                edge("e3", "b", "c"),
                edge("e4", "c", "b"),
            ],
        )
        report = check_document(doc)
        self.assertEqual(report.errors, [])
        self.assertEqual(bucket_codes(report, "warnings"), ["CC403", "CC403"])
        messages = [i.message for i in report.warnings]
        self.assertTrue(any('"a" → "b" → "a"' in m for m in messages), messages)
        self.assertTrue(any('"b" → "c" → "b"' in m for m in messages), messages)
        self.assertEqual(report.info, [])
        self.assertEqual(report.exit_code, 1)

    def test_self_loop_is_not_reported_as_cycle_warning(self):
        doc = canvas(
            [text_node("a"), text_node("b")],
            [edge("e1", "a", "b"), edge("e2", "b", "b")],
        )
        report = check_document(doc)
        self.assertEqual(report.errors, [])
        self.assertEqual(report.warnings, [])
        self.assertEqual(bucket_codes(report, "info"), ["CC313"])
        self.assertEqual(report.exit_code, 0)

    def test_deep_chain_cycle_does_not_hit_recursion_limit(self):
        size = 1200
        nodes = [text_node(f"n{i}", x=i) for i in range(size)]
        edges = [edge(f"e{i}", f"n{i}", f"n{i + 1}") for i in range(size - 1)]
        edges.append(edge("e-close", f"n{size - 1}", "n0"))
        doc = canvas(nodes, edges)
        report = check_document(doc)
        self.assertEqual(report.errors, [])
        self.assertEqual(bucket_codes(report, "warnings"), ["CC403"])
        self.assertIn(f"（{size} 个节点）", report.warnings[0].message)
        self.assertTrue(report.warnings[0].message.endswith('"n0"'))
        self.assertEqual(report.stats.orphans, 0)
        self.assertEqual(report.exit_code, 1)

    def test_long_acyclic_chain_has_no_warning(self):
        size = 900
        nodes = [text_node(f"n{i}", x=i) for i in range(size)]
        edges = [edge(f"e{i}", f"n{i}", f"n{i + 1}") for i in range(size - 1)]
        report = check_document(canvas(nodes, edges))
        assert_clean(self, report)
        self.assertEqual(codes(report), [])

    def test_edges_touching_undefined_nodes_do_not_create_cycles(self):
        doc = canvas(
            [text_node("a"), text_node("b")],
            [edge("e1", "a", "ghost"), edge("e2", "ghost", "b"), edge("e3", "a", "b")],
        )
        report = check_document(doc)
        self.assertEqual(bucket_codes(report, "errors"), ["CC307", "CC306"])
        self.assertEqual(report.warnings, [])
        self.assertEqual(report.info, [])


if __name__ == "__main__":
    unittest.main()

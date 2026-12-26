"""CLI 与输入层测试：文件/stdin、--json、退出码 0/1/2、BOM、Infinity、参数。"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.helpers import (
    ROOT,
    check_bytes,
    check_document,
    check_path,
    check_text,
    run_inproc,
    run_proc,
    strict_json,
    text_node,
)

DEMO = ROOT / "examples" / "demo.canvas"
BROKEN = ROOT / "examples" / "broken.canvas"


class ExampleCliTests(unittest.TestCase):
    def test_demo_example_exits_0_in_text_mode(self):
        code, out, err = run_proc(["examples/demo.canvas"])
        self.assertEqual(code, 0, msg=err)
        self.assertEqual(err, "")
        self.assertIn("canvascheck 0.1.0", out)
        self.assertIn("来源: examples/demo.canvas", out)
        self.assertIn("未发现任何问题。", out)
        self.assertIn(
            "统计: 节点 6（text 2 / file 1 / link 1 / group 2） · 边 4 · 组 2 · 孤立节点 0",
            out,
        )
        self.assertIn("结论: 通过 — 0 个错误, 0 个警告, 0 个提示 · 退出码 0", out)
        self.assertIn("非官方校验器", out)

    def test_demo_example_json_exits_0_with_stable_shape(self):
        code, out, err = run_proc(["examples/demo.canvas", "--json"])
        self.assertEqual(code, 0, msg=err)
        self.assertEqual(err, "")
        payload = strict_json(out)
        self.assertEqual(payload["tool"], "canvascheck")
        self.assertEqual(payload["version"], "0.1.0")
        self.assertEqual(payload["source"], "examples/demo.canvas")
        self.assertEqual(payload["errors"], [])
        self.assertEqual(payload["warnings"], [])
        self.assertEqual(payload["info"], [])
        summary = payload["summary"]
        self.assertEqual(summary["ok"], True)
        self.assertEqual(summary["exitCode"], 0)
        self.assertEqual(summary["errors"], 0)
        self.assertEqual(summary["warnings"], 0)
        self.assertEqual(summary["info"], 0)
        self.assertEqual(summary["total"], 0)
        self.assertEqual(summary["nodes"], 6)
        self.assertEqual(summary["edges"], 4)
        self.assertEqual(summary["groups"], 2)
        self.assertEqual(summary["orphans"], 0)
        self.assertEqual(summary["orphanIds"], [])
        self.assertEqual(
            summary["counts"], {"text": 2, "file": 1, "link": 1, "group": 2}
        )

    def test_broken_example_exits_1_with_all_three_levels(self):
        code, out, err = run_proc(["examples/broken.canvas"])
        self.assertEqual(code, 1, msg=err)
        self.assertEqual(err, "")
        self.assertIn("错误 (6)", out)
        self.assertIn("警告 (6)", out)
        self.assertIn("提示 (1)", out)
        self.assertIn("[CC203] $.nodes[2].id", out)
        self.assertIn("[CC403] $.edges", out)
        self.assertIn("[CC313] $.edges[4]", out)
        self.assertIn("结论: 未通过 — 6 个错误, 6 个警告, 1 个提示 · 退出码 1", out)
        self.assertIn(
            "统计: 节点 8（text 5 / file 1 / link 1 / group 1） · 边 6 · 组 1 · 孤立节点 2",
            out,
        )

    def test_broken_example_json_matches_text_counts(self):
        code, out, err = run_proc(["examples/broken.canvas", "--json"])
        self.assertEqual(code, 1, msg=err)
        payload = strict_json(out)
        self.assertEqual(
            [i["rule"] for i in payload["errors"]],
            ["CC203", "CC213", "CC307", "CC303", "CC308", "CC311"],
        )
        self.assertEqual(
            [i["rule"] for i in payload["warnings"]],
            ["CC216", "CC214", "CC215", "CC402", "CC402", "CC403"],
        )
        self.assertEqual([i["rule"] for i in payload["info"]], ["CC313"])
        first = payload["errors"][0]
        self.assertEqual(
            sorted(first.keys()), ["level", "message", "path", "rule", "severity"]
        )
        self.assertEqual(first["severity"], "high")
        self.assertEqual(first["level"], "error")
        self.assertEqual(first["path"], "$.nodes[2].id")
        self.assertIsInstance(first["message"], str)
        self.assertEqual(payload["warnings"][0]["severity"], "medium")
        self.assertEqual(payload["warnings"][0]["level"], "warning")
        self.assertEqual(payload["info"][0]["severity"], "low")
        self.assertEqual(payload["info"][0]["level"], "info")
        s = payload["summary"]
        self.assertEqual(s["ok"], False)
        self.assertEqual(s["exitCode"], 1)
        self.assertEqual(s["errors"], len(payload["errors"]))
        self.assertEqual(s["warnings"], len(payload["warnings"]))
        self.assertEqual(s["info"], len(payload["info"]))
        self.assertEqual(s["total"], 13)
        self.assertEqual(s["nodes"], 8)
        self.assertEqual(s["edges"], 6)
        self.assertEqual(s["groups"], 1)
        self.assertEqual(s["orphans"], 2)
        self.assertEqual(s["orphanIds"], ["negative", "lonely"])
        self.assertEqual(s["counts"], {"text": 5, "file": 1, "link": 1, "group": 1})


class StdinAndJsonTests(unittest.TestCase):
    def test_stdin_is_default_and_dash_is_explicit(self):
        payload = DEMO.read_bytes()
        for args in ([], ["-"], ["--json"], ["--json", "-"]):
            with self.subTest(args=args):
                code, out, err = run_proc(args, stdin_bytes=payload)
                self.assertEqual(code, 0, msg=err)
                if "--json" in args:
                    data = strict_json(out)
                    self.assertEqual(data["source"], "<stdin>")
                    self.assertEqual(data["summary"]["exitCode"], 0)
                    self.assertEqual(data["summary"]["nodes"], 6)
                else:
                    self.assertIn("来源: <stdin>", out)
                    self.assertIn("结论: 通过", out)

    def test_stdin_with_issues_exits_1_via_json(self):
        node = {
            "id": "a",
            "type": "text",
            "x": 0,
            "y": 0,
            "width": 10,
            "height": 10,
            "text": "x",
        }
        broken = {"nodes": [node], "edges": []}
        code, out, err = run_proc(
            ["--json"], stdin_bytes=json.dumps(broken).encode("utf-8")
        )
        self.assertEqual(code, 1, msg=err)
        data = strict_json(out)
        self.assertEqual([i["rule"] for i in data["warnings"]], ["CC402"])
        self.assertEqual(data["errors"], [])
        self.assertEqual(data["summary"]["orphans"], 1)
        self.assertEqual(data["summary"]["exitCode"], 1)

    def test_structural_error_is_exit_1_not_2(self):
        code, out, err = run_proc(["--json"], stdin_bytes=b"[]")
        self.assertEqual(code, 1, msg=err)
        data = strict_json(out)
        self.assertEqual([i["rule"] for i in data["errors"]], ["CC101"])
        self.assertEqual(data["errors"][0]["severity"], "high")
        self.assertEqual(data["summary"]["exitCode"], 1)
        self.assertEqual(data["summary"]["ok"], False)
        code2, out2, _ = run_proc([], stdin_bytes=b"[]")
        self.assertEqual(code2, 1)
        self.assertIn("[CC101] $", out2)

    def test_infinity_constant_from_stdin_exits_1_and_output_stays_strict_json(self):
        raw = (
            b'{"nodes":[{"id":"a","type":"text","text":"x","x":Infinity,"y":NaN,'
            b'"width":-Infinity,"height":100},{"id":"b","type":"text","text":"y",'
            b'"x":0,"y":0,"width":10,"height":10}],"edges":[{"id":"e","fromNode":"a","toNode":"b"}]}'
        )
        code, out, err = run_proc(["--json"], stdin_bytes=raw)
        self.assertEqual(code, 1, msg=err)
        data = strict_json(out)
        self.assertEqual(
            [i["rule"] for i in data["errors"]], ["CC206", "CC207", "CC210"]
        )
        self.assertEqual(data["summary"]["exitCode"], 1)
        self.assertEqual(data["summary"]["warnings"], 0)
        code_txt, out_txt, err_txt = run_proc([], stdin_bytes=raw)
        self.assertEqual(code_txt, 1, msg=err_txt)
        self.assertIn("[CC206] $.nodes[0].x", out_txt)
        self.assertIn("错误 (3)", out_txt)

    def test_no_cycles_flag_toggles_cc403(self):
        doc = {
            "nodes": [
                {
                    "id": "a",
                    "type": "text",
                    "x": 0,
                    "y": 0,
                    "width": 10,
                    "height": 10,
                    "text": "a",
                },
                {
                    "id": "b",
                    "type": "text",
                    "x": 0,
                    "y": 0,
                    "width": 10,
                    "height": 10,
                    "text": "b",
                },
                {
                    "id": "c",
                    "type": "text",
                    "x": 0,
                    "y": 0,
                    "width": 10,
                    "height": 10,
                    "text": "c",
                },
            ],
            "edges": [
                {"id": "e1", "fromNode": "a", "toNode": "b"},
                {"id": "e2", "fromNode": "b", "toNode": "c"},
                {"id": "e3", "fromNode": "c", "toNode": "a"},
            ],
        }
        raw = json.dumps(doc).encode("utf-8")
        code, out, err = run_proc(["--json"], stdin_bytes=raw)
        self.assertEqual(code, 1, msg=err)
        self.assertEqual([i["rule"] for i in strict_json(out)["warnings"]], ["CC403"])
        code, out, err = run_proc(["--json", "--no-cycles"], stdin_bytes=raw)
        self.assertEqual(code, 0, msg=err)
        data = strict_json(out)
        self.assertEqual(data["warnings"], [])
        self.assertTrue(data["summary"]["ok"])
        code, out, err = run_proc(["--json", "--cycles"], stdin_bytes=raw)
        self.assertEqual(code, 1, msg=err)
        self.assertEqual([i["rule"] for i in strict_json(out)["warnings"]], ["CC403"])


class InputErrorTests(unittest.TestCase):
    def test_invalid_json_exits_2_in_text_mode(self):
        code, out, err = run_proc([], stdin_bytes=b"{ not json")
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("输入错误 [CC002]", err)
        self.assertIn("JSON 解析失败", err)

    def test_invalid_json_exits_2_in_json_mode(self):
        code, out, err = run_proc(["--json"], stdin_bytes=b'{"nodes": [}')
        self.assertEqual(code, 2)
        payload = strict_json(out)
        self.assertEqual([i["rule"] for i in payload["errors"]], ["CC002"])
        self.assertEqual(payload["errors"][0]["severity"], "fatal")
        self.assertEqual(payload["errors"][0]["level"], "error")
        self.assertEqual(payload["errors"][0]["path"], "$")
        self.assertEqual(payload["warnings"], [])
        self.assertEqual(payload["info"], [])
        s = payload["summary"]
        self.assertEqual(s["exitCode"], 2)
        self.assertEqual(s["ok"], False)
        self.assertEqual(s["errors"], 1)
        self.assertEqual(s["nodes"], 0)

    def test_empty_and_whitespace_input_exit_2(self):
        for raw in (b"", b"   \n\t\r\n", b"\xef\xbb\xbf  \n"):
            with self.subTest(raw=raw):
                code, out, err = run_proc([], stdin_bytes=raw)
                self.assertEqual(code, 2)
                self.assertEqual(out, "")
                self.assertIn("CC001", err)
                self.assertIn("输入为空", err)
        code, out, _ = run_proc(["--json"], stdin_bytes=b"   ")
        self.assertEqual(code, 2)
        payload = strict_json(out)
        self.assertEqual(payload["errors"][0]["rule"], "CC001")
        self.assertEqual(payload["summary"]["exitCode"], 2)

    def test_missing_file_and_directory_exit_2(self):
        code, out, err = run_proc(["definitely-missing-canvascheck-file.canvas"])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("输入错误 [CC001]", err)
        self.assertIn("无法读取文件", err)
        code, out, _ = run_proc(
            ["--json", "definitely-missing-canvascheck-file.canvas"]
        )
        self.assertEqual(code, 2)
        payload = strict_json(out)
        self.assertEqual(payload["errors"][0]["rule"], "CC001")
        self.assertEqual(payload["errors"][0]["severity"], "fatal")
        self.assertEqual(payload["summary"]["exitCode"], 2)
        code_dir, _out_dir, err_dir = run_proc(["."])
        self.assertEqual(code_dir, 2)
        self.assertIn("CC001", err_dir)

    def test_invalid_utf8_exits_2(self):
        raw = b'{"nodes": [], "edges": [], "note": "\xff\xfe"}'
        code, out, err = run_proc([], stdin_bytes=raw)
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("CC001", err)
        self.assertIn("UTF-8", err)
        code, out, _ = run_proc(["--json"], stdin_bytes=raw)
        self.assertEqual(code, 2)
        self.assertEqual(strict_json(out)["errors"][0]["rule"], "CC001")

    def test_absurd_integer_literal_never_crashes(self):
        raw = '{"nodes": [], "edges": [], "n": ' + "9" * 5000 + "}"
        report = check_text(raw)
        if report.fatal:
            # 启用整数字符串位数上限的解释器（3.11+，或打了安全补丁的 3.10）抛 ValueError：
            # 必须归类为 JSON 错误（退出码 2）而不是崩溃
            self.assertTrue(report.fatal)
            self.assertEqual(report.exit_code, 2)
            self.assertEqual([i.code for i in report.errors], ["CC002"])
        else:
            # 未启用该上限的解释器：整数可解析，文档结构合法，只剩空画布警告
            self.assertFalse(report.fatal)
            self.assertEqual(report.exit_code, 1)
            self.assertEqual([i.code for i in report.warnings], ["CC401"])
        # 直接调用库 API 传入极端大整数：消息格式化也不能崩溃
        huge = check_document(
            {"nodes": [text_node("a", width=-(10**5000))], "edges": []}
        )
        self.assertEqual([i.code for i in huge.errors], ["CC212"])
        self.assertIn("<超大整数>", huge.errors[0].message)
        self.assertEqual([i.code for i in huge.warnings], ["CC402"])

    def test_empty_file_on_disk_exits_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "empty.canvas"
            target.write_bytes(b"")
            code, out, err = run_proc([str(target)])
            self.assertEqual(code, 2)
            self.assertEqual(out, "")
            self.assertIn("CC001", err)
            self.assertIn("输入为空", err)
            code, out, err = run_proc(["--json", str(target)])
            self.assertEqual(code, 2)
            payload = strict_json(out)
            self.assertEqual(payload["errors"][0]["rule"], "CC001")
            self.assertEqual(payload["summary"]["exitCode"], 2)
            self.assertEqual(payload["source"], str(target))

    def test_file_with_bom_is_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "带 BOM.canvas"
            target.write_bytes(b"\xef\xbb\xbf" + DEMO.read_bytes())
            code, out, err = run_proc([str(target), "--json"])
            self.assertEqual(code, 0, msg=err)
            data = strict_json(out)
            self.assertEqual(data["source"], str(target))
            self.assertEqual(data["summary"]["exitCode"], 0)
            self.assertEqual(data["summary"]["nodes"], 6)

    def test_piped_output_is_utf8_even_without_env_overrides(self):
        env = dict(os.environ)
        env.pop("PYTHONUTF8", None)
        env.pop("PYTHONIOENCODING", None)
        env.pop("PYTHONLEGACYWINDOWSSTDIO", None)
        completed = subprocess.run(
            [sys.executable, "-m", "canvascheck", "examples/demo.canvas"],
            capture_output=True,
            cwd=str(ROOT),
            env=env,
            timeout=120,
        )
        self.assertEqual(completed.returncode, 0, msg=completed.stderr)
        text = completed.stdout.decode("utf-8")
        self.assertIn("静态结构体检", text)
        self.assertIn("结论: 通过", text)


class ArgumentTests(unittest.TestCase):
    def test_version_and_help(self):
        code, out, err = run_proc(["--version"])
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "canvascheck 0.1.0")
        self.assertEqual(err, "")
        code, out, err = run_proc(["--help"])
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertIn("canvascheck", out)
        self.assertIn("--json", out)
        self.assertIn("--no-cycles", out)
        self.assertIn("退出码", out)

    def test_unknown_option_exits_2(self):
        code, out, err = run_proc(["--bogus"])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("--bogus", err)

    def test_main_returns_codes_without_raising_in_process(self):
        self.assertEqual(run_inproc(["--version"]), (0, "canvascheck 0.1.0\n", ""))
        code, out, err = run_inproc(["--help"])
        self.assertEqual(code, 0)
        self.assertIn("退出码", out)
        self.assertEqual(err, "")
        code, out, err = run_inproc(["--bogus"])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("--bogus", err)

    def test_main_in_process_with_injected_stdin(self):
        code, out, err = run_inproc(["--json"], stdin_bytes=DEMO.read_bytes())
        self.assertEqual(code, 0, msg=err)
        data = strict_json(out)
        self.assertEqual(data["source"], "<stdin>")
        self.assertEqual(data["warnings"], [])
        code, out, err = run_inproc([], stdin_bytes=b"{bad")
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("CC002", err)

    def test_library_check_path_and_check_bytes(self):
        report = check_path(str(DEMO))
        self.assertEqual(report.exit_code, 0)
        self.assertEqual(report.source, str(DEMO))
        self.assertEqual(report.to_dict()["summary"]["nodes"], 6)
        missing = check_path("definitely-missing-canvascheck-file.canvas")
        self.assertTrue(missing.fatal)
        self.assertEqual(missing.exit_code, 2)
        self.assertEqual(missing.errors[0].code, "CC001")
        bad = check_bytes(b"\xff\xfe")
        self.assertTrue(bad.fatal)
        self.assertEqual(bad.exit_code, 2)
        self.assertEqual(bad.errors[0].code, "CC001")


if __name__ == "__main__":
    unittest.main()

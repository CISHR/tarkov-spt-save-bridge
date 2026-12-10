# -*- coding: utf-8 -*-
"""诊断报告的回归测试：包含关键配置、不含敏感字段、日志截断。"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from 超级地狱传 import diagnostics  # noqa: E402
from 超级地狱传.config import Config  # noqa: E402


class DiagnosticsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = os.path.join(self.tmp.name, "profiles")
        os.makedirs(self.dir)
        with open(os.path.join(self.dir, "abc.json"), "w", encoding="utf-8") as f:
            json.dump({"info": {"id": "abc", "nickname": "Tester"},
                       "characters": {"pmc": {}}}, f)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_report_contains_config_and_dir_status(self) -> None:
        cfg = Config(role="client", host_profile_dir=self.dir,
                     listen_port="64542", server_ip="10.0.0.2", server_port="64542")
        text = diagnostics.build_report(cfg, ["line-one"])
        self.assertIn("64542", text)
        self.assertIn("10.0.0.2", text)
        self.assertIn("识别存档 1 份", text)
        self.assertIn("line-one", text)

    def test_report_trims_long_logs(self) -> None:
        cfg = Config()
        logs = [f"log-{i}" for i in range(200)]
        text = diagnostics.build_report(cfg, logs, max_log_lines=10)
        self.assertIn("log-199", text)
        self.assertNotIn("log-100", text)

    def test_report_has_no_connect_code_fields(self) -> None:
        cfg = Config()
        text = diagnostics.build_report(cfg, [])
        self.assertNotIn("connect_code", text)
        self.assertNotIn("auth_enabled", text)

    def test_save_report(self) -> None:
        path = os.path.join(self.tmp.name, "nested", "report.txt")
        returned = diagnostics.save_report(path, "hello")
        self.assertEqual(returned, path)
        with open(path, "r", encoding="utf-8") as f:
            self.assertEqual(f.read(), "hello")


if __name__ == "__main__":
    unittest.main()

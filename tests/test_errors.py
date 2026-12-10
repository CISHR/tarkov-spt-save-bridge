# -*- coding: utf-8 -*-
"""错误提示与版本提示的回归测试：确认提示可操作、不漏版本信息。"""
from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from 超级地狱传.ui.friendly import friendly_error  # noqa: E402


class FriendlyErrorTest(unittest.TestCase):
    def test_protocol_header_noise_is_actionable(self) -> None:
        # 用户实测：填 127.0.0.1 连到别的端口会报“协议头长度异常”。
        # 旧版落到“操作未成功：协议头长度异常”，对小白无意义。
        for raw in ("协议头长度异常", "网络错误：协议头不是对象"):
            text = friendly_error(raw)
            self.assertIn("不是本程序", text)
            self.assertIn("地址或端口", text)

    def test_not_this_app_message(self) -> None:
        text = friendly_error("对面不是本程序（地址或端口可能填错）")
        self.assertIn("不是本程序", text)
        self.assertNotIn("操作未成功：", text)

    def test_loopback_hint(self) -> None:
        text = friendly_error("127.0.0.1")
        self.assertIn("隧道地址", text)
        self.assertIn("127.0.0.1", text)

    def test_version_detail_keeps_both_numbers(self) -> None:
        text = friendly_error("两端程序版本不一致：本机 1.0.0，对方 0.2.1；请使用同一版本的超级地狱传")
        self.assertIn("1.0.0", text)
        self.assertIn("0.2.1", text)

    def test_generic_version_still_hints_same_version(self) -> None:
        text = friendly_error("两端程序版本不一致，请使用同一版本")
        self.assertIn("同一版本", text)

    def test_empty_message_has_fallback(self) -> None:
        self.assertIn("操作未成功", friendly_error(""))


if __name__ == "__main__":
    unittest.main()

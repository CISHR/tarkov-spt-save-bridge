# -*- coding: utf-8 -*-
"""英文构建的文案层测试。"""

from __future__ import annotations

import unittest

from 超级地狱传 import i18n


class I18nTest(unittest.TestCase):
    def setUp(self) -> None:
        self.old_lang = i18n.BUILD_LANG
        i18n.BUILD_LANG = "en"

    def tearDown(self) -> None:
        i18n.BUILD_LANG = self.old_lang

    def test_common_ui_text_is_english(self) -> None:
        self.assertEqual(i18n.tr("未开始接收"), "Not receiving")
        self.assertEqual(i18n.tr("开始接收"), "Receiving")
        self.assertEqual(i18n.tr("连接码："), "Connection code: ")

    def test_dynamic_message_has_no_chinese(self) -> None:
        text = i18n.tr("端口 64542 无法监听：拒绝访问")
        self.assertNotRegex(text, r"[\u4e00-\u9fff]")
        self.assertIn("64542", text)

    def test_windows_path_is_not_translated(self) -> None:
        path = r"D:\LRK\Desktop\存档同步工具\SPT\SPT.Server.exe"
        text = i18n.tr(f"已启动服务器：{path}")
        self.assertIn(path, text)
        self.assertIn("Server started", text)

    def test_wrap_up_hints_are_english(self) -> None:
        self.assertNotRegex(
            i18n.tr("所有已登记队友都已拉取，回传将在 30 秒后自动停止；还有队友要拉请抓紧。"),
            r"[\u4e00-\u9fff]")
        self.assertNotRegex(
            i18n.tr("已进入散场回传模式，请通知所有队友拉取；全部拉取后 30 秒自动停止"),
            r"[\u4e00-\u9fff]")

    def test_tunnel_hint_is_english(self) -> None:
        self.assertEqual(i18n.tr("本地端口："), "Local port: ")
        self.assertNotRegex(
            i18n.tr("队友要连你：先开隧道，把隧道地址告诉他"), r"[\u4e00-\u9fff]")

    def test_conflict_primary_text_is_english(self) -> None:
        self.assertEqual(i18n.tr("未覆盖 · 需处理"), "Not overwritten · action needed")

    def test_error_hints_are_english(self) -> None:
        self.assertNotRegex(i18n.tr("对面不是本程序（地址或端口可能填错）"), r"[\u4e00-\u9fff]")
        self.assertNotRegex(
            i18n.tr("连到的不是本程序——多半是地址或端口填错，或连到了 127.0.0.1 / 别的软件。请填写主机告知的隧道地址与端口。"),
            r"[\u4e00-\u9fff]")
        self.assertNotRegex(
            i18n.tr("这是你自己电脑的地址。请改填主机发给你的隧道地址，而不是 127.0.0.1。"),
            r"[\u4e00-\u9fff]")

    def test_exact_translation_does_not_touch_user_text(self) -> None:
        self.assertEqual(i18n.tr_exact("存档"), "存档")
        self.assertEqual(i18n.tr_exact("玩家："), "Player: ")


if __name__ == "__main__":
    unittest.main()

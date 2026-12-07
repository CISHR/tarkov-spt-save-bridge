# -*- coding: utf-8 -*-
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from 超级地狱传.ui.connection import parse_connection_text  # noqa: E402


class ConnectionTextTest(unittest.TestCase):
    def test_standard_text(self) -> None:
        info = parse_connection_text(
            "连接地址：\n  203.0.113.10:64542\n连接码：123456"
        )
        self.assertIsNotNone(info)
        self.assertEqual((info.host, info.port, info.code), ("203.0.113.10", "64542", "123456"))

    def test_path_before_address_does_not_win(self) -> None:
        info = parse_connection_text(
            r"D:\Games\EFT v4.1\SPT_Runtime\SPT.Server.exe"
            "\n连接地址：\n  203.0.113.10:64542\n连接码：123456"
        )
        self.assertIsNotNone(info)
        self.assertEqual(info.host, "203.0.113.10")
        self.assertEqual(info.port, "64542")

    def test_executable_name_does_not_win(self) -> None:
        info = parse_connection_text(
            "SPT.Server.exe\n连接地址：203.0.113.10:64542"
        )
        self.assertIsNotNone(info)
        self.assertEqual(info.host, "203.0.113.10")

    def test_path_only_is_not_an_address(self) -> None:
        self.assertIsNone(
            parse_connection_text(r"D:\Games\EFT v4.1\SPT_Runtime\SPT.Server.exe")
        )

    def test_localhost(self) -> None:
        info = parse_connection_text("localhost:64542")
        self.assertIsNotNone(info)
        self.assertEqual((info.host, info.port), ("localhost", "64542"))

    def test_bracketed_ipv6(self) -> None:
        info = parse_connection_text("连接地址：[2001:db8::1]:64542\n连接码：123456")
        self.assertIsNotNone(info)
        self.assertEqual((info.host, info.port), ("2001:db8::1", "64542"))

    def test_domain_with_port(self) -> None:
        info = parse_connection_text("连接地址：play.example.com:64542")
        self.assertIsNotNone(info)
        self.assertEqual((info.host, info.port), ("play.example.com", "64542"))

    def test_invalid_ipv4_is_ignored(self) -> None:
        self.assertIsNone(parse_connection_text("连接地址：999.999.999.999:64542"))

    def test_default_port_when_missing(self) -> None:
        info = parse_connection_text("连接地址：203.0.113.10")
        self.assertIsNotNone(info)
        self.assertEqual(info.port, "64542")


if __name__ == "__main__":
    unittest.main()

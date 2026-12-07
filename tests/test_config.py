# -*- coding: utf-8 -*-
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from 超级地狱传.config import load_config  # noqa: E402


class ConfigAuthTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self._tmp.name, "config.ini")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write(self, text: str) -> None:
        with open(self.path, "w", encoding="utf-8") as f:
            f.write(text)

    def test_missing_file_defaults_to_auth_off(self) -> None:
        cfg = load_config(self.path)
        self.assertFalse(cfg.auth_enabled)
        self.assertFalse(cfg.client_auth_enabled)

    def test_missing_security_keys_default_to_auth_off(self) -> None:
        self.write("[app]\nrole = host\n\n[host]\nlisten_port = 64542\n")
        cfg = load_config(self.path)
        self.assertFalse(cfg.auth_enabled)
        self.assertFalse(cfg.client_auth_enabled)

    def test_explicit_auth_on_is_preserved(self) -> None:
        self.write(
            "[security]\nconnect_code = 123456\nauth_enabled = 1\n\n"
            "[client]\nuse_connect_code = 1\n"
        )
        cfg = load_config(self.path)
        self.assertTrue(cfg.auth_enabled)
        self.assertTrue(cfg.client_auth_enabled)


if __name__ == "__main__":
    unittest.main()

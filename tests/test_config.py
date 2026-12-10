# -*- coding: utf-8 -*-
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from 超级地狱传.config import Config, is_ephemeral_path, load_config, save_config  # noqa: E402


class ConfigTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self._tmp.name, "config.ini")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write(self, text: str) -> None:
        with open(self.path, "w", encoding="utf-8") as f:
            f.write(text)

    def test_missing_file_defaults(self) -> None:
        cfg = load_config(self.path)
        self.assertFalse(hasattr(cfg, "connect_code"))
        self.assertFalse(hasattr(cfg, "auth_enabled"))

    def test_legacy_security_keys_are_ignored(self) -> None:
        self.write(
            "[app]\nrole = host\n\n[host]\nlisten_port = 64542\n\n"
            "[security]\nconnect_code = 123456\nauth_enabled = 1\n\n"
            "[client]\nuse_connect_code = 1\n"
        )
        cfg = load_config(self.path)
        self.assertFalse(hasattr(cfg, "connect_code"))
        self.assertFalse(hasattr(cfg, "auth_enabled"))
        self.assertEqual(cfg.listen_port, "64542")

    def test_temp_client_profile_dir_is_ignored(self) -> None:
        temp_profile = os.path.join(self._tmp.name, "super-hell-ui-test", "client")
        self.write(f"[client]\nprofile_dir = {temp_profile}\n")
        cfg = load_config(self.path)
        self.assertEqual(cfg.client_profile_dir, "")
        self.assertTrue(cfg.client_profile_dir_ignored)

    def test_normal_client_profile_dir_is_preserved(self) -> None:
        normal = r"D:\Games\EFT\SPT_Runtime\user\profiles"
        self.write(f"[client]\nprofile_dir = {normal}\n")
        cfg = load_config(self.path)
        self.assertEqual(cfg.client_profile_dir, normal)

    def test_save_does_not_persist_temp_profile_dir(self) -> None:
        cfg = Config(client_profile_dir=os.path.join(self._tmp.name, "client"))
        save_config(cfg, self.path)
        self.assertEqual(load_config(self.path).client_profile_dir, "")

    def test_fika_defaults_flag_round_trip(self) -> None:
        cfg = Config(fika_defaults_applied=True, listen_port="40000")
        save_config(cfg, self.path)
        loaded = load_config(self.path)
        self.assertTrue(loaded.fika_defaults_applied)
        self.assertEqual(loaded.listen_port, "40000")

    def test_save_clears_deprecated_fields(self) -> None:
        self.write(
            "[host]\nadvertise_host = 203.0.113.10\nadvertise_port = 40000\n\n"
            "[client]\nuse_connect_code = 1\n\n"
            "[security]\nconnect_code = 123456\nauth_enabled = 1\n"
        )
        cfg = load_config(self.path)
        save_config(cfg, self.path)
        with open(self.path, "r", encoding="utf-8") as f:
            text = f.read()
        self.assertNotIn("advertise_host", text)
        self.assertNotIn("advertise_port", text)
        self.assertNotIn("connect_code", text)
        self.assertNotIn("auth_enabled", text)
        self.assertNotIn("use_connect_code", text)

    def test_save_removes_legacy_server_section(self) -> None:
        self.write(
            "[server]\nprofile_dir = D:\\Old\\profiles\npassword = old\n\n"
            "[app]\nrole = host\n"
        )
        cfg = load_config(self.path)
        self.assertEqual(cfg.host_profile_dir, "D:\\Old\\profiles")
        save_config(cfg, self.path)
        with open(self.path, "r", encoding="utf-8") as f:
            text = f.read()
        self.assertNotIn("[server]", text)
        self.assertNotIn("password", text)

    def test_is_ephemeral_path(self) -> None:
        self.assertTrue(is_ephemeral_path(os.path.join(self._tmp.name, "client")))
        self.assertFalse(is_ephemeral_path(r"D:\Games\EFT\SPT_Runtime\user\profiles"))


if __name__ == "__main__":
    unittest.main()

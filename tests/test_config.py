# -*- coding: utf-8 -*-
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from 超级地狱传.config import Config, is_ephemeral_path, load_config, save_config  # noqa: E402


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
        cfg = Config(
            advertise_host="203.0.113.10",
            advertise_port="40000",
            connect_code="123456",
            auth_enabled=True,
            client_auth_enabled=True,
        )
        save_config(cfg, self.path)
        loaded = load_config(self.path)
        self.assertEqual(loaded.advertise_host, "")
        self.assertEqual(loaded.advertise_port, "")
        self.assertEqual(loaded.connect_code, "")
        self.assertFalse(loaded.auth_enabled)
        self.assertFalse(loaded.client_auth_enabled)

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

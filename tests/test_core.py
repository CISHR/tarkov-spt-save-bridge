# -*- coding: utf-8 -*-
"""核心传输测试：不启动 GUI，只用回环地址验证协议与落盘。"""

from __future__ import annotations

import json
import os
import socket
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from 超级地狱传.protocol import ProtocolError, recv_frame  # noqa: E402
from 超级地狱传.profiles import migrate_legacy_snapshots  # noqa: E402
from 超级地狱传.transfer import (  # noqa: E402
    MODE_RECEIVE,
    MODE_SERVE,
    TransferServer,
    download,
    ping,
    upload,
)

PID = "68af12c34d5e6f7a8b9c0d1e"
CODE = "123456"


def profile_doc(nickname: str = "Tester", marker: str = "") -> dict:
    return {
        "info": {"id": PID, "aid": 1000, "nickname": nickname},
        "characters": {"pmc": {"marker": marker}},
    }


class TransferTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="super-hell-test-")
        self.host_dir = os.path.join(self.tmp, "host")
        self.client_dir = os.path.join(self.tmp, "client")
        os.makedirs(self.host_dir)
        os.makedirs(self.client_dir)
        self.client_file = os.path.join(self.client_dir, PID + ".json")
        self.host_file = os.path.join(self.host_dir, PID + ".json")
        self.servers: list[TransferServer] = []
        # 真机可能正开着 SPT 服务器；测试只验证协议，不依赖本机进程状态。
        self._proc_patch = patch("超级地狱传.winproc.server_running", return_value=None)
        self._proc_patch.start()

    def tearDown(self) -> None:
        self._proc_patch.stop()
        for server in self.servers:
            server.stop()
        # Windows 上服务线程可能还持有文件句柄，清理失败不影响断言
        import shutil

        shutil.rmtree(self.tmp, ignore_errors=True)

    def start(self, mode: str, code: str = CODE, ask_download=None) -> TransferServer:
        server = TransferServer(
            get_profile_dir=lambda: self.host_dir,
            get_code=lambda: code,
            get_mode=lambda: mode,
            log=lambda level, text: None,
            ask_download=ask_download,
        )
        server.start(0, "127.0.0.1")
        self.servers.append(server)
        return server

    def write_json(self, path: str, doc: dict) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False)

    def read_json(self, path: str) -> dict:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def test_control_frame_with_body_rejected(self) -> None:
        left, right = socket.socketpair()
        try:
            header = b'{"type":"x"}'
            left.sendall(struct.pack(">II", len(header), 1) + header + b"x")
            with self.assertRaises(ProtocolError):
                recv_frame(right)
        finally:
            left.close()
            right.close()

    def test_restart_after_stop(self) -> None:
        server = self.start(MODE_RECEIVE)
        server.stop()
        server.start(0, "127.0.0.1")
        self.assertTrue(server.running)
        self.assertTrue(ping("127.0.0.1", server.port, CODE).ok)

    def test_ipv6_loopback(self) -> None:
        server = TransferServer(
            get_profile_dir=lambda: self.host_dir,
            get_code=lambda: CODE,
            get_mode=lambda: MODE_RECEIVE,
            log=lambda level, text: None,
        )
        try:
            server.start(0, "::1")
        except OSError as exc:
            self.skipTest(f"IPv6 loopback unavailable: {exc}")
        self.servers.append(server)
        result = ping("::1", server.port, CODE, timeout=2)
        self.assertTrue(result.ok, result.message)

    def test_repeated_restart_keeps_accepting(self) -> None:
        server = self.start(MODE_RECEIVE)
        for _ in range(5):
            server.stop()
            server.start(0, "127.0.0.1")
            result = ping("127.0.0.1", server.port, CODE, timeout=2)
            self.assertTrue(result.ok, result.message)

    def test_ping_and_wrong_code(self) -> None:
        server = self.start(MODE_RECEIVE)
        result = ping("127.0.0.1", server.port, CODE)
        self.assertTrue(result.ok)
        self.assertEqual(result.data.get("mode"), MODE_RECEIVE)
        bad = ping("127.0.0.1", server.port, "000000")
        self.assertFalse(bad.ok)
        self.assertEqual(bad.code, "AUTH")

    def test_ping_reports_serve_mode(self) -> None:
        server = self.start(MODE_SERVE)
        result = ping("127.0.0.1", server.port, CODE)
        self.assertTrue(result.ok)
        self.assertEqual(result.data.get("mode"), MODE_SERVE)

    def test_upload_creates_file(self) -> None:
        server = self.start(MODE_RECEIVE)
        self.write_json(self.client_file, profile_doc(marker="uploaded"))
        result = upload("127.0.0.1", server.port, CODE, self.client_file, PID)
        self.assertTrue(result.ok, result.message)
        self.assertTrue(os.path.isfile(self.host_file))
        self.assertEqual(self.read_json(self.host_file)["characters"]["pmc"]["marker"], "uploaded")

    def test_upload_overwrites_and_backs_up(self) -> None:
        server = self.start(MODE_RECEIVE)
        self.write_json(self.host_file, profile_doc(nickname="Old", marker="old"))
        self.write_json(self.client_file, profile_doc(nickname="New", marker="new"))
        result = upload("127.0.0.1", server.port, CODE, self.client_file, PID)
        self.assertTrue(result.ok, result.message)
        self.assertEqual(result.data.get("action"), "覆盖")
        self.assertTrue(os.path.isfile(self.host_file + ".bak"))
        self.assertEqual(self.read_json(self.host_file + ".bak")["info"]["nickname"], "Old")
        self.assertEqual(self.read_json(self.host_file)["info"]["nickname"], "New")

    def test_download_backs_up_local(self) -> None:
        server = self.start(MODE_SERVE)
        self.write_json(self.host_file, profile_doc(nickname="Host", marker="host"))
        self.write_json(self.client_file, profile_doc(nickname="Local", marker="local"))
        result = download("127.0.0.1", server.port, CODE, PID, self.client_dir,
                          confirm_meta=lambda meta: True)
        self.assertTrue(result.ok, result.message)
        self.assertTrue(os.path.isfile(self.client_file + ".bak"))
        self.assertEqual(self.read_json(self.client_file + ".bak")["info"]["nickname"], "Local")
        self.assertEqual(self.read_json(self.client_file)["info"]["nickname"], "Host")

    def test_download_does_not_overwrite_newer_local(self) -> None:
        server = self.start(MODE_SERVE)
        self.write_json(self.host_file, profile_doc(nickname="Host", marker="old-host"))
        self.write_json(self.client_file, profile_doc(nickname="Local", marker="new-local"))
        old = 1_700_000_000
        os.utime(self.host_file, (old, old))
        result = download(
            "127.0.0.1", server.port, CODE, PID, self.client_dir,
            confirm_meta=lambda meta: True, protect_newer_local=True,
        )
        self.assertTrue(result.ok, result.message)
        self.assertTrue(result.data.get("conflict"))
        self.assertEqual(self.read_json(self.client_file)["info"]["nickname"], "Local")
        alt = result.data.get("path")
        self.assertNotEqual(alt, self.client_file)
        self.assertEqual(
            os.path.dirname(alt),
            os.path.join(self.client_dir, "SaveBridgeBackups", "conflicts"),
        )
        self.assertTrue(os.path.isfile(alt))
        self.assertEqual(self.read_json(alt)["info"]["nickname"], "Host")
        self.assertEqual(
            [name for name in os.listdir(self.client_dir) if ".remote-" in name],
            [],
        )

    def test_download_same_content_does_not_conflict_when_local_newer(self) -> None:
        """上次拉取成功但最终回执丢失时，重试不应误报本机较新。"""
        server = self.start(MODE_SERVE)
        same = profile_doc(nickname="Same", marker="same")
        self.write_json(self.host_file, same)
        self.write_json(self.client_file, same)
        old = 1_700_000_000
        os.utime(self.host_file, (old, old))
        result = download(
            "127.0.0.1", server.port, CODE, PID, self.client_dir,
            confirm_meta=lambda meta: True, protect_newer_local=True,
        )
        self.assertTrue(result.ok, result.message)
        self.assertFalse(result.data.get("conflict"))
        self.assertEqual(result.data.get("path"), self.client_file)
        self.assertEqual(self.read_json(self.client_file)["info"]["nickname"], "Same")

    def test_upload_keeps_rolling_snapshots(self) -> None:
        server = self.start(MODE_RECEIVE)
        for index in range(3):
            self.write_json(self.client_file, profile_doc(nickname=f"v{index}", marker=str(index)))
            result = upload("127.0.0.1", server.port, CODE, self.client_file, PID)
            self.assertTrue(result.ok, result.message)
        backup_root = os.path.join(self.host_dir, "SaveBridgeBackups", PID)
        snapshots = [
            name for name in os.listdir(backup_root)
            if name.endswith(".json")
        ]
        self.assertGreaterEqual(len(snapshots), 2)

    def test_snapshots_stay_out_of_spt_backup_folder(self) -> None:
        """SPT 会校验 profiles\\backups 下的目录名，本程序的快照不能写进去。"""
        server = self.start(MODE_RECEIVE)
        self.write_json(self.client_file, profile_doc(nickname="one"))
        self.write_json(self.host_file, profile_doc(nickname="old"))
        self.assertTrue(upload("127.0.0.1", server.port, CODE, self.client_file, PID).ok)
        self.assertTrue(os.path.isdir(
            os.path.join(self.host_dir, "SaveBridgeBackups", PID)
        ))
        self.assertFalse(os.path.exists(os.path.join(self.host_dir, "backups")))

    def test_migrates_legacy_snapshots_out_of_spt_backups(self) -> None:
        profiles_dir = os.path.join(self.tmp, "profiles")
        legacy = os.path.join(profiles_dir, "backups", PID)
        os.makedirs(legacy)
        snap = os.path.join(legacy, "20261207-193429-420686.json")
        self.write_json(snap, profile_doc(marker="legacy"))
        spt_dir = os.path.join(profiles_dir, "backups", "2026-12-08_09-32-15")
        os.makedirs(spt_dir)
        spt_file = os.path.join(spt_dir, PID + ".json")
        self.write_json(spt_file, profile_doc(marker="spt"))
        moved = migrate_legacy_snapshots(profiles_dir)
        self.assertEqual(moved, 1)
        self.assertTrue(os.path.isfile(os.path.join(
            profiles_dir, "SaveBridgeBackups", PID, "20261207-193429-420686.json"
        )))
        self.assertFalse(os.path.exists(legacy))
        self.assertTrue(os.path.isfile(spt_file))

    def test_migration_ignores_non_spt_directories(self) -> None:
        """用户选的普通目录里若恰好有 backups，不能乱搬。"""
        legacy = os.path.join(self.client_dir, "backups", "conflicts")
        os.makedirs(legacy)
        self.write_json(os.path.join(legacy, "x.json"), profile_doc())
        self.assertEqual(migrate_legacy_snapshots(self.client_dir), 0)
        self.assertTrue(os.path.isfile(os.path.join(legacy, "x.json")))

    def test_download_rejected(self) -> None:
        server = self.start(MODE_SERVE, ask_download=lambda info: False)
        self.write_json(self.host_file, profile_doc())
        result = download("127.0.0.1", server.port, CODE, PID, self.client_dir,
                          confirm_meta=lambda meta: True)
        self.assertFalse(result.ok)
        self.assertEqual(result.code, "DENIED")

    def test_mode_mismatch(self) -> None:
        self.write_json(self.client_file, profile_doc())
        receive = self.start(MODE_RECEIVE)
        result = download("127.0.0.1", receive.port, CODE, PID, self.client_dir,
                          confirm_meta=lambda meta: True)
        self.assertFalse(result.ok)
        self.assertEqual(result.code, "MODE")

        serve = self.start(MODE_SERVE)
        result = upload("127.0.0.1", serve.port, CODE, self.client_file, PID)
        self.assertFalse(result.ok)
        self.assertEqual(result.code, "MODE")

    def test_invalid_content_rejected(self) -> None:
        server = self.start(MODE_RECEIVE)
        with open(self.client_file, "w", encoding="utf-8") as f:
            f.write('{"info":{"id":"%s"},"characters":{}}' % ("x" * 5))
        result = upload("127.0.0.1", server.port, CODE, self.client_file, PID)
        self.assertFalse(result.ok)
        self.assertIn(result.code, ("ID_MISMATCH", "BAD_CONTENT", "CONTENT_ID"))
        self.assertFalse(os.path.isfile(self.host_file))

    def test_missing_id_rejected(self) -> None:
        server = self.start(MODE_RECEIVE)
        with open(self.client_file, "w", encoding="utf-8") as f:
            f.write('{"info":{"nickname":"NoId"},"characters":{}}')
        result = upload("127.0.0.1", server.port, CODE, self.client_file, PID)
        self.assertFalse(result.ok)
        self.assertEqual(result.code, "BAD_CONTENT")
        self.assertFalse(os.path.isfile(self.host_file))

    def test_traversal_rejected(self) -> None:
        server = self.start(MODE_SERVE)
        result = download("127.0.0.1", server.port, CODE, "../evil", self.client_dir,
                          confirm_meta=lambda meta: True)
        self.assertFalse(result.ok)
        self.assertEqual(result.code, "BAD_NAME")


if __name__ == "__main__":
    unittest.main()

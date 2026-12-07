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

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from 超级地狱传.protocol import ProtocolError, recv_frame  # noqa: E402
from 超级地狱传.fika import inspect_fika_backend, sync_fika_backend  # noqa: E402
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

    def tearDown(self) -> None:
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
        self.assertTrue(os.path.isfile(alt))
        self.assertEqual(self.read_json(alt)["info"]["nickname"], "Host")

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
        backup_root = os.path.join(self.host_dir, "backups", PID)
        snapshots = [
            name for name in os.listdir(backup_root)
            if name.endswith(".json")
        ]
        self.assertGreaterEqual(len(snapshots), 2)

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

    def test_sync_fika_backend_with_backup(self) -> None:
        runtime = os.path.join(self.tmp, "SPT_Runtime")
        fika_dir = os.path.join(
            runtime, "user", "mods", "fika-server", "assets", "configs"
        )
        os.makedirs(fika_dir)
        path = os.path.join(fika_dir, "fika.jsonc")
        original = (
            "{\n"
            "  // keep this comment\n"
            '  "backendIp": "183.131.59.250",\n'
            '  "backendPort": 64542\n'
            "}\n"
        )
        with open(path, "w", encoding="utf-8") as f:
            f.write(original)
        result = sync_fika_backend(
            os.path.join(runtime, "SPT.Server.exe"), "", "112.17.30.188", 64542
        )
        self.assertEqual(result.status, "fixed")
        self.assertTrue(os.path.isfile(result.backup))
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
        self.assertIn('"backendIp": "112.17.30.188"', text)
        self.assertIn("// keep this comment", text)

    def test_sync_fika_skips_local_bind(self) -> None:
        result = sync_fika_backend("", "", "127.0.0.1", 64542)
        self.assertEqual(result.status, "skipped")

    def test_inspect_fika_does_not_write(self) -> None:
        runtime = os.path.join(self.tmp, "SPT_Runtime")
        fika_dir = os.path.join(
            runtime, "user", "mods", "fika-server", "assets", "configs"
        )
        os.makedirs(fika_dir)
        path = os.path.join(fika_dir, "fika.jsonc")
        original = '{\n  "backendIp": "183.131.59.250",\n  "backendPort": 64542\n}\n'
        with open(path, "w", encoding="utf-8") as f:
            f.write(original)
        result = inspect_fika_backend(
            os.path.join(runtime, "SPT.Server.exe"), "", "112.17.30.188", 64542
        )
        self.assertEqual(result.status, "mismatch")
        self.assertEqual(result.old_ip, "183.131.59.250")
        self.assertEqual(result.new_ip, "112.17.30.188")
        with open(path, "r", encoding="utf-8") as f:
            self.assertEqual(f.read(), original)


if __name__ == "__main__":
    unittest.main()

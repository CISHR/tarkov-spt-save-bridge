# -*- coding: utf-8 -*-
"""并发上传测试：不同玩家可同时传，同一玩家串行。"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from 超级地狱传.transfer import MODE_RECEIVE, TransferServer, upload  # noqa: E402


def make_profile(pid: str, nickname: str) -> dict:
    return {
        "info": {"id": pid, "aid": 1000, "nickname": nickname},
        "characters": {"pmc": {"marker": nickname}},
    }


class ConcurrentUploadTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.host_dir = os.path.join(self.tmp.name, "host")
        self.client_dir = os.path.join(self.tmp.name, "client")
        os.makedirs(self.host_dir)
        os.makedirs(self.client_dir)
        self.servers: list[TransferServer] = []
        self._proc_patch = patch("超级地狱传.winproc.server_running", return_value=None)
        self._proc_patch.start()

    def tearDown(self) -> None:
        self._proc_patch.stop()
        for server in self.servers:
            server.stop()
        self.tmp.cleanup()

    def _start(self) -> TransferServer:
        server = TransferServer(
            get_profile_dir=lambda: self.host_dir,
            get_mode=lambda: MODE_RECEIVE,
            log=lambda level, text: None,
        )
        server.start(0, "127.0.0.1")
        self.servers.append(server)
        return server

    def _client_file(self, pid: str, nickname: str) -> str:
        path = os.path.join(self.client_dir, pid + ".json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(make_profile(pid, nickname), f)
        return path

    def test_two_players_upload_concurrently(self) -> None:
        server = self._start()
        pid_a, pid_b = "a" * 24, "b" * 24
        path_a = self._client_file(pid_a, "Alpha")
        path_b = self._client_file(pid_b, "Bravo")

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(
                lambda pair: upload("127.0.0.1", server.port, "", pair[0], pair[1]),
                [(path_a, pid_a), (path_b, pid_b)],
            ))

        self.assertTrue(all(r.ok for r in results), [r.message for r in results])
        self.assertTrue(os.path.isfile(os.path.join(self.host_dir, pid_a + ".json")))
        self.assertTrue(os.path.isfile(os.path.join(self.host_dir, pid_b + ".json")))

    def test_same_player_serialized_busy(self) -> None:
        server = self._start()
        pid = "c" * 24
        path = self._client_file(pid, "Charlie")

        # 占住该玩家的锁，再发起上传应收到 BUSY 而不是覆盖。
        lock = server._profile_lock(pid)
        with lock:
            result = upload("127.0.0.1", server.port, "", path, pid)
        self.assertFalse(result.ok)
        self.assertEqual(result.code, "BUSY")

    def test_uploading_reflects_active_count(self) -> None:
        server = self._start()
        self.assertFalse(server.uploading)
        server._enter_upload()
        self.assertTrue(server.uploading)
        server._enter_upload()
        self.assertTrue(server.uploading)
        server._exit_upload()
        self.assertTrue(server.uploading)
        server._exit_upload()
        self.assertFalse(server.uploading)
        # 计数不应为负
        server._exit_upload()
        self.assertFalse(server.uploading)


if __name__ == "__main__":
    unittest.main()

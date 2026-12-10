# -*- coding: utf-8 -*-
"""冲突副本扫描与应用的回归测试。"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from 超级地狱传 import profiles  # noqa: E402


class ConflictTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.profile_dir = os.path.join(self.tmp.name, "profiles")
        os.makedirs(self.profile_dir)
        self.conflicts = profiles.conflicts_dir(self.profile_dir)
        os.makedirs(self.conflicts)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _write(self, name: str, pid: str, nickname: str) -> str:
        path = os.path.join(self.conflicts, name)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({
                "info": {"id": pid, "aid": 1, "nickname": nickname},
                "characters": {"pmc": {"marker": nickname}},
            }, f)
        return path

    def test_scan_lists_only_valid_conflict_names(self) -> None:
        pid = "a" * 24
        self._write(f"{pid}.remote-20261210-095000-123456.json", pid, "Alpha")
        # 普通快照和无关文件不应被当成冲突副本
        self._write(f"{pid}.json", pid, "not-a-conflict")
        found = profiles.scan_conflicts(self.profile_dir)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].profile_id, pid)
        self.assertEqual(found[0].nickname, "Alpha")

    def test_apply_overwrites_and_backs_up(self) -> None:
        pid = "b" * 24
        local = os.path.join(self.profile_dir, pid + ".json")
        with open(local, "w", encoding="utf-8") as f:
            json.dump({
                "info": {"id": pid, "aid": 1, "nickname": "Old"},
                "characters": {"pmc": {"marker": "old"}},
            }, f)
        conflict_path = self._write(
            f"{pid}.remote-20261210-100000-000000.json", pid, "New")
        item = next(i for i in profiles.scan_conflicts(self.profile_dir)
                    if i.path == conflict_path)

        backup = profiles.apply_conflict(self.profile_dir, item)
        self.assertTrue(os.path.isfile(backup or ""))
        with open(local, "r", encoding="utf-8") as f:
            doc = json.load(f)
        self.assertEqual(doc["info"]["nickname"], "New")
        self.assertFalse(os.path.exists(conflict_path))

    def test_apply_rejects_id_mismatch(self) -> None:
        pid, other = "c" * 24, "d" * 24
        path = self._write(f"{pid}.remote-20261210-100000-000000.json", other, "Wrong")
        item = next(i for i in profiles.scan_conflicts(self.profile_dir)
                    if i.path == path)
        with self.assertRaises(ValueError):
            profiles.apply_conflict(self.profile_dir, item)
        self.assertTrue(os.path.isfile(path))

    def test_scan_empty_dir_returns_empty(self) -> None:
        empty = os.path.join(self.tmp.name, "empty")
        os.makedirs(empty)
        self.assertEqual(profiles.scan_conflicts(empty), [])


if __name__ == "__main__":
    unittest.main()

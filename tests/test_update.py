# -*- coding: utf-8 -*-
"""版本提醒的回归测试：版本比较、缓存、离线静默。"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from 超级地狱传 import update  # noqa: E402


class FakeResponse:
    def __init__(self, payload: dict):
        self._data = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self) -> bytes:
        return self._data


class UpdateTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self._orig_cache_dir = update.appdata_dir
        self._orig_open = update.urllib.request.urlopen
        update.appdata_dir = lambda: self._tmp.name

    def tearDown(self) -> None:
        update.appdata_dir = self._orig_cache_dir
        update.urllib.request.urlopen = self._orig_open
        self._tmp.cleanup()

    def test_newer_tag_is_available(self) -> None:
        update.urllib.request.urlopen = lambda *a, **k: FakeResponse({
            "tag_name": "v9.9.9",
            "html_url": "https://example.com/release",
        })
        info = update.check_for_update()
        self.assertTrue(info.available)
        self.assertEqual(info.latest, "v9.9.9")
        self.assertEqual(info.url, "https://example.com/release")

    def test_same_or_older_tag_is_not_available(self) -> None:
        for tag in ("v0.0.1", update.APP_VERSION):
            update.urllib.request.urlopen = lambda *a, _tag=tag, **k: FakeResponse({
                "tag_name": _tag, "html_url": "https://example.com/r",
            })
            info = update.check_for_update(force=True)
            self.assertFalse(info.available, tag)

    def test_cache_is_reused_within_interval(self) -> None:
        calls = []

        def fake_open(*a, **k):
            calls.append(1)
            return FakeResponse({"tag_name": "v9.9.9", "html_url": "u"})

        update.urllib.request.urlopen = fake_open
        update.check_for_update(force=True)
        update.check_for_update()
        self.assertEqual(len(calls), 1)

    def test_offline_is_silent(self) -> None:
        def boom(*a, **k):
            raise OSError("offline")

        update.urllib.request.urlopen = boom
        info = update.check_for_update()
        self.assertFalse(info.available)
        self.assertTrue(info.error)

    def test_bad_tag_is_silent(self) -> None:
        update.urllib.request.urlopen = lambda *a, **k: FakeResponse({
            "tag_name": "not-a-version", "html_url": "u",
        })
        info = update.check_for_update()
        self.assertFalse(info.available)
        self.assertEqual(info.error, "bad_tag")


if __name__ == "__main__":
    unittest.main()

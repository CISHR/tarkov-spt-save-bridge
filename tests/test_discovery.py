# -*- coding: utf-8 -*-
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from 超级地狱传.discovery import best_profile_dir, find_profile_dirs  # noqa: E402


class DiscoveryTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def make_dir(self, *parts: str) -> str:
        path = os.path.join(self.root, *parts)
        os.makedirs(path, exist_ok=True)
        return path

    def write_profile(self, directory: str, name: str = "player.json") -> None:
        with open(os.path.join(directory, name), "w", encoding="utf-8") as f:
            f.write("{}")

    def test_finds_profile_dir_at_root(self) -> None:
        expected = self.make_dir("SPT_Runtime", "user", "profiles")
        self.write_profile(expected)
        found = find_profile_dirs([self.root])
        self.assertIn(expected, found)

    def test_finds_profile_dir_one_level_down(self) -> None:
        expected = self.make_dir("Games", "SPT_Runtime", "user", "profiles")
        self.write_profile(expected)
        found = find_profile_dirs([self.root])
        self.assertIn(expected, found)

    def test_ignores_unrelated_directories(self) -> None:
        self.make_dir("Other", "user", "profiles")
        self.assertEqual(find_profile_dirs([self.root]), [])

    def test_deduplicates_and_sorts_by_saves(self) -> None:
        empty = self.make_dir("Empty", "SPT_Runtime", "user", "profiles")
        with_saves = self.make_dir("Real", "SPT_Runtime", "user", "profiles")
        self.write_profile(with_saves)
        found = find_profile_dirs([self.root])
        self.assertEqual(len(found), 2)
        self.assertEqual(found[0], with_saves)
        self.assertEqual(found[1], empty)

    def test_best_profile_dir_prefers_saves(self) -> None:
        self.make_dir("Empty", "SPT_Runtime", "user", "profiles")
        expected = self.make_dir("Real", "SPT_Runtime", "user", "profiles")
        self.write_profile(expected)
        self.assertEqual(best_profile_dir([self.root]), expected)

    def test_best_profile_dir_empty_when_nothing_found(self) -> None:
        self.assertEqual(best_profile_dir([self.root]), "")

    def test_handles_unreadable_root(self) -> None:
        missing = os.path.join(self.root, "does-not-exist")
        self.assertEqual(find_profile_dirs([missing]), [])


if __name__ == "__main__":
    unittest.main()

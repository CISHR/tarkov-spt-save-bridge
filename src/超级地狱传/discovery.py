# -*- coding: utf-8 -*-
"""自动发现本机 SPT 存档目录。

只做有限深度扫描，不做全盘递归：
  <root>/SPT_Runtime/user/profiles
  <root>/<一级子目录>/SPT_Runtime/user/profiles

roots 可注入，便于测试；默认取所有现存盘符。
"""

from __future__ import annotations

import os
import string


def drive_roots() -> list[str]:
    """返回当前机器上存在的盘符根目录。"""
    roots: list[str] = []
    for letter in string.ascii_uppercase:
        root = f"{letter}:\\"
        if os.path.isdir(root):
            roots.append(root)
    return roots


def _has_saves(path: str) -> bool:
    try:
        return any(name.lower().endswith(".json") for name in os.listdir(path))
    except OSError:
        return False


def _mtime(path: str) -> float:
    try:
        return os.path.getmtime(path)
    except OSError:
        return 0.0


def _score(path: str) -> tuple[int, float]:
    """含存档的优先，其次按最近修改排序。"""
    return (1 if _has_saves(path) else 0, _mtime(path))


def find_profile_dirs(roots: list[str] | None = None) -> list[str]:
    """扫描常见位置，返回按优先级排序的 profiles 目录（去重）。"""
    if roots is None:
        roots = drive_roots()

    found: dict[str, None] = {}
    for root in roots:
        candidates = [os.path.join(root, "SPT_Runtime", "user", "profiles")]
        try:
            for name in os.listdir(root):
                sub = os.path.join(root, name)
                if os.path.isdir(sub):
                    candidates.append(
                        os.path.join(sub, "SPT_Runtime", "user", "profiles")
                    )
        except OSError:
            pass
        for candidate in candidates:
            normalized = os.path.normpath(candidate)
            if os.path.isdir(normalized):
                found.setdefault(normalized, None)

    return sorted(found, key=_score, reverse=True)


def best_profile_dir(roots: list[str] | None = None) -> str:
    """返回最可能的一个存档目录；找不到时返回空串。"""
    dirs = find_profile_dirs(roots)
    return dirs[0] if dirs else ""

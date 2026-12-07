# -*- coding: utf-8 -*-
"""SPT profile 的扫描、校验、备份与原子替换。"""

from __future__ import annotations

import json
import os
import re
import shutil
from dataclasses import dataclass
from datetime import datetime

PROFILE_NAME = re.compile(r"^[A-Za-z0-9_\-\.]{1,120}\.json$", re.IGNORECASE)
MAX_PROFILE_SIZE = 64 * 1024 * 1024


@dataclass
class ProfileInfo:
    path: str
    profile_id: str
    nickname: str
    size: int
    mtime: float
    error: str = ""

    @property
    def mtime_text(self) -> str:
        try:
            return datetime.fromtimestamp(self.mtime).strftime("%Y-%m-%d %H:%M:%S")
        except (OSError, ValueError):
            return "-"


def profile_id_from_path(path: str) -> str:
    return os.path.basename(path)[:-5] if path.lower().endswith(".json") else ""


def safe_profile_id(profile_id: str) -> bool:
    name = profile_id + ".json"
    return bool(PROFILE_NAME.match(name)) and os.path.basename(name) == name


def _read_json(path: str) -> dict:
    if os.path.getsize(path) > MAX_PROFILE_SIZE:
        raise ValueError("存档文件过大")
    with open(path, "r", encoding="utf-8-sig") as f:
        doc = json.load(f)
    if not isinstance(doc, dict):
        raise ValueError("存档根节点不是对象")
    return doc


def read_profile(path: str) -> ProfileInfo:
    profile_id = profile_id_from_path(path)
    try:
        info = ProfileInfo(
            path=path,
            profile_id=profile_id,
            nickname="",
            size=os.path.getsize(path),
            mtime=os.path.getmtime(path),
        )
    except OSError as exc:
        return ProfileInfo(path=path, profile_id=profile_id, nickname="",
                           size=0, mtime=0, error=str(exc))
    try:
        doc = _read_json(path)
        meta = doc.get("info") if isinstance(doc.get("info"), dict) else {}
        info.nickname = str(meta.get("nickname") or meta.get("username") or "")
    except Exception as exc:
        info.error = str(exc)
    return info


def scan_profiles(directory: str) -> tuple[list[ProfileInfo], int]:
    """返回 (合法存档列表, 跳过的文件数)，按修改时间倒序。"""
    directory = (directory or "").strip().strip('"')
    if not directory or not os.path.isdir(directory):
        return [], 0
    found: list[ProfileInfo] = []
    skipped = 0
    try:
        names = os.listdir(directory)
    except OSError:
        return [], 0
    for name in names:
        path = os.path.join(directory, name)
        try:
            if not os.path.isfile(path) or not PROFILE_NAME.match(name):
                continue
            item = read_profile(path)
        except OSError:
            skipped += 1
            continue
        if item.error:
            skipped += 1
            continue
        found.append(item)
    found.sort(key=lambda item: item.mtime, reverse=True)
    return found, skipped


def validate_doc(doc: object, expected_id: str) -> tuple[bool, str, str]:
    """返回 (是否合法, 错误码, 说明)。"""
    if not isinstance(doc, dict):
        return False, "BAD_CONTENT", "存档根节点不是对象"
    info = doc.get("info")
    if not isinstance(info, dict) or "characters" not in doc:
        return False, "BAD_CONTENT", "不是 SPT 玩家存档（缺 info / characters）"
    inner_id = str(info.get("id") or "")
    if not inner_id:
        return False, "BAD_CONTENT", "存档缺少玩家 ID"
    if inner_id.casefold() != expected_id.casefold():
        return False, "CONTENT_ID", "存档内容与文件名不是同一个玩家"
    return True, "OK", ""


def validate_file(path: str, expected_id: str) -> tuple[bool, str, str]:
    try:
        doc = _read_json(path)
    except Exception as exc:
        return False, "BAD_CONTENT", f"存档不是合法 JSON：{exc}"
    return validate_doc(doc, expected_id)


def backup_file(path: str) -> str | None:
    """覆盖前保留一份 .bak；旧 .bak 会被最新一份替换。"""
    if not os.path.isfile(path):
        return None
    backup = path + ".bak"
    tmp = backup + ".tmp"
    try:
        shutil.copy2(path, tmp)
        os.replace(tmp, backup)
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    return backup


def snapshot_file(path: str, keep: int = 10) -> str | None:
    """覆盖前按时间留存快照，避免单份 .bak 被后续操作覆盖。"""
    if not os.path.isfile(path):
        return None
    profile_id = profile_id_from_path(path)
    root = os.path.join(os.path.dirname(path), "backups", profile_id)
    os.makedirs(root, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    dest = os.path.join(root, f"{stamp}.json")
    shutil.copy2(path, dest)
    try:
        names = sorted(
            name for name in os.listdir(root)
            if name.lower().endswith(".json") and os.path.isfile(os.path.join(root, name))
        )
        for name in names[:-max(1, keep)]:
            os.remove(os.path.join(root, name))
    except OSError:
        pass
    return dest


def replace_with_temp(temp_path: str, target_path: str, make_backup: bool = True,
                      make_snapshot: bool = True) -> str | None:
    """先备份旧档，再原子替换。返回 .bak 路径（没有旧档则 None）。"""
    backup = backup_file(target_path) if make_backup else None
    if make_snapshot:
        snapshot_file(target_path)
    os.replace(temp_path, target_path)
    return backup

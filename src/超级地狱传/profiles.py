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
# SPT 自己会把全量备份写进 profiles\backups\<yyyy-MM-dd_HH-mm-ss>，
# 并在启动时按这个格式校验目录名；本程序的快照不能混进去，否则 SPT 会报
# “Invalid backup folder name format”。因此单独放一个目录。
BACKUP_DIR_NAME = "SaveBridgeBackups"
_LEGACY_SNAPSHOT_DIR = re.compile(r"^[0-9a-f]{24}$", re.IGNORECASE)
# 冲突副本：<玩家ID>.remote-<时间戳>.json
_CONFLICT_NAME = re.compile(r"^(.+)\.remote-([0-9]{8}-[0-9]{6}-[0-9]{6})\.json$", re.IGNORECASE)


def backup_root(profile_dir: str) -> str:
    """本程序自己的快照根目录（不占用 SPT 的 backups）。"""
    return os.path.join((profile_dir or "").strip().strip('"'), BACKUP_DIR_NAME)


@dataclass
class ConflictInfo:
    """一份待处理的远端冲突副本。"""
    path: str
    profile_id: str
    remote_stamp: str
    size: int
    mtime: float
    nickname: str = ""

    @property
    def mtime_text(self) -> str:
        try:
            return datetime.fromtimestamp(self.mtime).strftime("%Y-%m-%d %H:%M:%S")
        except (OSError, ValueError):
            return self.remote_stamp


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


def conflicts_dir(profile_dir: str) -> str:
    return os.path.join(backup_root(profile_dir), "conflicts")


def scan_conflicts(profile_dir: str) -> list[ConflictInfo]:
    """列出所有待处理的冲突副本，按时间倒序。"""
    directory = conflicts_dir(profile_dir)
    if not os.path.isdir(directory):
        return []
    found: list[ConflictInfo] = []
    try:
        names = os.listdir(directory)
    except OSError:
        return []
    for name in names:
        match = _CONFLICT_NAME.match(name)
        if not match:
            continue
        profile_id, stamp = match.group(1), match.group(2)
        if not safe_profile_id(profile_id):
            continue
        path = os.path.join(directory, name)
        try:
            size = os.path.getsize(path)
            mtime = os.path.getmtime(path)
        except OSError:
            continue
        item = ConflictInfo(path=path, profile_id=profile_id,
                            remote_stamp=stamp, size=size, mtime=mtime)
        try:
            doc = _read_json(path)
            meta = doc.get("info") if isinstance(doc.get("info"), dict) else {}
            item.nickname = str(meta.get("nickname") or meta.get("username") or "")
        except Exception:
            pass
        found.append(item)
    found.sort(key=lambda item: item.mtime, reverse=True)
    return found


def apply_conflict(profile_dir: str, conflict: ConflictInfo) -> str | None:
    """把一份冲突副本覆盖到本机存档，返回 .bak 路径。

    先校验内容与玩家 ID 一致，再备份当前本机档，最后原子替换。
    校验失败时抛 ValueError，调用方据提示用户。
    """
    if not safe_profile_id(conflict.profile_id):
        raise ValueError("玩家 ID 非法")
    if not os.path.isfile(conflict.path):
        raise ValueError("冲突副本已不存在")
    valid, _code, message = validate_file(conflict.path, conflict.profile_id)
    if not valid:
        raise ValueError(message)
    target = os.path.join((profile_dir or "").strip().strip('"'),
                          conflict.profile_id + ".json")
    parent = os.path.dirname(target)
    if not parent or not os.path.isdir(parent):
        raise ValueError("本机存档目录不存在")
    return replace_with_temp(conflict.path, target, make_backup=True)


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
    root = os.path.join(backup_root(os.path.dirname(path)), profile_id)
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


def migrate_legacy_snapshots(profile_dir: str) -> int:
    """把旧版误写进 SPT `backups` 的本程序快照搬到自己的目录。

    旧版用 `backups\\<玩家ID>` 和 `backups\\conflicts`，SPT 启动时会把它当成
    非法备份目录并刷警告。这里只搬这两种明确属于本程序的目录，SPT 自己的
    `yyyy-MM-dd_HH-mm-ss` 备份原样保留。返回搬移的文件数。
    """
    directory = (profile_dir or "").strip().strip('"')
    # 只处理 SPT 的 user\profiles；用户随手选的其它目录里也可能有同名
    # backups 文件夹，不能去动。
    if os.path.basename(os.path.normpath(directory)).lower() != "profiles":
        return 0
    legacy_root = os.path.join(directory, "backups")
    if not os.path.isdir(legacy_root):
        return 0
    moved = 0
    try:
        names = os.listdir(legacy_root)
    except OSError:
        return 0
    for name in names:
        if name == "conflicts":
            dest_dir = os.path.join(backup_root(directory), "conflicts")
        elif _LEGACY_SNAPSHOT_DIR.match(name):
            dest_dir = os.path.join(backup_root(directory), name)
        else:
            continue
        src_dir = os.path.join(legacy_root, name)
        if not os.path.isdir(src_dir):
            continue
        try:
            files = [f for f in os.listdir(src_dir)
                     if os.path.isfile(os.path.join(src_dir, f))]
        except OSError:
            continue
        for filename in files:
            src = os.path.join(src_dir, filename)
            dest = os.path.join(dest_dir, filename)
            try:
                if os.path.exists(dest):
                    continue
                os.makedirs(dest_dir, exist_ok=True)
                shutil.move(src, dest)
                moved += 1
            except OSError:
                pass
        try:
            os.rmdir(src_dir)  # 只有搬空后才删旧目录，搬不动就留着
        except OSError:
            pass
    return moved


def replace_with_temp(temp_path: str, target_path: str, make_backup: bool = True,
                      make_snapshot: bool = True) -> str | None:
    """先备份旧档，再原子替换。返回 .bak 路径（没有旧档则 None）。"""
    backup = backup_file(target_path) if make_backup else None
    if make_snapshot:
        snapshot_file(target_path)
    os.replace(temp_path, target_path)
    return backup

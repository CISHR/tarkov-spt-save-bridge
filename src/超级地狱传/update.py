# -*- coding: utf-8 -*-
"""轻量版本提醒：只查是否有更新，绝不自动下载或替换文件。

设计约束：
- 后台线程执行，UI 启动不等待网络；
- 每次运行最多查一次，且两次检查间隔不少于 CHECK_INTERVAL 秒，缓存写在配置目录；
- 断网、超时、非正常响应一律静默失败，不影响正常使用；
- 版本号来自 protocol.APP_VERSION，与构建版本一致。
"""

from __future__ import annotations

import json
import os
import re
import threading
import urllib.request
from dataclasses import dataclass

from .config import appdata_dir
from .protocol import APP_VERSION

LATEST_URL = "https://api.github.com/repos/CISHR/tarkov-spt-save-bridge/releases/latest"
CHECK_INTERVAL = 6 * 60 * 60  # 6 小时
REQUEST_TIMEOUT = 4.0
_TAG_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")


@dataclass
class UpdateInfo:
    available: bool
    latest: str = ""
    url: str = ""
    error: str = ""


def _cache_path() -> str:
    return os.path.join(appdata_dir(), "update_check.json")


def _version_tuple(text: str) -> tuple[int, int, int] | None:
    match = _TAG_RE.match((text or "").strip())
    if not match:
        return None
    return tuple(int(part) for part in match.groups())  # type: ignore[return-value]


def _read_cache() -> dict:
    try:
        with open(_cache_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_cache(data: dict) -> None:
    try:
        path = _cache_path()
        folder = os.path.dirname(path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp, path)
    except OSError:
        pass


def check_for_update(force: bool = False) -> UpdateInfo:
    """同步检查更新。网络异常时返回 error，由调用方静默处理。"""
    import time

    now = time.time()
    cache = _read_cache()
    if not force:
        last = cache.get("checked_at", 0)
        if isinstance(last, (int, float)) and now - last < CHECK_INTERVAL:
            latest = str(cache.get("latest") or "")
            local = _version_tuple(APP_VERSION)
            remote = _version_tuple(latest)
            available = bool(local and remote and remote > local)
            return UpdateInfo(available=available, latest=latest,
                              url=str(cache.get("url") or ""))

    try:
        request = urllib.request.Request(
            LATEST_URL,
            headers={"Accept": "application/vnd.github+json",
                     "User-Agent": "super-hell-save-bridge"},
        )
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            payload = json.loads(response.read().decode("utf-8"))
        tag = str(payload.get("tag_name") or "")
        url = str(payload.get("html_url") or "")
        remote = _version_tuple(tag)
        if not remote:
            return UpdateInfo(available=False, error="bad_tag")
        local = _version_tuple(APP_VERSION)
        available = bool(local and remote > local)
        _write_cache({"checked_at": now, "latest": tag, "url": url})
        return UpdateInfo(available=available, latest=tag, url=url)
    except Exception as exc:
        # 断网/超时/DNS/限流：静默，不写缓存以便下次有机会重试。
        return UpdateInfo(available=False, error=type(exc).__name__)


def check_async(callback) -> None:
    """后台检查，结果通过 callback(info) 回传；回调由调用方切回 UI 线程。"""
    def work() -> None:
        try:
            callback(check_for_update())
        except Exception:
            pass

    threading.Thread(target=work, daemon=True).start()

# -*- coding: utf-8 -*-
"""FIKA 网络配置的保守自动修复。

只改 fika.jsonc 里的 backendIp / backendPort，保留注释和其余内容；
改之前一定留带时间戳的备份。找不到配置就静默跳过，不影响摆渡。
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import datetime

_IP_RE = re.compile(r'("backendIp"\s*:\s*")([^"]*)(")')
_PORT_RE = re.compile(r'("backendPort"\s*:\s*)(\d+)')


@dataclass
class FikaFixResult:
    status: str
    path: str = ""
    old_ip: str = ""
    old_port: int = 0
    new_ip: str = ""
    new_port: int = 0
    backup: str = ""


def find_fika_config(server_path: str = "", profile_dir: str = "") -> str:
    runtime = ""
    if server_path:
        runtime = os.path.dirname(os.path.normpath(server_path))
    elif profile_dir:
        runtime = os.path.dirname(os.path.dirname(os.path.normpath(profile_dir)))
    if not runtime:
        return ""
    candidate = os.path.join(
        runtime, "user", "mods", "fika-server", "assets", "configs", "fika.jsonc"
    )
    return candidate if os.path.isfile(candidate) else ""


def inspect_fika_backend(
    server_path: str,
    profile_dir: str,
    host: str,
    port: int,
) -> FikaFixResult:
    """只读检查，不写客户配置。"""
    host = (host or "").strip()
    if host in ("", "0.0.0.0", "127.0.0.1"):
        return FikaFixResult("skipped")

    path = find_fika_config(server_path, profile_dir)
    if not path:
        return FikaFixResult("missing")

    try:
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            text = f.read()
    except OSError as exc:
        return FikaFixResult("error", path=path, new_ip=str(exc))

    ip_match = _IP_RE.search(text)
    port_match = _PORT_RE.search(text)
    if not ip_match or not port_match:
        return FikaFixResult("no_fields", path=path)

    old_ip = ip_match.group(2)
    old_port = int(port_match.group(2))
    if old_ip == host and old_port == port:
        return FikaFixResult(
            "unchanged", path=path, old_ip=old_ip, old_port=old_port,
            new_ip=host, new_port=port,
        )
    return FikaFixResult(
        "mismatch", path=path, old_ip=old_ip, old_port=old_port,
        new_ip=host, new_port=port,
    )


def sync_fika_backend(
    server_path: str,
    profile_dir: str,
    host: str,
    port: int,
) -> FikaFixResult:
    checked = inspect_fika_backend(server_path, profile_dir, host, port)
    if checked.status != "mismatch":
        return checked
    path = checked.path
    host = checked.new_ip
    try:
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            text = f.read()
    except OSError as exc:
        return FikaFixResult("error", path=path, new_ip=str(exc))

    old_ip = checked.old_ip
    new_text = _IP_RE.sub(lambda m: m.group(1) + host + m.group(3), text, count=1)
    new_text = _PORT_RE.sub(lambda m: m.group(1) + str(port), new_text, count=1)
    if new_text == text:
        return FikaFixResult(
            "unchanged", path=path, old_ip=old_ip, old_port=checked.old_port,
            new_ip=host, new_port=port,
        )

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = f"{path}.bak-{stamp}"
    try:
        with open(backup, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="") as f:
            f.write(new_text)
        os.replace(tmp, path)
    except OSError as exc:
        try:
            os.remove(path + ".tmp")
        except OSError:
            pass
        return FikaFixResult("error", path=path, old_ip=old_ip, new_ip=str(exc))

    return FikaFixResult(
        "fixed", path=path, old_ip=old_ip, old_port=checked.old_port,
        new_ip=host, new_port=port, backup=backup,
    )

# -*- coding: utf-8 -*-
"""把主机发来的一整段连接信息，解析成地址、端口和连接码。"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class ConnectionInfo:
    host: str
    port: str
    code: str


# 只认 IPv4 或带点的域名，避免把“连接码”之类的中文误当成地址。
_HOST_RE = re.compile(
    r"(?<![\w.-])("
    r"(?:\d{1,3}\.){3}\d{1,3}"
    r"|"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)+"
    r")(?::(\d{1,5}))?"
)
_CODE_RE = re.compile(r"(?:连接码|验证码|code|密码)\s*[:：]?\s*(\d{6})", re.I)
_ANY_CODE_RE = re.compile(r"(?<!\d)(\d{6})(?!\d)")


def parse_connection_text(text: str, default_port: str = "64542") -> ConnectionInfo | None:
    """从聊天里复制来的整段文字中提取连接信息；找不到地址返回 None。"""
    text = (text or "").strip()
    if not text:
        return None

    host = ""
    port = ""
    for match in _HOST_RE.finditer(text):
        candidate = match.group(1)
        if candidate == "0.0.0.0":
            continue
        host = candidate
        port = match.group(2) or ""
        break
    if not host:
        return None

    if port:
        try:
            if not 1 <= int(port) <= 65535:
                port = ""
        except ValueError:
            port = ""
    if not port:
        port = default_port

    code = ""
    match = _CODE_RE.search(text)
    if match:
        code = match.group(1)
    else:
        match = _ANY_CODE_RE.search(text)
        if match:
            code = match.group(1)
    return ConnectionInfo(host=host, port=port, code=code)

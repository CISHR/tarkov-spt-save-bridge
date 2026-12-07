# -*- coding: utf-8 -*-
"""只读读取 FIKA 的网络配置，用于给开服端预填地址和端口。

这里刻意不提供任何写入接口：FIKA 的 ``fika.jsonc`` 属于客户配置，
本程序只读取其中的 backendIp / backendPort，绝不修改、备份或重写。
"""

from __future__ import annotations

import ipaddress
import json
import os
from dataclasses import dataclass

FIKA_RELATIVE = ("user", "mods", "fika-server", "assets", "configs", "fika.jsonc")
FIKA_RELATIVE_JSON = ("user", "mods", "fika-server", "assets", "configs", "fika.json")


@dataclass(frozen=True)
class FikaNetwork:
    source: str
    backend_ip: str = ""
    backend_port: int | None = None
    http_ip: str = ""
    http_port: int | None = None


def find_fika_config(server_path: str = "", profile_dir: str = "") -> str | None:
    """从 SPT.Server.exe 或 user\\profiles 推导 FIKA 配置文件。

    只检查 FIKA 的标准安装目录，不做全盘搜索，避免误读其它配置。
    """
    roots: list[str] = []
    server_path = (server_path or "").strip().strip('"')
    if server_path:
        path = os.path.normpath(server_path)
        roots.append(path if os.path.isdir(path) else os.path.dirname(path))
    profile_dir = (profile_dir or "").strip().strip('"')
    if profile_dir:
        path = os.path.normpath(profile_dir)
        # profiles -> user -> SPT_Runtime
        roots.append(os.path.dirname(os.path.dirname(path)))

    seen: set[str] = set()
    for root in roots:
        if not root or root in seen:
            continue
        seen.add(root)
        for relative in (FIKA_RELATIVE, FIKA_RELATIVE_JSON):
            candidate = os.path.join(root, *relative)
            if os.path.isfile(candidate):
                return candidate
    return None


def read_fika_network(server_path: str = "", profile_dir: str = "") -> FikaNetwork | None:
    """读取 FIKA 网络字段；文件缺失、字段缺失或 JSONC 非法时返回 None。"""
    path = find_fika_config(server_path, profile_dir)
    if not path:
        return None
    try:
        with open(path, "r", encoding="utf-8-sig") as handle:
            raw = handle.read(1024 * 1024)
        data = json.loads(_strip_jsonc(raw))
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(data, dict):
        return None

    http = _dict_at(data, ("server", "SPT", "http"))
    backend_ip = _first_string(
        _value_at(data, ("server", "SPT", "http", "backendIp")),
        _value_at(data, ("server", "backendIp")),
        _value_at(http, ("backendIp",)),
    )
    backend_port = _first_port(
        _value_at(data, ("server", "SPT", "http", "backendPort")),
        _value_at(data, ("server", "backendPort")),
        _value_at(http, ("backendPort",)),
    )
    http_ip = _first_string(
        _value_at(data, ("server", "SPT", "http", "ip")),
        _value_at(data, ("server", "ip")),
        _value_at(http, ("ip",)),
    )
    http_port = _first_port(
        _value_at(data, ("server", "SPT", "http", "port")),
        _value_at(data, ("server", "port")),
        _value_at(http, ("port",)),
    )
    if not backend_port:
        backend_port = http_port
    if not backend_ip:
        backend_ip = http_ip
    return FikaNetwork(
        source=path,
        backend_ip=_valid_ip(backend_ip),
        backend_port=backend_port,
        http_ip=_valid_ip(http_ip),
        http_port=http_port,
    )


def _value_at(data: object, path: tuple[str, ...]):
    current = data
    for key in path:
        if not isinstance(current, dict) or key not in current:
            return None
        current = current[key]
    return current


def _dict_at(data: object, path: tuple[str, ...]) -> dict:
    value = _value_at(data, path)
    return value if isinstance(value, dict) else {}


def _first_string(*values: object) -> str:
    for value in values:
        if isinstance(value, str) and value.strip():
            return value.strip().strip('"')
    return ""


def _first_port(*values: object) -> int | None:
    for value in values:
        try:
            port = int(str(value).strip())
        except (TypeError, ValueError):
            continue
        if 1 <= port <= 65535:
            return port
    return None


def _valid_ip(value: str) -> str:
    text = (value or "").strip().strip('"').strip("[]")
    if not text:
        return ""
    try:
        ipaddress.ip_address(text)
    except ValueError:
        return ""
    return text


def _strip_jsonc(text: str) -> str:
    """去掉 JSONC 注释和尾逗号，保留字符串内部的 //、/*。"""
    without_comments: list[str] = []
    i = 0
    in_string = False
    escaped = False
    while i < len(text):
        char = text[i]
        if in_string:
            without_comments.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            i += 1
            continue
        if char == '"':
            in_string = True
            without_comments.append(char)
            i += 1
            continue
        if char == "/" and i + 1 < len(text) and text[i + 1] == "/":
            while i < len(text) and text[i] not in "\r\n":
                without_comments.append(" ")
                i += 1
            continue
        if char == "/" and i + 1 < len(text) and text[i + 1] == "*":
            without_comments.append(" ")
            without_comments.append(" ")
            i += 2
            while i < len(text):
                if text[i] == "*" and i + 1 < len(text) and text[i + 1] == "/":
                    without_comments.append(" ")
                    without_comments.append(" ")
                    i += 2
                    break
                without_comments.append("\n" if text[i] == "\n" else " ")
                i += 1
            continue
        without_comments.append(char)
        i += 1

    cleaned = "".join(without_comments)
    result: list[str] = []
    in_string = False
    escaped = False
    i = 0
    while i < len(cleaned):
        char = cleaned[i]
        if in_string:
            result.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            i += 1
            continue
        if char == '"':
            in_string = True
            result.append(char)
            i += 1
            continue
        if char == ",":
            j = i + 1
            while j < len(cleaned) and cleaned[j].isspace():
                j += 1
            if j < len(cleaned) and cleaned[j] in "}]":
                i += 1
                continue
        result.append(char)
        i += 1
    return "".join(result)

# -*- coding: utf-8 -*-
"""把主机发来的一整段连接信息，解析成地址、端口和连接码。"""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass


@dataclass
class ConnectionInfo:
    host: str
    port: str
    code: str


# 地址标签优先。路径里也可能出现“地址”二字，所以标签只用于加权，不直接决定结果。
_LABEL_RE = re.compile(r"(?:连接地址|主机地址|服务器地址|地址|Host|Address)\s*[:：]", re.I)

# 连接码仍是 6 位数字；自定义长度的码可在高级设置里手填。
_CODE_RE = re.compile(r"(?:连接码|验证码|code|密码)\s*[:：]?\s*(\d{6})", re.I)
_ANY_CODE_RE = re.compile(r"(?<!\d)(\d{6})(?!\d)")

_BRACKET_V6_RE = re.compile(
    r"\[([0-9A-Fa-f:.]+)\](?::(\d{1,5}))?"
)
_IPV4_RE = re.compile(
    r"(?<![\w.])((?:\d{1,3}\.){3}\d{1,3})(?::(\d{1,5}))?(?![\w.])"
)
# 只把“至少两段、末段是字母”的串当域名；这能排除 v4.1、1.2 这类版本号。
_DOMAIN_RE = re.compile(
    r"(?<![\w.-])("
    r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+"
    r"[A-Za-z]{2,63}"
    r")(?::(\d{1,5}))?(?![\w.-])"
)
_LOCALHOST_RE = re.compile(r"(?<![\w.-])(localhost)(?::(\d{1,5}))?(?![\w.-])", re.I)

_FILE_SUFFIXES = (
    ".exe", ".dll", ".json", ".ini", ".cfg", ".conf", ".toml", ".yaml", ".yml",
    ".bat", ".cmd", ".ps1", ".py", ".txt", ".log", ".md", ".zip", ".7z", ".rar",
    ".png", ".jpg", ".jpeg", ".gif", ".db", ".tmp", ".bak", ".receiving",
)


@dataclass
class _Candidate:
    host: str
    port: str
    score: int
    start: int


def _label_ends(text: str) -> list[int]:
    return [match.end() for match in _LABEL_RE.finditer(text)]


def _near_label(text: str, start: int) -> bool:
    # 真实地址通常紧跟在“连接地址：”后面；路径里的版本号/文件名不会得到这个加权。
    return any(0 <= start - end <= 500 for end in _label_ends(text))


def _has_path_prefix(text: str, start: int) -> bool:
    prefix = text[max(0, start - 4):start]
    if prefix.endswith(("\\", "/")):
        return True
    # D:\ 或 C:/ 这样的盘符前缀
    return bool(re.search(r"[A-Za-z]:[\\/]$", prefix))


def _looks_like_file(host: str) -> bool:
    lower = host.lower()
    return any(lower.endswith(suffix) for suffix in _FILE_SUFFIXES)


def _clean_port(raw: str | None) -> str:
    if not raw:
        return ""
    try:
        value = int(raw)
    except ValueError:
        return ""
    return str(value) if 1 <= value <= 65535 else ""


def _add(
    candidates: list[_Candidate],
    text: str,
    host: str,
    port: str | None,
    start: int,
    base_score: int,
) -> None:
    host = (host or "").strip().strip("[]")
    if not host or host == "0.0.0.0" or _looks_like_file(host):
        return
    if _has_path_prefix(text, start):
        return

    port = _clean_port(port)
    score = base_score
    if port:
        score += 30
    if _near_label(text, start):
        score += 100
    candidates.append(_Candidate(host=host, port=port, score=score, start=start))


def _collect(text: str) -> list[_Candidate]:
    candidates: list[_Candidate] = []

    for match in _BRACKET_V6_RE.finditer(text):
        host = match.group(1)
        try:
            ipaddress.IPv6Address(host)
        except ValueError:
            continue
        _add(candidates, text, host, match.group(2), match.start(), 45)

    for match in _IPV4_RE.finditer(text):
        host = match.group(1)
        try:
            ipaddress.IPv4Address(host)
        except ValueError:
            continue
        _add(candidates, text, host, match.group(2), match.start(), 50)

    for match in _LOCALHOST_RE.finditer(text):
        # localhost 只在本机测试有意义；有端口或靠近地址标签时才接受。
        if not match.group(2) and not _near_label(text, match.start()):
            continue
        _add(candidates, text, match.group(1), match.group(2), match.start(), 10)

    for match in _DOMAIN_RE.finditer(text):
        _add(candidates, text, match.group(1), match.group(2), match.start(), 20)

    return candidates


def parse_connection_text(text: str, default_port: str = "64542") -> ConnectionInfo | None:
    """从聊天里复制来的整段文字中提取连接信息；找不到地址返回 None。"""
    text = (text or "").strip()
    if not text:
        return None

    candidates = _collect(text)
    if not candidates:
        return None

    # 分数优先；同分时保留更靠前的地址，贴近“主机发来的第一行”这一使用习惯。
    best = max(candidates, key=lambda item: (item.score, -item.start))
    port = best.port or default_port

    code = ""
    match = _CODE_RE.search(text)
    if match:
        code = match.group(1)
    else:
        match = _ANY_CODE_RE.search(text)
        if match:
            code = match.group(1)
    return ConnectionInfo(host=best.host, port=port, code=code)

# -*- coding: utf-8 -*-
"""帧协议、哈希与连接码挑战应答。两端共用，不依赖界面。"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import socket
import struct
from typing import BinaryIO, Callable

PROTO_VERSION = 2
APP_VERSION = "1.0.0"

MAX_HEADER = 64 * 1024
MAX_BODY = 64 * 1024 * 1024
CHUNK = 256 * 1024


class ProtocolError(Exception):
    """帧格式或长度不合法。"""


def recv_exact(sock: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(min(CHUNK, n - len(buf)))
        if not chunk:
            raise ConnectionError("连接被对方关闭")
        buf.extend(chunk)
    return bytes(buf)


def send_frame(sock: socket.socket, header: dict, body: bytes = b"") -> None:
    hb = json.dumps(header, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if not hb or len(hb) > MAX_HEADER:
        raise ProtocolError("协议头过长")
    if len(body) > MAX_BODY:
        raise ProtocolError("数据包过大")
    sock.sendall(struct.pack(">II", len(hb), len(body)))
    sock.sendall(hb)
    if body:
        sock.sendall(body)


def recv_frame(sock: socket.socket, *, allow_body: bool = False) -> tuple[dict, bytes]:
    hlen, blen = struct.unpack(">II", recv_exact(sock, 8))
    if hlen <= 0 or hlen > MAX_HEADER:
        raise ProtocolError("协议头长度异常")
    if blen > MAX_BODY:
        raise ProtocolError("数据包过大")
    if blen and not allow_body:
        # 控制帧不应该带二进制体；直接拒绝，避免恶意长度导致无谓的内存分配。
        raise ProtocolError("控制帧不应携带数据")
    header = json.loads(recv_exact(sock, hlen).decode("utf-8"))
    if not isinstance(header, dict):
        raise ProtocolError("协议头不是对象")
    body = recv_exact(sock, blen) if blen else b""
    return header, body


def recv_stream_header(sock: socket.socket) -> tuple[dict, int]:
    """只读帧头，返回 (header, body_len)，body 留给调用方流式读取。"""
    hlen, blen = struct.unpack(">II", recv_exact(sock, 8))
    if hlen <= 0 or hlen > MAX_HEADER:
        raise ProtocolError("协议头长度异常")
    if blen > MAX_BODY:
        raise ProtocolError("数据包过大")
    header = json.loads(recv_exact(sock, hlen).decode("utf-8"))
    if not isinstance(header, dict):
        raise ProtocolError("协议头不是对象")
    return header, blen


def send_stream_frame(
    sock: socket.socket,
    header: dict,
    fileobj: BinaryIO,
    size: int,
    progress: Callable[[int, int], None] | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> None:
    """发送一个带二进制体的帧，边读边发，不把整个文件读进内存。"""
    if size < 0 or size > MAX_BODY:
        raise ProtocolError("文件大小超出协议限制")
    header = dict(header)
    header["size"] = size
    hb = json.dumps(header, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if not hb or len(hb) > MAX_HEADER:
        raise ProtocolError("协议头过长")
    sock.sendall(struct.pack(">II", len(hb), size))
    sock.sendall(hb)
    sent = 0
    while sent < size:
        if cancelled and cancelled():
            raise InterruptedError("传输已取消")
        chunk = fileobj.read(min(CHUNK, size - sent))
        if not chunk:
            raise ProtocolError("文件长度不足")
        sock.sendall(chunk)
        sent += len(chunk)
        if progress:
            progress(sent, size)


def recv_body_to_file(
    sock: socket.socket,
    body_len: int,
    path: str,
    progress: Callable[[int, int], None] | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> str:
    """把帧体流式写入文件，返回 SHA256。"""
    h = hashlib.sha256()
    done = 0
    with open(path, "wb") as f:
        while done < body_len:
            if cancelled and cancelled():
                raise InterruptedError("传输已取消")
            chunk = sock.recv(min(CHUNK, body_len - done))
            if not chunk:
                raise ConnectionError("连接被对方关闭")
            f.write(chunk)
            h.update(chunk)
            done += len(chunk)
            if progress:
                progress(done, body_len)
        f.flush()
        os.fsync(f.fileno())
    return h.hexdigest()


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


def new_nonce() -> str:
    return secrets.token_hex(16)


def make_mac(code: str, nonce: str, action: str, profile_id: str = "") -> str:
    msg = f"{nonce}|{action}|{profile_id}".encode("utf-8")
    return hmac.new(code.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def check_mac(code: str, nonce: str, action: str, profile_id: str, mac: str) -> bool:
    if not code or not mac:
        return False
    expected = make_mac(code, nonce, action, profile_id)
    try:
        return hmac.compare_digest(expected.encode("ascii"), mac.encode("ascii"))
    except (UnicodeEncodeError, AttributeError):
        return False


def gen_connect_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"

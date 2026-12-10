# -*- coding: utf-8 -*-
"""上传 / 回传共用的传输引擎。网络线程不直接碰 Tk。"""

from __future__ import annotations

import ipaddress
import json
import os
import socket
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable

from . import profiles, winproc
from .i18n import tr
from .protocol import (
    APP_VERSION,
    MAX_BODY,
    PROTO_VERSION,
    check_mac,
    make_mac,
    new_nonce,
    ProtocolError,
    recv_body_to_file,
    recv_frame,
    recv_stream_header,
    send_frame,
    send_stream_frame,
    sha256_file,
)

MAX_CONNS = 4
MODE_RECEIVE = "receive"
MODE_SERVE = "serve"


@dataclass
class Result:
    ok: bool
    code: str = "OK"
    message: str = ""
    data: dict = field(default_factory=dict)


class TransferError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _net_error(exc: Exception) -> TransferError:
    if isinstance(exc, ProtocolError):
        return TransferError("PROTOCOL", tr("对面不是本程序（地址或端口可能填错）"))
    if isinstance(exc, json.JSONDecodeError):
        return TransferError("PROTOCOL", tr("对面不是本程序（地址或端口可能填错）"))
    if isinstance(exc, UnicodeDecodeError):
        return TransferError("PROTOCOL", tr("对面不是本程序（地址或端口可能填错）"))
    if isinstance(exc, (socket.timeout, TimeoutError)):
        return TransferError("TIMEOUT", tr("连接超时：主机未监听、端口转发或内网穿透未连通，或 IP/端口不正确"))
    if isinstance(exc, ConnectionRefusedError):
        return TransferError("REFUSED", tr("连接被拒绝：对面程序未启动，或端口不对"))
    if isinstance(exc, socket.gaierror):
        return TransferError("DNS", tr("地址解析失败，请检查 IP / 域名"))
    return TransferError("NETWORK", tr(f"网络错误：{exc}"))


def _connect(ip: str, port: int, timeout: float = 10.0) -> socket.socket:
    try:
        sock = socket.create_connection((ip, int(port)), timeout=timeout)
    except Exception as exc:
        raise _net_error(exc)
    sock.settimeout(15.0)
    return sock


def _hello(
    sock: socket.socket,
    action: str,
    profile_id: str,
    code: str,
    extra: dict | None = None,
) -> None:
    send_frame(sock, {
        "type": "hello",
        "v": PROTO_VERSION,
        "action": action,
        "profile_id": profile_id,
        "client_version": APP_VERSION,
    })
    resp, _ = recv_frame(sock)
    if not resp.get("ok"):
        raise TransferError(resp.get("code", "ERROR"), resp.get("message") or tr("对方拒绝了连接"))
    if resp.get("stage") != "challenge":
        raise TransferError("PROTOCOL", tr("对方响应格式不对"))
    nonce = str(resp.get("nonce") or "")
    if not nonce:
        raise TransferError("PROTOCOL", tr("对方没有返回挑战随机数"))
    if resp.get("auth_required") and not code:
        raise TransferError("AUTH", tr("对方启用了连接码，请先填写连接码"))
    mac = make_mac(code, nonce, action, profile_id) if resp.get("auth_required") else ""
    request = {
        "type": "request",
        "v": PROTO_VERSION,
        "action": action,
        "profile_id": profile_id,
        "mac": mac,
    }
    if extra:
        request.update(extra)
    send_frame(sock, request)


def _result_from(resp: dict) -> Result:
    return Result(
        ok=bool(resp.get("ok")),
        code=str(resp.get("code") or ("OK" if resp.get("ok") else "ERROR")),
        message=str(resp.get("message") or ""),
        data=resp,
    )


# ---------------------------------------------------------------- 客机 / 加入端
def ping(ip: str, port: int, code: str = "", timeout: float = 8.0) -> Result:
    try:
        sock = _connect(ip, port, timeout)
    except TransferError as exc:
        return Result(False, exc.code, exc.message)
    try:
        _hello(sock, "ping", "", code)
        resp, _ = recv_frame(sock)
        return _result_from(resp)
    except TransferError as exc:
        return Result(False, exc.code, exc.message)
    except Exception as exc:
        err = _net_error(exc)
        return Result(False, err.code, err.message)
    finally:
        try:
            sock.close()
        except OSError:
            pass


def upload(
    ip: str,
    port: int,
    code: str,
    path: str,
    profile_id: str,
    progress: Callable[[int, int], None] | None = None,
    cancelled: threading.Event | None = None,
) -> Result:
    if not os.path.isfile(path):
        return Result(False, "NO_FILE", tr("本地存档文件不存在"))
    try:
        size = os.path.getsize(path)
        if size <= 0 or size > MAX_BODY:
            return Result(False, "BAD_SIZE", tr("存档大小超出限制"))
        digest = sha256_file(path)
    except OSError as exc:
        return Result(False, "NO_FILE", tr(f"读取本地存档失败：{exc}"))

    try:
        sock = _connect(ip, port, 10.0)
    except TransferError as exc:
        return Result(False, exc.code, exc.message)

    try:
        _hello(sock, "upload", profile_id, code, extra={
            "filename": profile_id + ".json",
            "size": size,
            "sha256": digest,
        })
        ready, _ = recv_frame(sock)
        if not ready.get("ok"):
            return _result_from(ready)

        sock.settimeout(90.0)
        with open(path, "rb") as f:
            send_stream_frame(
                sock,
                {"type": "file", "sha256": digest, "profile_id": profile_id},
                f,
                size,
                progress=progress,
                cancelled=(cancelled.is_set if cancelled else None),
            )
        resp, _ = recv_frame(sock)
        return _result_from(resp)
    except InterruptedError:
        return Result(False, "CANCELLED", tr("已取消上传"))
    except TransferError as exc:
        return Result(False, exc.code, exc.message)
    except Exception as exc:
        err = _net_error(exc)
        return Result(False, err.code, err.message)
    finally:
        try:
            sock.close()
        except OSError:
            pass


def download(
    ip: str,
    port: int,
    code: str,
    profile_id: str,
    dest_dir: str,
    progress: Callable[[int, int], None] | None = None,
    cancelled: threading.Event | None = None,
    confirm_meta: Callable[[dict], bool] | None = None,
    make_backup: bool = True,
    protect_newer_local: bool = False,
) -> Result:
    if not profiles.safe_profile_id(profile_id):
        return Result(False, "BAD_NAME", tr("玩家 ID 格式不合法"))
    if not os.path.isdir(dest_dir):
        return Result(False, "NO_DIR", tr("本机存档目录不存在"))

    try:
        sock = _connect(ip, port, 10.0)
    except TransferError as exc:
        return Result(False, exc.code, exc.message)

    try:
        _hello(sock, "download", profile_id, code)
        sock.settimeout(180.0)
        meta, _ = recv_frame(sock)
        if not meta.get("ok"):
            return _result_from(meta)
        size = meta.get("size")
        remote_hash = str(meta.get("sha256") or "")
        if not isinstance(size, int) or not 0 < size <= MAX_BODY or len(remote_hash) != 64:
            return Result(False, "PROTOCOL", tr("对面返回的元信息不合法"))

        target = os.path.join(dest_dir, profile_id + ".json")
        original_target = target
        conflict = False
        remote_mtime = meta.get("mtime")
        if (
            protect_newer_local
            and isinstance(remote_mtime, (int, float))
            and os.path.isfile(target)
        ):
            try:
                local_mtime = os.path.getmtime(target)
            except OSError:
                local_mtime = 0.0
            # 主机档明显更旧时，不覆盖本机进度，另存一份让玩家自己决定。
            # 但若本机文件与主机档内容完全相同，说明上次可能只是丢了最终回执，
            # 此时不应误报“本机较新”并把同一份存档再另存一次。
            if local_mtime > float(remote_mtime) + 60:
                same_content = False
                try:
                    same_content = sha256_file(target).lower() == remote_hash.lower()
                except OSError:
                    same_content = False
                if not same_content:
                    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
                    # 不把冲突副本写进 profiles 根目录：SPT 会扫描根目录下的
                    # *.json，额外的玩家档可能被当成新存档加载。
                    target = os.path.join(
                        profiles.backup_root(dest_dir), "conflicts",
                        f"{profile_id}.remote-{stamp}.json",
                    )
                    conflict = True

        if confirm_meta and not confirm_meta(meta):
            send_frame(sock, {"type": "cancel"})
            return Result(False, "CANCELLED", tr("已取消拉取"))

        if conflict:
            try:
                os.makedirs(os.path.dirname(target), exist_ok=True)
            except OSError as exc:
                return Result(False, "NO_DIR", tr("无法创建备份目录：") + str(exc))

        send_frame(sock, {"type": "ready"})
        header, blen = recv_stream_header(sock)
        if header.get("type") != "file" or blen != size:
            return Result(False, "PROTOCOL", tr("对面发来的文件长度不对"))

        sock.settimeout(180.0)
        temp = target + ".receiving"
        try:
            digest = recv_body_to_file(
                sock, blen, temp, progress=progress,
                cancelled=(cancelled.is_set if cancelled else None),
            )
        except Exception:
            try:
                os.remove(temp)
            except OSError:
                pass
            raise

        if digest.lower() != remote_hash.lower():
            try:
                os.remove(temp)
            except OSError:
                pass
            return Result(False, "HASH_MISMATCH", tr("SHA256 不一致，文件可能损坏；本机旧档未动"))

        valid, vcode, vmsg = profiles.validate_file(temp, profile_id)
        if not valid:
            try:
                os.remove(temp)
            except OSError:
                pass
            return Result(False, vcode, vmsg)

        try:
            backup = profiles.replace_with_temp(temp, target, make_backup=make_backup)
        except Exception:
            try:
                os.remove(temp)
            except OSError:
                pass
            raise
        try:
            sock.settimeout(5.0)
            recv_frame(sock)
        except Exception:
            pass
        return Result(True, "OK", tr("拉取成功"), {
            "profile_id": profile_id,
            "path": target,
            "original_path": original_target,
            "backup": backup or "",
            "size": size,
            "sha256": digest,
            "conflict": conflict,
        })
    except InterruptedError:
        return Result(False, "CANCELLED", tr("已取消拉取"))
    except TransferError as exc:
        return Result(False, exc.code, exc.message)
    except Exception as exc:
        err = _net_error(exc)
        return Result(False, err.code, err.message)
    finally:
        try:
            sock.close()
        except OSError:
            pass


# ---------------------------------------------------------------- 开服端 / 接收端
class TransferServer:
    """一个监听端口，按模式接受 upload 或 download。"""

    def __init__(
        self,
        get_profile_dir: Callable[[], str],
        get_mode: Callable[[], str],
        log: Callable[[str, str], None],
        on_event: Callable[[dict], None] | None = None,
        ask_download: Callable[[dict], bool] | None = None,
        max_conns: int = MAX_CONNS,
        get_code: Callable[[], str] | None = None,
    ):
        self.get_profile_dir = get_profile_dir
        # 协议层保留 mac 兼容字段；熟人圈子不再提供连接码入口，默认恒为空。
        self.get_code = get_code or (lambda: "")
        self.get_mode = get_mode
        self.log = log
        self.on_event = on_event
        self.ask_download = ask_download
        self._sem = threading.Semaphore(max_conns)
        # 上传锁按玩家 ID 细化：不同队友可同时上传，同一玩家仍串行，
        # 避免两份写同一 <id>.json 互相覆盖。
        self._profile_locks: dict[str, threading.Lock] = {}
        self._locks_guard = threading.Lock()
        self._active_uploads = 0
        self._active_guard = threading.Lock()
        self._sock: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._running = False
        self._conns: set[socket.socket] = set()
        self._conn_lock = threading.Lock()
        self.port: int | None = None
        self.bind_host: str | None = None

    @property
    def running(self) -> bool:
        return self._running

    @property
    def uploading(self) -> bool:
        """是否有任意玩家正在上传；用于避免开服/散场时截断传输。"""
        with self._active_guard:
            return self._active_uploads > 0

    def _profile_lock(self, profile_id: str) -> threading.Lock:
        with self._locks_guard:
            lock = self._profile_locks.get(profile_id)
            if lock is None:
                lock = threading.Lock()
                self._profile_locks[profile_id] = lock
            return lock

    def _enter_upload(self) -> None:
        with self._active_guard:
            self._active_uploads += 1

    def _exit_upload(self) -> None:
        with self._active_guard:
            self._active_uploads = max(0, self._active_uploads - 1)

    def _cleanup_leftovers(self) -> None:
        directory = str(self.get_profile_dir() or "").strip()
        if not directory or not os.path.isdir(directory):
            return
        removed = 0
        try:
            for name in os.listdir(directory):
                if name.lower().endswith(".receiving"):
                    try:
                        os.remove(os.path.join(directory, name))
                        removed += 1
                    except OSError:
                        pass
        except OSError:
            return
        if removed:
            self.log("info", f"清理残留临时文件 {removed} 个（*.receiving）")

    def start(self, port: int = 0, bind_host: str = "127.0.0.1") -> None:
        if self._running:
            return
        self._cleanup_leftovers()
        try:
            address = ipaddress.ip_address(bind_host)
        except ValueError:
            address = None
        family = socket.AF_INET6 if address and address.version == 6 else socket.AF_INET
        sock = socket.socket(family, socket.SOCK_STREAM)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            if family == socket.AF_INET6:
                try:
                    # :: 作为双栈监听；具体 IPv6 地址只接受 IPv6。
                    v6only = 0 if bind_host == "::" else 1
                    sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, v6only)
                except OSError:
                    pass
            sock.bind((bind_host, int(port)))
            sock.listen(16)
            sock.settimeout(1.0)
        except OSError:
            sock.close()
            raise
        self._sock = sock
        self.port = sock.getsockname()[1]
        self.bind_host = bind_host
        self._running = True
        self._thread = threading.Thread(target=self._accept_loop, args=(sock,), daemon=True)
        try:
            self._thread.start()
        except Exception:
            self._running = False
            self._sock = None
            self.port = None
            self.bind_host = None
            try:
                sock.close()
            except OSError:
                pass
            raise

    def stop(self) -> None:
        self._running = False
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None
        with self._conn_lock:
            conns = list(self._conns)
        for conn in conns:
            try:
                conn.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                conn.close()
            except OSError:
                pass
        self.port = None
        self.bind_host = None
        # 停止监听后清掉上次中断留下的临时文件；活动连接已全部关闭，
        # 不会误删正在写入的新传输。
        self._cleanup_leftovers()

    def _accept_loop(self, listener: socket.socket) -> None:
        # 只 accept 启动时传进来的这个 socket。停止后立刻重启时，旧线程
        # 即使刚从 timeout 中醒来，也不会误用新 socket。
        while self._running and self._sock is listener:
            try:
                conn, addr = listener.accept()
            except socket.timeout:
                continue
            except OSError:
                break

            if not self._running or self._sock is not listener:
                try:
                    conn.close()
                except OSError:
                    pass
                continue

            if not self._sem.acquire(blocking=False):
                try:
                    conn.settimeout(5)
                    send_frame(conn, {
                        "ok": False, "code": "BUSY",
                        "message": tr("对面连接数过多，请稍后再试"), "v": PROTO_VERSION,
                    })
                except OSError:
                    pass
                finally:
                    try:
                        conn.close()
                    except OSError:
                        pass
                continue

            conn.settimeout(20.0)
            with self._conn_lock:
                self._conns.add(conn)
            try:
                threading.Thread(target=self._handle, args=(conn, addr), daemon=True).start()
            except Exception:
                with self._conn_lock:
                    self._conns.discard(conn)
                try:
                    conn.close()
                except OSError:
                    pass
                self._sem.release()

    def _handle(self, conn: socket.socket, addr) -> None:
        ip = addr[0]
        try:
            hello, _ = recv_frame(conn)
            if hello.get("v") != PROTO_VERSION:
                client_version = str(hello.get("client_version") or "未知")
                self._log_version_mismatch(ip, client_version)
                self._send_error(
                    conn, "VERSION",
                    f"两端程序版本不一致：本机 {APP_VERSION}，对方 {client_version}；请使用同一版本的超级地狱传",
                )
                return
            action = str(hello.get("action") or "")
            profile_id = str(hello.get("profile_id") or "")
            if action not in ("ping", "upload", "download"):
                self._send_error(conn, "BAD_ACTION", "未知的请求类型")
                return

            code = self.get_code() or ""
            nonce = new_nonce()
            send_frame(conn, {
                "ok": True, "stage": "challenge", "nonce": nonce,
                "auth_required": bool(code), "server_version": APP_VERSION,
                "v": PROTO_VERSION,
            })

            req, _ = recv_frame(conn)
            if req.get("type") != "request" or req.get("action") != action:
                self._send_error(conn, "PROTOCOL", "握手顺序不对")
                return
            if str(req.get("profile_id") or "") != profile_id:
                self._send_error(conn, "PROTOCOL", "玩家 ID 在握手中被改动")
                return
            if code and not check_mac(code, nonce, action, profile_id, str(req.get("mac") or "")):
                self.log("err", f"{ip} 连接码错误，已拒绝")
                # 轻微延迟，降低无脑扫 6 位码的速率；不做账号锁定，避免误伤同隧道队友
                time.sleep(0.35)
                self._send_error(conn, "AUTH", "连接码错误")
                return

            if action == "ping":
                self._handle_ping(conn, ip)
            elif action == "upload":
                self._handle_upload(conn, ip, profile_id, req)
            else:
                self._handle_download(conn, ip, profile_id)
        except Exception as exc:
            # 详细异常只写主机日志，不外发给对端：原始文本可能含本机路径。
            self.log("err", f"{ip} 处理失败：{exc}")
            try:
                self._send_error(conn, "ERROR", "接收端处理失败，请查看主机日志")
            except OSError:
                pass
        finally:
            with self._conn_lock:
                self._conns.discard(conn)
            try:
                conn.close()
            except OSError:
                pass
            self._sem.release()

    def _log_version_mismatch(self, ip: str, client_version: str) -> None:
        """版本不一致只记日志，不弹窗；让对端界面显示双方版本号。"""
        self.log("warn", f"{ip} 协议版本不一致（本机协议 {PROTO_VERSION} / 程序 {APP_VERSION}，"
                         f"对方程序 {client_version}），已拒绝")

    def _send_error(self, conn: socket.socket, code: str, message: str) -> None:
        try:
            send_frame(conn, {"ok": False, "code": code, "message": tr(message), "v": PROTO_VERSION})
        except Exception:
            pass

    def _handle_ping(self, conn: socket.socket, ip: str) -> None:
        note = ""
        hit = winproc.server_running()
        if hit:
            note = tr(f"本机 {hit} 正在运行，上传/回传前请先关闭 SPT 服务器 / FIKA")
        self.log("info", f"{ip} 连通测试通过")
        send_frame(conn, {
            "ok": True, "code": "OK", "message": tr("连通正常"), "note": note,
            "mode": self.get_mode(), "v": PROTO_VERSION, "server_version": APP_VERSION,
        })

    def _handle_upload(self, conn: socket.socket, ip: str, profile_id: str, req: dict) -> None:
        if self.get_mode() != MODE_RECEIVE:
            self._send_error(conn, "MODE", "对面当前是回传模式，不接收上传")
            return
        filename = str(req.get("filename") or "")
        digest = str(req.get("sha256") or "").strip().lower()
        size = req.get("size")
        if not profiles.safe_profile_id(profile_id) or filename != profile_id + ".json":
            self._send_error(conn, "BAD_NAME", "文件名或玩家 ID 非法")
            return
        if not isinstance(size, int) or isinstance(size, bool) or not 0 < size <= MAX_BODY:
            self._send_error(conn, "BAD_SIZE", "文件大小非法")
            return
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            self._send_error(conn, "BAD_HASH", "哈希格式非法")
            return
        if profile_id.casefold() != filename[:-5].casefold():
            self._send_error(conn, "ID_MISMATCH", "文件名与玩家 ID 不一致")
            return

        directory = str(self.get_profile_dir() or "").strip()
        if not directory or not os.path.isdir(directory):
            self._send_error(conn, "NO_DIR", "接收端未配置有效的存档目录")
            return
        hit = winproc.server_running()
        if hit:
            self._send_error(conn, "HOST_RUNNING", f"本机 {hit} 正在运行，请关闭 SPT 服务器 / FIKA 后重试")
            return
        # 同一玩家串行，不同玩家并发：锁粒度是 profile_id 而非全局。
        profile_lock = self._profile_lock(profile_id)
        if not profile_lock.acquire(blocking=False):
            self._send_error(conn, "BUSY", "这名玩家的存档正在接收中，请稍后再试")
            return
        self._enter_upload()

        target = os.path.join(directory, profile_id + ".json")
        temp = target + ".receiving"
        try:
            self.log("info", f"{ip} 开始收档 {filename}（{_fmt_size(size)}）")
            send_frame(conn, {"ok": True, "stage": "ready", "v": PROTO_VERSION})

            sock_file_header, blen = recv_stream_header(conn)
            if sock_file_header.get("type") != "file" or blen != size:
                self._send_error(conn, "PROTOCOL", "文件帧长度不对")
                return

            conn.settimeout(90.0)
            local_hash = recv_body_to_file(conn, blen, temp)

            if local_hash.lower() != digest:
                self.log("err", f"{ip} {profile_id} 哈希不一致，未写入")
                self._send_error(conn, "HASH_MISMATCH", "SHA256 不一致，存档可能已损坏，本机未写入")
                return

            valid, vcode, vmsg = profiles.validate_file(temp, profile_id)
            if not valid:
                self.log("err", f"{ip} {profile_id} 内容校验失败：{vmsg}")
                self._send_error(conn, vcode, vmsg)
                return

            existed = os.path.isfile(target)
            backup = profiles.replace_with_temp(temp, target, make_backup=True)
            action = "覆盖" if existed else "新建"
            self.log("ok", f"接收成功 · {ip} · 玩家 {profile_id} · {action} · {_fmt_size(size)}")
            send_frame(conn, {
                "ok": True, "code": "OK", "message": tr("上传成功"),
                "action": action, "backup": backup or "", "sha256": local_hash,
                "v": PROTO_VERSION,
            })
            self._emit({
                "kind": "upload", "ip": ip, "profile_id": profile_id,
                "filename": filename, "action": action, "size": size,
                "time": _now(), "ok": True,
            })
        finally:
            if os.path.isfile(temp):
                try:
                    os.remove(temp)
                except OSError:
                    pass
            self._exit_upload()
            profile_lock.release()

    def _handle_download(self, conn: socket.socket, ip: str, profile_id: str) -> None:
        if self.get_mode() != MODE_SERVE:
            self._send_error(conn, "MODE", "对面当前是收档模式，不提供回传")
            return
        if not profiles.safe_profile_id(profile_id):
            self._send_error(conn, "BAD_NAME", "玩家 ID 非法")
            return
        directory = str(self.get_profile_dir() or "").strip()
        target = os.path.join(directory, profile_id + ".json") if directory else ""
        if not directory or not os.path.isdir(directory):
            self._send_error(conn, "NO_DIR", "接收端未配置有效的存档目录")
            return
        if not os.path.isfile(target):
            self._send_error(conn, "NO_FILE", "本机没有这个玩家的存档")
            return
        hit = winproc.server_running()
        if hit:
            self._send_error(conn, "HOST_RUNNING", f"本机 {hit} 正在运行，请关闭 SPT 服务器 / FIKA 后再回传")
            return

        size = os.path.getsize(target)
        if size <= 0 or size > MAX_BODY:
            self._send_error(conn, "BAD_SIZE", "存档大小异常")
            return
        digest = sha256_file(target)
        mtime = os.path.getmtime(target)
        info = {
            "profile_id": profile_id, "filename": profile_id + ".json",
            "size": size, "sha256": digest, "mtime": mtime, "ip": ip,
        }
        if self.ask_download and not self.ask_download(info):
            self.log("warn", f"{ip} 请求回传 {profile_id}，已拒绝")
            self._send_error(conn, "DENIED", "主机拒绝了这次回传")
            return

        self.log("info", f"{ip} 开始回传 {profile_id}.json（{_fmt_size(size)}）")
        conn.settimeout(180.0)
        send_frame(conn, {
            "ok": True, "stage": "meta", "size": size, "sha256": digest,
            "mtime": mtime, "filename": profile_id + ".json", "v": PROTO_VERSION,
        })
        req, _ = recv_frame(conn)
        if req.get("type") == "cancel":
            self.log("info", f"{ip} 取消了回传 {profile_id}")
            return
        if req.get("type") != "ready":
            self._send_error(conn, "PROTOCOL", "客户端没有准备好接收")
            return

        conn.settimeout(180.0)
        with open(target, "rb") as f:
            send_stream_frame(conn, {"type": "file", "sha256": digest}, f, size)
        send_frame(conn, {"ok": True, "code": "OK", "message": tr("回传完成"), "v": PROTO_VERSION})
        self.log("ok", f"回传成功 · {ip} · 玩家 {profile_id} · {_fmt_size(size)}")
        self._emit({
            "kind": "download", "ip": ip, "profile_id": profile_id,
            "filename": profile_id + ".json", "action": "回传", "size": size,
            "time": _now(), "ok": True,
        })

    def _emit(self, event: dict) -> None:
        if self.on_event:
            try:
                self.on_event(event)
            except Exception:
                pass


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _fmt_size(num: int) -> str:
    if num < 1024:
        return f"{num} B"
    if num < 1024 * 1024:
        return f"{num / 1024:.1f} KB"
    return f"{num / 1024 / 1024:.2f} MB"

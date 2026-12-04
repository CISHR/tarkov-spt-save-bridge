# -*- coding: utf-8 -*-
"""开服端面板：接收上传、提供回传、启动服务器。"""

from __future__ import annotations

import os
import queue
import shutil
import socket
import subprocess
import tempfile
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .. import winproc
from ..config import Config, ensure_host_code, save_config
from ..i18n import tr
from ..profiles import read_profile
from ..transfer import MODE_RECEIVE, MODE_SERVE, TransferServer
from .widgets import Lamp, ToggleSwitch, fmt_size, localize_tree, open_folder


class HostPanel(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.root = app.root
        self.cfg: Config = app.cfg
        self._q: queue.Queue = queue.Queue()
        self._alive = True
        self._server_proc: subprocess.Popen | None = None
        self._server_poll_job: str | None = None
        self._team: dict[str, str] = {}
        self._mode = MODE_RECEIVE
        # 网络线程只读这些普通字段，绝不直接访问 Tk 变量。
        self._profile_dir_snapshot = ""
        self._code_snapshot = ""

        self.server = TransferServer(
            get_profile_dir=lambda: self._profile_dir_snapshot,
            get_code=lambda: self._code_snapshot,
            get_mode=lambda: self._mode,
            log=self._log_threadsafe,
            on_event=self._event_threadsafe,
            ask_download=self._ask_download,
        )

        self._build()
        self._load()
        localize_tree(self)
        self.root.after(80, self._drain)

    # ---------------- UI
    def _build(self) -> None:
        outer = ttk.Frame(self, padding=14)
        outer.pack(fill="both", expand=True)

        # 配置
        box = ttk.LabelFrame(outer, text=" 监听与存档 ", padding=10)
        box.pack(fill="x")

        row = ttk.Frame(box)
        row.pack(fill="x")
        ttk.Label(row, text="存档目录").pack(side="left")
        self.var_dir = tk.StringVar()
        self.ent_dir = ttk.Entry(row, textvariable=self.var_dir)
        self.ent_dir.pack(side="left", fill="x", expand=True, padx=(8, 6))
        ttk.Button(row, text="浏览…", width=8, command=self._browse_dir).pack(side="left")
        ttk.Button(row, text="打开", width=6, command=self._open_dir).pack(side="left", padx=(6, 0))

        row2 = ttk.Frame(box)
        row2.pack(fill="x", pady=(8, 0))
        ttk.Label(row2, text="监听端口").pack(side="left")
        self.var_port = tk.StringVar()
        self.ent_port = ttk.Entry(row2, textvariable=self.var_port, width=8)
        self.ent_port.pack(side="left", padx=(8, 16))
        ttk.Label(row2, text="IP").pack(side="left")
        self.var_ip = tk.StringVar()
        self.ent_ip = ttk.Entry(row2, textvariable=self.var_ip, width=16)
        self.ent_ip.pack(side="left", padx=(8, 0))

        row3 = ttk.Frame(box)
        row3.pack(fill="x", pady=(8, 0))
        row3.columnconfigure(1, weight=1)
        row3.rowconfigure(0, minsize=32)
        self.var_auth = tk.BooleanVar(value=True)
        self.sw_auth = ToggleSwitch(row3, text="使用连接码", variable=self.var_auth,
                                    command=self._toggle_auth)
        self.sw_auth.grid(row=0, column=0, sticky="w")
        self.code_row = ttk.Frame(row3)
        self.code_row.grid(row=0, column=1, sticky="w", padx=(12, 0))
        self.code_inner = ttk.Frame(self.code_row)
        self.code_inner.pack(side="left", anchor="w")
        ttk.Label(self.code_inner, text="连接码").pack(side="left")
        self.var_code = tk.StringVar()
        self.ent_code = ttk.Entry(self.code_inner, textvariable=self.var_code, width=10)
        self.ent_code.pack(side="left", padx=(8, 6))
        ttk.Button(self.code_inner, text="换一个", width=8, command=self._regen_code).pack(
            side="left", padx=(6, 0))
        ttk.Button(self.code_row, text="复制连接", width=9, command=self._copy_connection).pack(
            side="left", padx=(8, 0))
        for var in (self.var_dir, self.var_code, self.var_auth):
            var.trace_add("write", lambda *_: self._snapshot_server_state())

        # 控制
        box2 = ttk.LabelFrame(outer, text=" 运行状态 ", padding=10)
        box2.pack(fill="x", pady=(10, 0))
        row5 = ttk.Frame(box2)
        row5.pack(fill="x")
        self.lamp = Lamp(row5)
        self.lamp.pack(side="left", padx=(2, 6))
        self.lbl_status = ttk.Label(row5, text="未开始接收", foreground="#6b7280")
        self.lbl_status.pack(side="left")

        row7 = ttk.Frame(box2)
        row7.pack(fill="x", pady=(8, 0))
        actions = ttk.Frame(row7)
        actions.pack(side="right")
        self.btn_receive = ttk.Button(actions, text="开始接收", width=10, command=self.toggle_receive)
        self.btn_receive.pack(side="left")
        self.btn_start_server = ttk.Button(actions, text="启动服务器", width=13, command=self.start_server,
                                           state="disabled")
        self.btn_start_server.pack(side="left", padx=(8, 0))
        self.btn_serve = ttk.Button(actions, text="散场", width=8, command=self.serve, state="disabled")
        self.btn_serve.pack(side="left", padx=(8, 0))

        # 队伍
        box3 = ttk.LabelFrame(outer, text=" 本次队伍 ", padding=8)
        box3.pack(fill="x", pady=(10, 0))
        self.lbl_team = ttk.Label(box3, text="已收 0 份", foreground="#374151")
        self.lbl_team.pack(anchor="w")
        self.tree = ttk.Treeview(box3, columns=("nick", "status", "time"), height=4)
        self.tree.heading("#0", text="玩家 ID")
        self.tree.heading("nick", text="昵称")
        self.tree.heading("status", text="状态")
        self.tree.heading("time", text="时间")
        self.tree.column("#0", width=260)
        self.tree.column("nick", width=120)
        self.tree.column("status", width=90)
        self.tree.column("time", width=150)
        self.tree.pack(fill="x", pady=(4, 0))

        # 服务器
        box4 = ttk.Frame(outer, padding=10)
        box4.pack(fill="x", pady=(10, 0))
        row6 = ttk.Frame(box4)
        row6.pack(fill="x")
        ttk.Label(row6, text="服务器路径").pack(side="left")
        self.var_server = tk.StringVar()
        self.ent_server = ttk.Entry(row6, textvariable=self.var_server)
        self.ent_server.pack(side="left", fill="x", expand=True, padx=(8, 6))
        ttk.Button(row6, text="浏览…", width=8, command=self._browse_server).pack(side="left")

        # 日志
        ttk.Label(outer, text="日志").pack(anchor="w", pady=(10, 4))
        self.txt = tk.Text(outer, height=4, state="disabled", font=("Consolas", 9),
                           background="#111827", foreground="#d1d5db", relief="flat")
        self.txt.pack(fill="both", expand=True)
        for tag, color in (("info", "#d1d5db"), ("ok", "#86efac"), ("warn", "#fbbf24"), ("err", "#fca5a5")):
            self.txt.tag_configure(tag, foreground=color)
        localize_tree(self)

    # ---------------- 配置
    def _snapshot_server_state(self) -> None:
        """只在 UI 线程调用；网络线程通过普通字段读取快照。"""
        self._profile_dir_snapshot = self.var_dir.get().strip().strip('"')
        self._code_snapshot = self.var_code.get().strip() if self.var_auth.get() else ""

    def _load(self) -> None:
        cfg = self.cfg
        self.var_dir.set(cfg.host_profile_dir)
        self.var_port.set(cfg.listen_port)
        self.var_ip.set(cfg.bind_host or "127.0.0.1")
        self.var_auth.set(cfg.auth_enabled)
        if cfg.auth_enabled and not cfg.connect_code:
            ensure_host_code(cfg)
            try:
                save_config(cfg)
            except Exception:
                pass
        self.var_code.set(cfg.connect_code)
        self.var_server.set(cfg.server_path)
        self._toggle_auth()
        self._mode = MODE_RECEIVE
        self._snapshot_server_state()

    def _sync(self) -> None:
        cfg = self.cfg
        cfg.host_profile_dir = self.var_dir.get().strip().strip('"')
        cfg.listen_port = self.var_port.get().strip()
        cfg.bind_host = self.var_ip.get().strip() or "127.0.0.1"
        cfg.auth_enabled = bool(self.var_auth.get())
        cfg.connect_code = self.var_code.get().strip()
        cfg.server_path = self.var_server.get().strip()
        if cfg.auth_enabled and not cfg.connect_code:
            ensure_host_code(cfg)
            self.var_code.set(cfg.connect_code)
        self._snapshot_server_state()

    # ---------------- 小动作
    def _toggle_auth(self) -> None:
        enabled = bool(self.var_auth.get())
        if enabled:
            self.code_inner.pack(side="left", anchor="w")
            self.ent_code.configure(state="normal")
            if not self.var_code.get().strip():
                self._regen_code()
        else:
            self.code_inner.pack_forget()
            self.ent_code.configure(state="disabled")
        self._sync()

    def _regen_code(self) -> None:
        from ..protocol import gen_connect_code
        self.var_code.set(gen_connect_code())
        self._sync()
        try:
            save_config(self.cfg)
        except Exception:
            pass

    def _copy_connection(self) -> None:
        port_text = self.var_port.get().strip()
        try:
            port = int(port_text)
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            messagebox.showwarning("端口有误", "监听端口必须是 1-65535 之间的数字。")
            return
        bind = self.var_ip.get().strip() or "127.0.0.1"
        code = self.var_code.get().strip()
        if self.var_auth.get() and not code:
            messagebox.showwarning("连接码为空", "请先生成或填写连接码。")
            return
        endpoints: list[str] = []
        if bind == "0.0.0.0":
            endpoints = [f"{ip}:{port}" for ip in self._local_ipv4_addresses()]
        if not endpoints:
            endpoints = [f"{bind}:{port}"]
        lines = [tr("连接地址：")] + [f"  {item}" for item in endpoints]
        if self.var_auth.get() and code:
            lines.append(f"{tr('连接码：')}{code}")
        else:
            lines.append(tr("连接码：未启用"))
        text = "\n".join(lines)
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
        except tk.TclError as exc:
            messagebox.showwarning("复制失败", f"无法写入剪贴板：{exc}")
            return
        self.log("info", "连接信息已复制到剪贴板（地址 + 连接码）")

    @staticmethod
    def _local_ipv4_addresses() -> list[str]:
        addresses: list[str] = []
        try:
            for item in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
                ip = item[4][0]
                if ip and not ip.startswith("127.") and ip not in addresses:
                    addresses.append(ip)
        except OSError:
            pass
        if not addresses:
            probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                # 不真正发包，只让系统选一条出口网卡，拿到本机局域网地址。
                probe.connect(("8.8.8.8", 80))
                ip = probe.getsockname()[0]
                if ip and not ip.startswith("127."):
                    addresses.append(ip)
            except OSError:
                pass
            finally:
                probe.close()
        return addresses

    def _browse_dir(self) -> None:
        path = filedialog.askdirectory(title=tr("选择 SPT 存档目录（...\\user\\profiles）"),
                                       initialdir=self.var_dir.get().strip().strip('"') or None)
        if path:
            self.var_dir.set(os.path.normpath(path))
            self._sync()

    def _open_dir(self) -> None:
        open_folder(self.var_dir.get().strip().strip('"'))

    def _browse_server(self) -> None:
        path = filedialog.askopenfilename(title=tr("选择 SPT.Server.exe"),
                                          filetypes=[(tr("可执行文件"), "*.exe"), (tr("所有文件"), "*.*")])
        if path:
            self.var_server.set(os.path.normpath(path))
            self._sync()

    # ---------------- 启动前预检
    def _preflight_profile_dir(self, directory: str, *, require_write: bool = True) -> bool:
        if not require_write:
            return True
        probe = ""
        try:
            with tempfile.NamedTemporaryFile(
                prefix=".super-hell-write-", dir=directory, delete=False
            ) as handle:
                probe = handle.name
                handle.write(b"ok")
            os.remove(probe)
        except OSError as exc:
            if probe:
                try:
                    os.remove(probe)
                except OSError:
                    pass
            messagebox.showwarning(
                "存档目录不可写",
                f"无法在存档目录写入测试文件：\n{directory}\n\n{exc}",
            )
            return False
        try:
            free = shutil.disk_usage(directory).free
        except OSError:
            return True
        if free < 8 * 1024 * 1024:
            return messagebox.askyesno(
                "磁盘空间不足",
                f"存档目录所在磁盘只剩 {fmt_size(free)}，可能不足以接收存档。\n\n仍要开始接收吗？",
            )
        return True

    def _show_listen_error(self, port: int, exc: Exception) -> None:
        self.lamp.set("bad")
        self.lbl_status.configure(text=tr(f"监听失败：{exc}"), foreground="#b91c1c")
        messagebox.showerror("监听失败", f"端口 {port} 无法监听：{exc}")

    # ---------------- 监听
    def toggle_receive(self) -> None:
        if self.server.running:
            self.stop_listen()
        else:
            self.start_listen()

    def start_listen(self, *, serve: bool = False) -> None:
        if self.server.running:
            return
        self._mode = MODE_SERVE if serve else MODE_RECEIVE
        self._sync()
        try:
            port = int(self.var_port.get().strip())
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            messagebox.showwarning("端口有误", "监听端口必须是 1-65535 之间的数字。")
            return
        directory = self.var_dir.get().strip().strip('"')
        if not directory or not os.path.isdir(directory):
            messagebox.showwarning("存档目录无效", "请先选择存在的 SPT profiles 目录。")
            return
        hit = winproc.server_running()
        if hit:
            messagebox.showwarning("请先关闭 SPT 服务器",
                                   f"检测到 {hit} 正在运行。\n接收/回传与 FIKA 互斥，请先关闭服务器。")
            return
        if not self._preflight_profile_dir(directory, require_write=not serve):
            return
        bind = self.var_ip.get().strip() or "127.0.0.1"
        try:
            import ipaddress
            ipaddress.IPv4Address(bind)
        except ValueError:
            messagebox.showwarning("IP 有误", "请输入有效的 IPv4 地址，例如 127.0.0.1 或 0.0.0.0。")
            return
        # IP 栏允许填隧道节点公网地址或蓝盾/Radmin 虚拟网卡地址：
        # 先按填写的地址 bind；只有 Windows 报 10049（地址不属于本机）时才回退到
        # 127.0.0.1。这样蓝盾虚拟网卡的地址能正常绑定，不会被误判成公网地址。
        try:
            self.server.start(port, bind)
        except OSError as exc:
            if bind not in ("0.0.0.0", "127.0.0.1") and (
                getattr(exc, "winerror", None) == 10049 or getattr(exc, "errno", None) == 99
            ):
                self.log("warn", f"{bind} 不是本机地址，实际绑定 127.0.0.1；连接信息仍使用 {bind}")
                bind = "127.0.0.1"
                try:
                    self.server.start(port, bind)
                except Exception as retry_exc:
                    self._show_listen_error(port, retry_exc)
                    return
            else:
                self._show_listen_error(port, exc)
                return
        except Exception as exc:
            self._show_listen_error(port, exc)
            return
        self.btn_receive.configure(text=tr("停止接收") if not serve else tr("停止回传"), state="normal")
        self.ent_port.configure(state="disabled")
        self.ent_ip.configure(state="disabled")
        self.lamp.set("ok")
        mode = tr("收档") if self._mode == MODE_RECEIVE else tr("回传")
        self.lbl_status.configure(text=tr(f"{'回传中' if serve else '接收中'} · {bind}:{port} · {mode}"), foreground="#15803d")
        if serve:
            self.btn_start_server.configure(state="disabled")
            self.btn_serve.configure(state="disabled")
        else:
            self.btn_start_server.configure(state="normal")
            self.btn_serve.configure(state="disabled")
        self.log("ok", f"{'开始回传' if serve else '开始接收'} {bind}:{port}（{mode}模式）")
        try:
            save_config(self.cfg)
        except Exception:
            pass

    def stop_listen(self) -> None:
        if not self.server.running:
            return
        port = self.server.port
        was_serve = self._mode == MODE_SERVE
        self.server.stop()
        self._mode = MODE_RECEIVE
        self._snapshot_server_state()
        self.btn_receive.configure(text=tr("开始接收"), state="normal")
        self.btn_start_server.configure(state="disabled")
        self.btn_serve.configure(state="disabled")
        self.ent_port.configure(state="normal")
        self.ent_ip.configure(state="normal")
        self.lamp.set("off")
        self.lbl_status.configure(text=tr("已停止回传") if was_serve else tr("已停止接收"), foreground="#6b7280")
        self.log("info", f"停止{'回传' if was_serve else '接收'} {port}")

    def start_server(self) -> None:
        path = self.var_server.get().strip()
        if not path or not os.path.isfile(path):
            messagebox.showwarning("服务器路径无效", "请先选择 SPT.Server.exe。")
            return
        try:
            with open(path, "rb") as handle:
                handle.read(2)
        except OSError as exc:
            messagebox.showwarning("服务器不可读", f"无法读取服务器程序：\n{path}\n\n{exc}")
            return
        hit = winproc.server_running()
        if hit:
            messagebox.showinfo("服务器已在运行", f"检测到 {hit}，不需要重复启动。")
            return
        self._mode = MODE_RECEIVE
        if self.server.running:
            self.stop_listen()
        self._sync()
        self._cancel_server_poll()
        try:
            cwd = os.path.dirname(path)
            flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
            self._server_proc = subprocess.Popen([path], cwd=cwd, creationflags=flags)
        except Exception as exc:
            self._server_proc = None
            messagebox.showerror("启动失败", f"无法启动服务器：{exc}")
            return
        self._schedule_server_poll()
        self.btn_receive.configure(text=tr("开始接收"), state="disabled")
        self.btn_start_server.configure(state="disabled")
        self.btn_serve.configure(state="normal")
        self.log("ok", f"已启动服务器：{path}")
        self.lamp.set("ok")
        self.lbl_status.configure(text=tr("服务器已启动 · 打完后点「散场」"), foreground="#15803d")
        self.app.show_banner("服务器已启动；打完后点「散场」，队友即可拉取存档", "ok")

    def serve(self) -> None:
        if self._server_running_by_us():
            if not messagebox.askyesno(
                "确认散场",
                "将关闭本程序启动的 SPT 服务器，并切换到回传模式。\n"
                "请确认队友已经退出游戏。\n\n确定散场？",
            ):
                return
            self._stop_server_process()
        elif self._server_proc is not None:
            # 进程已经退出但轮询还没来得及处理：清掉陈旧句柄，避免进入
            # 回传模式后又被“服务器已退出”状态覆盖。
            self._stop_server_process()
        hit = winproc.server_running()
        if hit:
            messagebox.showwarning(
                "服务器还在运行",
                f"检测到 {hit} 仍在运行。\n请先手动完全关闭服务器，再点「散场」。",
            )
            return
        if self.server.running:
            self.stop_listen()
        self._mode = MODE_SERVE
        self.start_listen(serve=True)
        if self.server.running:
            self.app.show_banner("已进入散场回传，队友可以拉取存档", "ok")

    def _server_running_by_us(self) -> bool:
        proc = self._server_proc
        if proc is None:
            return False
        try:
            return proc.poll() is None
        except Exception:
            return False

    def _cancel_server_poll(self) -> None:
        job = self._server_poll_job
        self._server_poll_job = None
        if job is None:
            return
        try:
            self.root.after_cancel(job)
        except Exception:
            pass

    def _schedule_server_poll(self) -> None:
        self._cancel_server_poll()
        if not self._alive:
            return
        try:
            self._server_poll_job = self.root.after(1000, self._poll_server)
        except Exception:
            self._server_poll_job = None

    def _poll_server(self) -> None:
        self._server_poll_job = None
        if not self._alive:
            return
        proc = self._server_proc
        if proc is None:
            return
        try:
            code = proc.poll()
        except Exception:
            code = None
            if self._server_proc is proc:
                self._server_proc = None
                self._server_exited("未知")
            return
        if code is None:
            self._schedule_server_poll()
            return
        if self._server_proc is not proc:
            return
        self._server_proc = None
        self._server_exited(code)

    def _server_exited(self, code) -> None:
        """只提示，不自动重启；让用户自己决定重开还是散场。"""
        if not self._alive:
            return
        self.lamp.set("bad")
        self.lbl_status.configure(
            text=tr(f"服务器已退出（代码 {code}）· 可重新启动或散场"), foreground="#b91c1c")
        if not self.server.running:
            self.btn_receive.configure(text=tr("开始接收"), state="normal")
            self.ent_port.configure(state="normal")
            self.ent_ip.configure(state="normal")
        self.btn_start_server.configure(state="normal")
        self.btn_serve.configure(state="normal")
        self.log("err", f"SPT 服务器已退出（退出码 {code}），未自动重启")
        self.app.show_banner("服务器已退出；可重新启动，或点「散场」让队友拉取", "warn")

    def _stop_server_process(self) -> None:
        self._cancel_server_poll()
        proc = self._server_proc
        self._server_proc = None
        if proc is None or proc.poll() is not None:
            return
        try:
            if os.name == "nt":
                subprocess.run(
                    ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                    capture_output=True,
                    text=True,
                    timeout=10,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            else:
                proc.terminate()
                proc.wait(timeout=8)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass

    # ---------------- 线程 → UI
    def _log_threadsafe(self, level: str, text: str) -> None:
        self._q.put(("log", (level, text)))

    def _event_threadsafe(self, event: dict) -> None:
        self._q.put(("event", event))

    def _drain(self) -> None:
        while True:
            try:
                kind, payload = self._q.get_nowait()
            except queue.Empty:
                break
            try:
                if kind == "log":
                    self.log(*payload)
                elif kind == "event":
                    self._apply_event(payload)
                elif kind == "ask_download":
                    self._show_download_prompt(*payload)
            except Exception as exc:
                # 单个界面事件失败不能终止轮询，否则忙碌状态/弹窗会永久卡住。
                try:
                    self.log("err", f"界面处理异常：{exc}")
                except Exception:
                    pass
        if self._alive:
            self.root.after(80, self._drain)

    def log(self, level: str, text: str) -> None:
        import datetime
        stamp = datetime.datetime.now().strftime("%H:%M:%S")
        self.txt.configure(state="normal")
        self.txt.insert("end", f"[{stamp}] {tr(text)}\n", level)
        lines = int(self.txt.index("end-1c").split(".")[0])
        if lines > 800:
            self.txt.delete("1.0", f"{lines - 680}.0")
        self.txt.see("end")
        self.txt.configure(state="disabled")

    def _apply_event(self, event: dict) -> None:
        pid = str(event.get("profile_id") or "")
        if not pid:
            return
        row = self._team.get(pid)
        nick = self._nickname(pid)
        values = (nick, tr("已回传") if event.get("kind") == "download" else tr("已上传"),
                  str(event.get("time") or "")[-8:])
        if row:
            self.tree.item(row, values=values)
        else:
            row = self.tree.insert("", "end", text=pid, values=values)
            self._team[pid] = row
        if event.get("kind") == "upload":
            count = sum(1 for iid in self._team.values()
                        if self.tree.item(iid, "values")[1] == tr("已上传"))
            self.lbl_team.configure(text=tr(f"已收 {count} 份"))
            self.app.show_banner(f"已接收 {nick}，等待其他队友或启动服务器", "ok")
        else:
            self.app.show_banner(f"已回传 {nick}，可以关闭程序", "ok")

    def _nickname(self, pid: str) -> str:
        try:
            directory = self.var_dir.get().strip().strip('"')
            path = os.path.join(directory, pid + ".json")
            if os.path.isfile(path):
                info = read_profile(path)
                return info.nickname or "-"
        except Exception:
            pass
        return "-"

    def _ask_download(self, info: dict) -> bool:
        if not self._alive:
            return False
        result: dict[str, bool] = {}
        done = threading.Event()
        # 弹窗必须回到 UI 线程创建；网络线程只等待结果。
        self._q.put(("ask_download", (info, done, result)))
        if not done.wait(120):
            return False
        return bool(result.get("ok"))

    def _show_download_prompt(self, info: dict, done: threading.Event,
                              result: dict[str, bool]) -> None:
        try:
            result["ok"] = messagebox.askyesno(
                tr("回传请求"),
                tr(f"{info.get('ip')} 请求拉取玩家 {info.get('profile_id')} 的存档\n"
                   f"大小：{fmt_size(int(info.get('size') or 0))}\n\n是否允许？"),
            )
        except Exception:
            result["ok"] = False
        finally:
            done.set()

    # ---------------- 生命周期
    def busy(self) -> bool:
        return self.server.running

    def shutdown(self) -> None:
        self._alive = False
        self._cancel_server_poll()
        self._sync()
        try:
            save_config(self.cfg)
        except Exception:
            pass
        self.server.stop()

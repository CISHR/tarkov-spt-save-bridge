# -*- coding: utf-8 -*-
"""开服端面板：接收上传、提供回传、启动服务器。"""

from __future__ import annotations

import os
import ipaddress
import queue
import shutil
import socket
import subprocess
import tempfile
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .. import winproc
from ..config import Config, DEFAULT_BIND, DEFAULT_PORT, ensure_host_code, save_config
from ..fika import read_fika_network
from ..i18n import tr
from ..profiles import read_profile
from ..transfer import MODE_RECEIVE, MODE_SERVE, TransferServer
from .friendly import friendly_error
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
        self._downloaded: set[str] = set()
        self._serve_stop_job: str | None = None
        self._mode = MODE_RECEIVE
        self._server_finished = False
        self._last_server_exit_code: object | None = None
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

        hero = ttk.LabelFrame(outer, text=" 一键开服 ", padding=14)
        hero.pack(fill="x")
        self.lbl_hint = tk.Label(
            hero,
            background="#f0f0f0",
            anchor="w",
            text="请点击下方主按钮开始收档；待队友上传完成后，再次点击该按钮启动服务器。",
            foreground="#4b5563",
            wraplength=680,
            height=2,
            justify="left",
        )
        self.lbl_hint.pack(anchor="w", pady=(0, 10))

        status_row = ttk.Frame(hero)
        status_row.pack(fill="x")
        self.lamp = Lamp(status_row)
        self.lamp.pack(side="left", padx=(2, 6))
        self.lbl_status = ttk.Label(status_row, text="尚未开始", foreground="#6b7280")
        self.lbl_status.pack(side="left")

        action_row = ttk.Frame(hero)
        action_row.pack(fill="x", pady=(12, 0))
        self.btn_primary = ttk.Button(
            action_row, text="开始收档", width=26, command=self.primary_action
        )
        self.btn_primary.pack(side="left")

        conn_box = ttk.LabelFrame(hero, text=" 连接信息（发给队友） ", padding=8)
        conn_box.pack(fill="x", pady=(12, 0))
        self.var_auth = tk.BooleanVar(value=False)
        self.var_conn = tk.StringVar()
        self.lbl_conn = ttk.Label(
            conn_box, textvariable=self.var_conn, foreground="#111827",
            justify="left", wraplength=640,
        )
        self.lbl_conn.pack(side="left", fill="x", expand=True)
        self.sw_auth = ToggleSwitch(
            conn_box, text="使用连接码", variable=self.var_auth, command=self._toggle_auth
        )
        self.sw_auth.pack(side="right", padx=(10, 0))
        ttk.Button(conn_box, text="复制连接信息", width=13,
                   command=self._copy_connection).pack(side="left", padx=(8, 0))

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

        self.btn_advanced = ttk.Button(
            outer, text="显示高级设置 ▸", width=16, command=self._toggle_advanced
        )
        self.btn_advanced.pack(anchor="w", pady=(10, 0))

        self.advanced = ttk.Frame(outer)
        box = ttk.LabelFrame(self.advanced, text=" 监听与存档（高级） ", padding=10)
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
        ttk.Label(row2, text="本地端口").pack(side="left")
        self.var_port = tk.StringVar()
        self.ent_port = ttk.Entry(row2, textvariable=self.var_port, width=8)
        self.ent_port.pack(side="left", padx=(8, 10))
        ttk.Label(
            row2,
            text="本机监听，由樱花等隧道转发；不需要公网可访问",
            foreground="#6b7280",
        ).pack(side="left")
        # 本机绑定地址不再是用户必填项：默认只监听回环，隧道客户端在同一台机器上即可。
        # 仍保留 config 的 bind_host 字段，供旧配置或高级场景兼容。
        self.var_ip = tk.StringVar()

        row2b = ttk.Frame(box)
        row2b.pack(fill="x", pady=(8, 0))
        ttk.Label(row2b, text="对外地址").pack(side="left")
        self.var_advertise = tk.StringVar()
        self.ent_advertise = ttk.Entry(row2b, textvariable=self.var_advertise)
        self.ent_advertise.pack(side="left", fill="x", expand=True, padx=(8, 6))
        ttk.Label(row2b, text="对外端口").pack(side="left", padx=(4, 0))
        self.var_advertise_port = tk.StringVar()
        self.ent_advertise_port = ttk.Entry(row2b, textvariable=self.var_advertise_port, width=8)
        self.ent_advertise_port.pack(side="left", padx=(8, 6))
        ttk.Label(row2b, text="留空则用本地端口", foreground="#6b7280").pack(side="left")

        row3 = ttk.Frame(box)
        row3.pack(fill="x", pady=(8, 0))
        row3.columnconfigure(0, weight=1)
        self.code_row = ttk.Frame(row3)
        self.code_row.grid(row=0, column=0, sticky="w")
        self.code_inner = ttk.Frame(self.code_row)
        self.code_inner.pack(side="left", anchor="w")
        ttk.Label(self.code_inner, text="连接码").pack(side="left")
        self.var_code = tk.StringVar()
        self.ent_code = ttk.Entry(self.code_inner, textvariable=self.var_code, width=10)
        self.ent_code.pack(side="left", padx=(8, 6))
        ttk.Button(self.code_inner, text="换一个", width=8, command=self._regen_code).pack(
            side="left", padx=(6, 0))
        for var in (self.var_dir, self.var_code, self.var_auth):
            var.trace_add("write", lambda *_: self._snapshot_server_state())
        for var in (self.var_ip, self.var_port, self.var_code, self.var_auth, self.var_advertise,
                    self.var_advertise_port):
            var.trace_add("write", lambda *_: self._refresh_connection_info())
        self.var_advertise.trace_add("write", lambda *_: self._sync())
        self.var_advertise_port.trace_add("write", lambda *_: self._sync())

        row6 = ttk.Frame(box)
        row6.pack(fill="x", pady=(8, 0))
        ttk.Label(row6, text="服务器程序路径").pack(side="left")
        self.var_server = tk.StringVar()
        self.ent_server = ttk.Entry(row6, textvariable=self.var_server)
        self.ent_server.pack(side="left", fill="x", expand=True, padx=(8, 6))
        ttk.Button(row6, text="浏览…", width=8, command=self._browse_server).pack(side="left")
        self.btn_fika = ttk.Button(
            row6, text="从 FIKA 读取", width=16, command=self._read_fika_defaults
        )
        self.btn_fika.pack(side="left", padx=(6, 0))
        self.lbl_fika = ttk.Label(box, text="", foreground="#6b7280", wraplength=900,
                                 justify="left")
        self.lbl_fika.pack(fill="x", pady=(4, 0))

        manual = ttk.Frame(self.advanced)
        manual.pack(fill="x", pady=(8, 0))
        self.btn_receive = ttk.Button(manual, text="开始收档", width=14, command=self.toggle_receive)
        self.btn_receive.pack(side="left")
        self.btn_start_server = ttk.Button(manual, text="启动服务器", width=13,
                                           command=self.start_server, state="disabled")
        self.btn_start_server.pack(side="left", padx=(8, 0))
        self.btn_serve = ttk.Button(manual, text="散场", width=8, command=self.serve, state="disabled")
        self.btn_serve.pack(side="left", padx=(8, 0))
        ttk.Button(manual, text="打开备份", width=14, command=self._open_backups).pack(
            side="left", padx=(8, 0))

        self.btn_logs = ttk.Button(outer, text="显示日志 ▸", command=self._toggle_logs)
        self.btn_logs.pack(anchor="w", pady=(8, 0))
        self.txt = tk.Text(outer, height=6, state="disabled", font=("Consolas", 9),
                           background="#111827", foreground="#d1d5db", relief="flat")
        for tag, color in (("info", "#d1d5db"), ("ok", "#86efac"), ("warn", "#fbbf24"), ("err", "#fca5a5")):
            self.txt.tag_configure(tag, foreground=color)

    def _toggle_advanced(self) -> None:
        if self.advanced.winfo_manager():
            self.advanced.pack_forget()
            self.btn_advanced.configure(text=tr("显示高级设置 ▸"))
        else:
            self.advanced.pack(fill="x", pady=(8, 0))
            self.btn_advanced.configure(text=tr("收起高级设置 ▴"))

    def _toggle_logs(self) -> None:
        if self.txt.winfo_manager():
            self.txt.pack_forget()
            self.btn_logs.configure(text=tr("显示日志 ▸"))
        else:
            self.txt.pack(fill="both", expand=True, pady=(6, 0))
            self.btn_logs.configure(text=tr("收起日志 ▾"))

    def _set_hint(self, text: str, color: str = "#4b5563") -> None:
        self.lbl_hint.configure(text=text, foreground=color)

    def _set_status(self, text: str, color: str = "#6b7280", lamp: str = "off") -> None:
        self.lbl_status.configure(text=text, foreground=color)
        self.lamp.set(lamp)

    def _refresh_primary(self) -> None:
        button = getattr(self, "btn_primary", None)
        if button is None:
            return
        if self._server_running_by_us():
            button.configure(text=tr("散场并回传"), state="normal")
        elif self._server_finished:
            button.configure(text=tr("散场并回传"), state="normal")
        elif self.server.running:
            if self._mode == MODE_RECEIVE:
                button.configure(text=tr("启动服务器"), state="normal")
            else:
                button.configure(text=tr("等待队友拉取"), state="disabled")
        else:
            button.configure(text=tr("开始收档"), state="normal")

    def _reset_team(self) -> None:
        """开始新一轮收档时清空上一局的队伍列表。"""
        self._cancel_serve_stop()
        self._team.clear()
        self._downloaded.clear()
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.lbl_team.configure(text=tr("已收 0 份"))

    def _cancel_serve_stop(self) -> None:
        job = self._serve_stop_job
        self._serve_stop_job = None
        if job is None:
            return
        try:
            self.root.after_cancel(job)
        except Exception:
            pass

    def _maybe_schedule_serve_stop(self) -> None:
        """所有已登记队友都拉取过后，留 5 秒余量再自动停回传。"""
        if self._mode != MODE_SERVE or not self.server.running:
            return
        if not self._team or self._serve_stop_job is not None:
            return
        if not set(self._team).issubset(self._downloaded):
            return
        self._set_hint(
            tr("所有已登记队友都已拉取，回传将在 5 秒后自动停止。"),
            "#15803d",
        )
        self._serve_stop_job = self.root.after(5000, self._auto_stop_serve)

    def _auto_stop_serve(self) -> None:
        self._serve_stop_job = None
        if self._mode != MODE_SERVE or not self.server.running:
            return
        if not self._team or not set(self._team).issubset(self._downloaded):
            return
        self.stop_listen()
        self.app.show_banner("所有队友已拉取，已自动停止回传", "ok")

    def primary_action(self) -> None:
        if self._server_running_by_us() or self._server_finished:
            self.serve()
            return
        if self.server.running:
            if self._mode == MODE_RECEIVE:
                self.start_server()
            else:
                self._set_hint(tr("已进入回传模式，请等待队友点击“拉取最新存档”。"), "#15803d")
            return
        self.start_listen()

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
        # 先恢复连接码开关，再恢复对外地址；后者的 trace 会触发 _sync()。
        self.var_auth.set(cfg.auth_enabled)
        self.var_advertise.set(cfg.advertise_host)
        self.var_advertise_port.set(cfg.advertise_port)
        if cfg.auth_enabled and not cfg.connect_code:
            ensure_host_code(cfg)
            try:
                save_config(cfg)
            except Exception:
                pass
        self.var_code.set(cfg.connect_code)
        self.var_server.set(cfg.server_path)
        if not self.var_dir.get().strip() and self.var_server.get().strip():
            guessed = self._guess_profile_dir(self.var_server.get().strip())
            if guessed:
                self.var_dir.set(guessed)
                cfg.host_profile_dir = guessed
                self.log("info", f"自动找到存档目录：{guessed}")
        if not self.var_server.get().strip():
            guessed = self._guess_server_path(self.var_dir.get().strip())
            if guessed:
                self.var_server.set(guessed)
                cfg.server_path = guessed
                self.log("info", f"自动找到服务器：{guessed}")
        if not cfg.fika_defaults_applied or not self.var_advertise_port.get().strip():
            self._apply_fika_defaults(auto=True)
        self._toggle_auth()
        self._mode = MODE_RECEIVE
        self._snapshot_server_state()
        self._refresh_connection_info()
        self._refresh_primary()

    def _sync(self) -> None:
        cfg = self.cfg
        cfg.host_profile_dir = self.var_dir.get().strip().strip('"')
        cfg.listen_port = self.var_port.get().strip()
        cfg.bind_host = self.var_ip.get().strip() or "127.0.0.1"
        cfg.advertise_host = self.var_advertise.get().strip().strip('"')
        cfg.advertise_port = self.var_advertise_port.get().strip()
        cfg.auth_enabled = bool(self.var_auth.get())
        cfg.connect_code = self.var_code.get().strip()
        cfg.server_path = self.var_server.get().strip()
        if cfg.auth_enabled and not cfg.connect_code:
            ensure_host_code(cfg)
            self.var_code.set(cfg.connect_code)
        self._snapshot_server_state()

    @staticmethod
    def _guess_profile_dir(server_path: str) -> str:
        """SPT.Server.exe -> 同级的 user\\profiles。"""
        if not server_path:
            return ""
        candidate = os.path.join(
            os.path.dirname(os.path.normpath(server_path)), "user", "profiles"
        )
        return candidate if os.path.isdir(candidate) else ""

    @staticmethod
    def _guess_server_path(profile_dir: str) -> str:
        """profiles -> user -> SPT_Runtime，再找同级的 SPT.Server.exe。"""
        if not profile_dir:
            return ""
        runtime = os.path.dirname(os.path.dirname(os.path.normpath(profile_dir)))
        candidate = os.path.join(runtime, "SPT.Server.exe")
        return candidate if os.path.isfile(candidate) else ""

    # ---------------- FIKA 只读默认值
    @staticmethod
    def _usable_advertise_ip(value: str) -> str:
        text = (value or "").strip().strip('"').strip("[]")
        if not text:
            return ""
        try:
            address = ipaddress.ip_address(text)
        except ValueError:
            return ""
        if address.is_unspecified or address.is_loopback or address.is_link_local:
            return ""
        return str(address)

    @staticmethod
    def _port_available(port: int, bind: str) -> bool:
        """只做一次临时 bind 探测，不启动监听；用于选择 FIKA 建议端口。"""
        family = socket.AF_INET6 if ":" in bind else socket.AF_INET
        sock = socket.socket(family, socket.SOCK_STREAM)
        try:
            if family == socket.AF_INET6:
                sock.bind((bind, port, 0, 0))
            else:
                sock.bind((bind, port))
            return True
        except OSError:
            return False
        finally:
            sock.close()

    def _set_fika_label(self, network, local_port: int | None, advertise: str,
                        advertise_port: int | None, *, fallback: bool = False) -> None:
        if not hasattr(self, "lbl_fika"):
            return
        bits = [tr("FIKA 只读读取：") + os.path.basename(network.source)]
        if local_port:
            bits.append(f"{tr('本地端口')} {local_port}")
        if advertise:
            public = advertise
            if advertise_port:
                public = self._format_endpoint(advertise, str(advertise_port))
            bits.append(f"{tr('对外地址')} {public}")
        if fallback:
            bits.append(tr("（FIKA 本地端口被占用，已改用默认端口）"))
        self.lbl_fika.configure(text=" · ".join(bits))

    def _apply_fika_defaults(self, *, auto: bool) -> bool:
        """只读预填：FIKA 的 backendIp/Port 只用于对外，不用来 bind 本机。"""
        server_path = self.var_server.get().strip() or self.cfg.server_path
        profile_dir = self.var_dir.get().strip()
        network = read_fika_network(server_path, profile_dir)
        if network is None:
            if not auto:
                messagebox.showwarning(
                    tr("未找到 FIKA 配置"),
                    tr("没有找到 fika.jsonc。请先在高级设置中选择 SPT.Server.exe，"
                       "或确认 FIKA 服务端已安装。"),
                )
            return False

        # FIKA 的 http.ip/http.port 是本机 SPT 的监听；backendIp/backendPort 是
        # 樱花等隧道暴露给队友的地址。桥接程序只需要在本机监听，由隧道转发。
        local_port = network.http_port or network.backend_port
        public_port = network.backend_port or network.http_port
        advertise = self._usable_advertise_ip(network.backend_ip)

        if auto and self.cfg.fika_defaults_applied and self.var_advertise_port.get().strip():
            # 已经预填过：只刷新来源提示，不覆盖用户后来的修改。
            try:
                current_port = int(self.var_port.get().strip())
            except ValueError:
                current_port = None
            try:
                current_public_port = int(self.var_advertise_port.get().strip())
            except ValueError:
                current_public_port = None
            self._set_fika_label(
                network,
                current_port,
                self.var_advertise.get().strip().strip('"'),
                current_public_port,
            )
            return True

        changes: list[tuple[str, str]] = []
        current_port = self.var_port.get().strip()
        current_advertise = self.var_advertise.get().strip().strip('"')
        current_advertise_port = self.var_advertise_port.get().strip()
        fallback = False
        if auto and local_port and current_port in ("", DEFAULT_PORT):
            probe_bind = self.var_ip.get().strip() or DEFAULT_BIND
            if not winproc.server_running() and not self._port_available(local_port, probe_bind):
                default_port = int(DEFAULT_PORT)
                if local_port != default_port and self._port_available(default_port, probe_bind):
                    local_port = default_port
                    fallback = True
        if local_port and str(local_port) != current_port and (
            not auto or current_port in ("", DEFAULT_PORT)
        ):
            changes.append(("listen_port", str(local_port)))
        if advertise and advertise != current_advertise and (
            not auto or not current_advertise
        ):
            changes.append(("advertise", advertise))
        if public_port and str(public_port) != current_advertise_port and (
            not auto or not current_advertise_port
        ):
            changes.append(("advertise_port", str(public_port)))

        if not auto and changes:
            detail = []
            for key, value in changes:
                label = {
                    "listen_port": tr("本地端口"),
                    "advertise": tr("对外地址"),
                    "advertise_port": tr("对外端口"),
                }[key]
                detail.append(f"{label}: {value}")
            if not messagebox.askyesno(
                tr("从 FIKA 读取"),
                tr("将用 FIKA 配置预填以下字段：") + "\n\n" + "\n".join(detail) +
                "\n\n" + tr("当前手动填写的值会被覆盖，继续吗？"),
            ):
                return False

        for key, value in changes:
            if key == "listen_port":
                self.var_port.set(value)
            elif key == "advertise":
                self.var_advertise.set(value)
            else:
                self.var_advertise_port.set(value)
        self.cfg.fika_defaults_applied = True
        self._sync()
        try:
            save_config(self.cfg)
        except Exception:
            pass
        self._set_fika_label(network, local_port, advertise, public_port, fallback=fallback)
        if changes:
            self.log("info", "已从 FIKA 只读预填本地端口/对外地址：" +
                     ", ".join(v for _, v in changes))
            if fallback:
                self.log("warn", f"FIKA 本地端口被占用，已改用默认端口 {DEFAULT_PORT}")
            self.app.show_banner("已从 FIKA 配置预填本地端口/对外地址，可手动修改",
                                 "info" if auto else "ok")
        elif not auto:
            if local_port or advertise or public_port:
                messagebox.showinfo(tr("从 FIKA 读取"), tr("FIKA 值与当前配置一致。"))
            else:
                messagebox.showinfo(tr("从 FIKA 读取"),
                                    tr("FIKA 配置没有可用的 IP 或端口字段。"))
        return True

    def _read_fika_defaults(self) -> None:
        self._apply_fika_defaults(auto=False)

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

    @staticmethod
    def _normalize_advertise(host: str) -> str:
        """允许用户填 host、host:port 或 [IPv6]:port，统一成纯 host。"""
        host = (host or "").strip().strip('"').strip()
        if not host:
            return ""
        if host.startswith("[") and "]" in host:
            inner, _, rest = host[1:].partition("]")
            if not rest or (rest.startswith(":") and rest[1:].isdigit()):
                host = inner
        elif host.count(":") == 1:
            left, right = host.rsplit(":", 1)
            if right.isdigit():
                host = left
        return host.strip()

    @staticmethod
    def _format_endpoint(host: str, port: str) -> str:
        host = (host or "").strip()
        if ":" in host and not (host.startswith("[") and host.endswith("]")):
            host = f"[{host}]"
        return f"{host}:{port}"

    def _advertised_port(self) -> int | None:
        """队友看到的端口；有对外地址时才用对外端口，否则退回本地端口。"""
        advertise_host = self._normalize_advertise(self.var_advertise.get())
        port_text = (
            (self.var_advertise_port.get().strip() or self.var_port.get().strip())
            if advertise_host
            else self.var_port.get().strip()
        )
        try:
            port = int(port_text)
        except ValueError:
            return None
        return port if 1 <= port <= 65535 else None

    def _connection_endpoints(self) -> list[str]:
        port = self._advertised_port()
        if port is None:
            return []

        # “对外地址”是队友实际填写的地址；端口转发/内网穿透时通常与本机监听地址不同。
        advertise = self._normalize_advertise(self.var_advertise.get())
        if advertise and advertise not in ("0.0.0.0", "::"):
            return [self._format_endpoint(advertise, str(port))]

        bind = self.var_ip.get().strip() or "127.0.0.1"
        if bind in ("0.0.0.0", "::"):
            family = socket.AF_INET6 if bind == "::" else socket.AF_INET
            addresses = self._local_addresses(family)
            if not addresses:
                return []
            return [self._format_endpoint(addresses[0], str(port))]
        return [self._format_endpoint(bind, str(port))]

    def _connection_text(self) -> str:
        if self._advertised_port() is None:
            return tr("对外端口必须是 1-65535 之间的数字；留空则使用本地端口。")
        endpoints = self._connection_endpoints()
        if not endpoints:
            return tr("没有可用的连接地址。请填写“对外地址”，或检查本地监听地址。")
        code = self.var_code.get().strip()
        if self.var_auth.get() and not code:
            return tr("先在高级设置里生成连接码。")
        lines = [tr("连接地址：")] + [f"  {item}" for item in endpoints]
        if self.var_auth.get() and code:
            lines.append(f"{tr('连接码：')}{code}")
        else:
            lines.append(tr("连接码：未启用"))
        return "\n".join(lines)

    def _refresh_connection_info(self) -> None:
        variable = getattr(self, "var_conn", None)
        if variable is None:
            return
        variable.set(self._connection_text())

    def _copy_connection(self) -> None:
        if self._advertised_port() is None:
            messagebox.showwarning(
                "端口有误",
                tr("对外端口必须是 1-65535 之间的数字；留空则使用本地端口。"),
            )
            return
        text = self._connection_text()
        if not self._connection_endpoints():
            messagebox.showwarning(
                "没有可用地址",
                tr("请填写“对外地址”，或检查本地监听地址是否是有效的 IPv4/IPv6 地址。"),
            )
            return
        if self.var_auth.get() and not self.var_code.get().strip():
            messagebox.showwarning("连接码为空", "请先生成或填写连接码。")
            return
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
        except tk.TclError as exc:
            messagebox.showwarning("复制失败", f"无法写入剪贴板：{exc}")
            return
        self.log("info", "连接信息已复制到剪贴板（地址 + 连接码）")
        self._set_hint(tr("连接信息已复制。请将内容完整发送给队友，由队友粘贴到客户端。"), "#15803d")

    @staticmethod
    def _local_addresses(family: int) -> list[str]:
        """返回一张最适合对外公布的地址，不枚举全部虚拟网卡。"""
        addresses: list[str] = []
        target = ("8.8.8.8", 80) if family == socket.AF_INET else ("2001:4860:4860::8888", 80)
        probe = socket.socket(family, socket.SOCK_DGRAM)
        try:
            # 不真正发包，只让系统按默认路由选一张出口网卡。
            probe.connect(target)
            ip = probe.getsockname()[0]
            if ip and not ip.startswith(("127.", "169.254.", "fe80:", "::1")) and ip != "::":
                addresses.append(ip)
        except OSError:
            pass
        finally:
            probe.close()
        if addresses:
            return addresses

        try:
            for item in socket.getaddrinfo(socket.gethostname(), None, family):
                ip = item[4][0]
                if ip and not ip.startswith(("127.", "169.254.", "fe80:", "::1")) and ip != "::":
                    addresses.append(ip)
                    break
        except OSError:
            pass
        return addresses

    def _browse_dir(self) -> None:
        path = filedialog.askdirectory(title=tr("选择 SPT 存档目录（...\\user\\profiles）"),
                                       initialdir=self.var_dir.get().strip().strip('"') or None)
        if path:
            self.var_dir.set(os.path.normpath(path))
            if not self.var_server.get().strip():
                guessed = self._guess_server_path(path)
                if guessed:
                    self.var_server.set(guessed)
                    self.log("info", f"自动找到服务器：{guessed}")
            self._sync()

    def _open_dir(self) -> None:
        open_folder(self.var_dir.get().strip().strip('"'))

    def _open_backups(self) -> None:
        directory = self.var_dir.get().strip().strip('"')
        if not directory:
            messagebox.showwarning("没有存档目录", "先选择存档目录。")
            return
        backups = os.path.join(directory, "backups")
        try:
            os.makedirs(backups, exist_ok=True)
        except OSError as exc:
            messagebox.showwarning("打不开备份", f"无法创建备份目录：{exc}")
            return
        open_folder(backups)

    def _browse_server(self) -> None:
        path = filedialog.askopenfilename(title=tr("选择 SPT.Server.exe"),
                                          filetypes=[(tr("可执行文件"), "*.exe"), (tr("所有文件"), "*.*")])
        if path:
            self.var_server.set(os.path.normpath(path))
            if not self.var_dir.get().strip():
                guessed = self._guess_profile_dir(path)
                if guessed:
                    self.var_dir.set(guessed)
                    self.log("info", f"自动找到存档目录：{guessed}")
            self._sync()
            if not self.cfg.fika_defaults_applied or not self.var_advertise_port.get().strip():
                self._apply_fika_defaults(auto=True)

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
                f"存档目录所在磁盘只剩 {fmt_size(free)}，可能不足以完成收档。\n\n仍要开始收档吗？",
            )
        return True

    def _show_listen_error(self, port: int, exc: Exception) -> None:
        plain = friendly_error(exc)
        self._set_status(plain, "#b91c1c", "bad")
        self._set_hint(tr("本地端口未能启动。请先关闭游戏与 SPT 服务器；若仍失败，请在高级设置中更换本地端口。"), "#b91c1c")
        self.log("err", f"端口 {port} 无法监听：{exc}")
        self._refresh_primary()

    # ---------------- 监听
    def toggle_receive(self) -> None:
        if self.server.running:
            self.stop_listen()
        else:
            self.start_listen()

    def start_listen(self, *, serve: bool = False, retries: int = 0) -> bool:
        if self.server.running:
            return True
        self._cancel_serve_stop()
        self._downloaded.clear()
        self._mode = MODE_SERVE if serve else MODE_RECEIVE
        self._server_finished = False
        self._sync()
        try:
            port = int(self.var_port.get().strip())
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            messagebox.showwarning("端口有误", "本地端口必须是 1-65535 之间的数字。")
            return False
        directory = self.var_dir.get().strip().strip('"')
        if not directory or not os.path.isdir(directory):
            messagebox.showwarning("存档目录无效", "请先选择存在的 SPT profiles 目录。")
            return False
        hit = winproc.server_running()
        if hit:
            self._set_status(tr(f"检测到 {hit} 仍在运行"), "#b91c1c", "bad")
            self._set_hint(tr("请先完全关闭游戏与 SPT 服务器，再点击主按钮。"), "#b91c1c")
            return False
        if not self._preflight_profile_dir(directory, require_write=not serve):
            return False
        bind = self.var_ip.get().strip() or "127.0.0.1"
        try:
            import ipaddress
            ipaddress.ip_address(bind)
        except ValueError:
            messagebox.showwarning(
                "IP 有误",
                "请输入有效的 IPv4 或 IPv6 地址，例如 127.0.0.1、0.0.0.0 或 ::。",
            )
            return False
        # IP 栏允许填写端口转发 / 内网穿透工具提供的地址，或虚拟网卡地址：
        # 先按填写的地址 bind；只有 Windows 报 10049（地址不属于本机）时才回退到
        # 127.0.0.1。这样蓝盾虚拟网卡的地址能正常绑定，不会被误判成公网地址。
        if not self._start_transfer_server(port, bind, retries=retries):
            return False
        self.btn_receive.configure(text=tr("停止收档") if not serve else tr("停止回传"), state="normal")
        self.ent_port.configure(state="disabled")
        self.lamp.set("ok")
        mode = tr("收档") if self._mode == MODE_RECEIVE else tr("回传")
        self.lbl_status.configure(text=tr(f"{'回传中' if serve else '收档中'} · {bind}:{port} · {mode}"), foreground="#15803d")
        if serve:
            self.btn_start_server.configure(state="disabled")
            self.btn_serve.configure(state="disabled")
        else:
            self.btn_start_server.configure(state="normal")
            self.btn_serve.configure(state="disabled")
        self.log("ok", f"{'开始回传' if serve else '开始收档'} {bind}:{port}（{mode}模式）")
        if not serve:
            self._reset_team()
        self._refresh_connection_info()
        self._refresh_primary()
        try:
            save_config(self.cfg)
        except Exception:
            pass
        return True

    def _start_transfer_server(self, port: int, bind: str, *, retries: int = 0) -> bool:
        """绑定监听；回传时若端口还在释放，短暂重试。"""
        last_exc: Exception | None = None
        for attempt in range(retries + 1):
            try:
                self.server.start(port, bind)
                return True
            except OSError as exc:
                last_exc = exc
                if attempt < retries and self._is_address_in_use(exc):
                    self._set_status(tr("端口还在释放，正在重试回传…"), "#b45309", "warn")
                    self._set_hint(
                        tr("SPT 服务器可能还没完全退出，程序正在重试绑定回传端口。"),
                        "#b45309",
                    )
                    self.update_idletasks()
                    time.sleep(0.6)
                    continue
                if bind not in ("0.0.0.0", "127.0.0.1") and (
                    getattr(exc, "winerror", None) == 10049
                    or getattr(exc, "errno", None) == 99
                ):
                    self.log(
                        "warn",
                        f"{bind} 不是本机地址，实际绑定 127.0.0.1；连接信息仍使用 {bind}",
                    )
                    bind = "127.0.0.1"
                    try:
                        self.server.start(port, bind)
                        return True
                    except Exception as retry_exc:
                        last_exc = retry_exc
                break
            except Exception as exc:
                last_exc = exc
                break
        self._show_listen_error(port, last_exc or OSError("回传端口未能启动"))
        return False

    @staticmethod
    def _is_address_in_use(exc: OSError) -> bool:
        return getattr(exc, "winerror", None) == 10048 or getattr(exc, "errno", None) == 98

    def stop_listen(self) -> None:
        if not self.server.running:
            return
        self._cancel_serve_stop()
        self._downloaded.clear()
        port = self.server.port
        was_serve = self._mode == MODE_SERVE
        self.server.stop()
        self._mode = MODE_RECEIVE
        self._snapshot_server_state()
        self.btn_receive.configure(text=tr("开始收档"), state="normal")
        self.btn_start_server.configure(state="disabled")
        self.btn_serve.configure(state="disabled")
        self.ent_port.configure(state="normal")
        self.lamp.set("off")
        self.lbl_status.configure(text=tr("已停止回传") if was_serve else tr("已停止收档"), foreground="#6b7280")
        self.log("info", f"停止{'回传' if was_serve else '收档'} {port}")
        self._refresh_primary()

    def start_server(self) -> None:
        if self.server.running and self.server.uploading:
            self._set_hint(tr("仍有队友存档正在上传，请等待上传完成后再启动服务器。"), "#b45309")
            return
        path = self.var_server.get().strip()
        if not path or not os.path.isfile(path):
            messagebox.showwarning("服务器程序路径无效", "请先选择 SPT.Server.exe。")
            return
        try:
            with open(path, "rb") as handle:
                handle.read(2)
        except OSError as exc:
            messagebox.showwarning("服务器程序不可读", f"无法读取服务器程序：\n{path}\n\n{exc}")
            return
        profile_dir = self.var_dir.get().strip().strip('"')
        expected = self._guess_server_path(profile_dir)
        if expected and os.path.normcase(expected) != os.path.normcase(path):
            self.log(
                "warn",
                f"服务器程序与存档目录可能不属于同一套 SPT：{path}；仍按填写的路径启动。",
            )
        hit = winproc.server_running()
        if hit:
            messagebox.showinfo("服务器已在运行", f"检测到 {hit}，不需要重复启动。")
            return
        self._mode = MODE_RECEIVE
        self._server_finished = False
        self._last_server_exit_code = None
        self._cancel_serve_stop()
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
        self.btn_receive.configure(text=tr("开始收档"), state="disabled")
        self.btn_start_server.configure(state="disabled")
        self.btn_serve.configure(state="normal")
        self.log("ok", f"已启动服务器：{path}")
        self.lamp.set("ok")
        self.lbl_status.configure(text=tr("服务器运行中 · 对局结束后点击“散场并回传”"), foreground="#15803d")
        self._set_hint(tr("服务器已启动。请让队友进入游戏；对局结束后点击上方主按钮完成散场。"), "#15803d")
        self._refresh_primary()
        self.app.show_banner("服务器已启动；对局结束后点击“散场并回传”，队友即可拉取存档", "ok")

    def serve(self) -> None:
        if self.server.running and self.server.uploading:
            self._set_hint(
                tr("仍有队友存档正在上传，请等待上传完成后再散场。"),
                "#b45309",
            )
            return
        if self._server_running_by_us():
            if not messagebox.askyesno(
                "确认散场",
                "将关闭由本程序启动的 SPT 服务器，并切换至回传模式。\n"
                "请确认所有队友均已退出游戏。\n\n是否继续？",
            ):
                return
            self._set_hint(tr("正在关闭服务器并准备回传…"), "#b45309")
            self.update_idletasks()
            self._stop_server_process()
        elif self._server_proc is not None:
            # 进程已经退出但轮询还没来得及处理：清掉陈旧句柄，避免进入
            # 回传模式后又被“服务器已退出”状态覆盖。
            self._stop_server_process()
        if self._server_finished and self._last_server_exit_code not in (0, None):
            if not messagebox.askyesno(
                "服务器异常退出",
                "服务器上次不是正常退出，最新存档可能没有完整写入。\n"
                "建议先查看服务器日志并确认存档，再继续回传。\n\n仍要进入回传吗？",
            ):
                return
        hit = winproc.server_running()
        if hit:
            messagebox.showwarning(
                "服务器还在运行",
                f"检测到 {hit} 仍在运行。\n请先手动完全关闭服务器，再点击“散场并回传”。",
            )
            return
        if self.server.running:
            self.stop_listen()
        self._mode = MODE_SERVE
        if not self.start_listen(serve=True, retries=2):
            self._server_finished = True
            self._set_hint(
                tr("回传没有启动成功。请确认 SPT 服务器已完全退出；若端口仍被占用，请稍后再点一次。"),
                "#b91c1c",
            )
            self._refresh_primary()
            self.app.show_banner("回传未启动；请检查服务器进程和端口", "warn")
            return
        self.app.show_banner("已进入散场回传模式，队友可以拉取存档", "ok")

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
        self._server_finished = True
        self._last_server_exit_code = code
        self.lamp.set("bad")
        if code in (0, None):
            self.lbl_status.configure(
                text=tr(f"服务器已退出（代码 {code}）· 可重新启动或散场"), foreground="#b91c1c")
        else:
            self.lbl_status.configure(
                text=tr(f"服务器异常退出（代码 {code}）· 请先检查日志"), foreground="#b91c1c")
        if not self.server.running:
            self.btn_receive.configure(text=tr("开始收档"), state="normal")
            self.ent_port.configure(state="normal")
        self.btn_start_server.configure(state="normal")
        self.btn_serve.configure(state="normal")
        self.log("err", f"SPT 服务器已退出（退出码 {code}），未自动重启")
        self._refresh_primary()
        if code in (0, None):
            self.app.show_banner("服务器已退出；可重新启动，或点击“散场”让队友拉取存档", "warn")
        else:
            self.app.show_banner(
                "服务器异常退出；请先确认存档，再点击“散场并回传”", "warn")

    def _stop_server_process(self) -> None:
        self._cancel_server_poll()
        proc = self._server_proc
        self._server_proc = None
        if proc is None:
            return
        try:
            code = proc.poll()
        except Exception:
            code = None
        if code is not None:
            self._server_finished = True
            self._last_server_exit_code = code
            return
        try:
            if os.name == "nt":
                # 先尝试正常关闭，让 SPT 有机会写完存档；无响应再强制结束。
                try:
                    subprocess.run(
                        ["taskkill", "/PID", str(proc.pid), "/T"],
                        capture_output=True,
                        text=True,
                        timeout=4,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    )
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    pass
                except Exception:
                    pass
                if proc.poll() is None:
                    subprocess.run(
                        ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                        capture_output=True,
                        text=True,
                        timeout=10,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    )
                    proc.wait(timeout=5)
            else:
                proc.terminate()
                proc.wait(timeout=8)
        except Exception:
            try:
                proc.kill()
                proc.wait(timeout=3)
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
            self.app.show_banner(f"已收 {nick}，等待其他队友或启动服务器", "ok")
        else:
            self._downloaded.add(pid)
            self.app.show_banner(f"已回传 {nick}，可以关闭程序", "ok")
            self._maybe_schedule_serve_stop()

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
        """零注意力模式：连接码已通过，回传不再弹窗拦截。"""
        if not self._alive:
            return False
        self._log_threadsafe(
            "info",
            f"自动允许回传：{info.get('ip')} 拉取玩家 {info.get('profile_id')} 的存档",
        )
        return True

    # ---------------- 生命周期
    def busy(self) -> bool:
        return self.server.running or self._server_running_by_us()

    def shutdown(self) -> None:
        self._alive = False
        self._cancel_server_poll()
        self._sync()
        try:
            save_config(self.cfg)
        except Exception:
            pass
        # 本程序启动的服务器不能因为关闭界面而变成孤儿进程。
        if self._server_proc is not None:
            self._stop_server_process()
        self.server.stop()

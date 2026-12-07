# -*- coding: utf-8 -*-
"""开服端面板：接收上传、提供回传、启动服务器。"""

from __future__ import annotations

import os
import queue
import shutil
import socket
import subprocess
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .. import winproc
from ..config import Config, ensure_host_code, save_config
from ..fika import inspect_fika_backend, sync_fika_backend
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
        self._mode = MODE_RECEIVE
        self._server_finished = False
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
        self.lbl_hint = ttk.Label(
            hero,
            text="请点击下方主按钮开始收档；待队友上传完成后，再次点击该按钮启动服务器。",
            foreground="#4b5563",
            wraplength=680,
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
        self.var_conn = tk.StringVar()
        self.lbl_conn = ttk.Label(
            conn_box, textvariable=self.var_conn, foreground="#111827",
            justify="left", wraplength=640,
        )
        self.lbl_conn.pack(side="left", fill="x", expand=True)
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
            outer, text="显示高级设置 ▸", command=self._toggle_advanced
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
        ttk.Label(row2, text="监听端口").pack(side="left")
        self.var_port = tk.StringVar()
        self.ent_port = ttk.Entry(row2, textvariable=self.var_port, width=8)
        self.ent_port.pack(side="left", padx=(8, 16))
        ttk.Label(row2, text="监听 IP").pack(side="left")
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
        for var in (self.var_dir, self.var_code, self.var_auth):
            var.trace_add("write", lambda *_: self._snapshot_server_state())
        for var in (self.var_ip, self.var_port, self.var_code, self.var_auth):
            var.trace_add("write", lambda *_: self._refresh_connection_info())

        row6 = ttk.Frame(box)
        row6.pack(fill="x", pady=(8, 0))
        ttk.Label(row6, text="服务器程序路径").pack(side="left")
        self.var_server = tk.StringVar()
        self.ent_server = ttk.Entry(row6, textvariable=self.var_server)
        self.ent_server.pack(side="left", fill="x", expand=True, padx=(8, 6))
        ttk.Button(row6, text="浏览…", width=8, command=self._browse_server).pack(side="left")

        manual = ttk.Frame(self.advanced)
        manual.pack(fill="x", pady=(8, 0))
        self.btn_receive = ttk.Button(manual, text="开始收档", width=10, command=self.toggle_receive)
        self.btn_receive.pack(side="left")
        self.btn_start_server = ttk.Button(manual, text="启动服务器", width=13,
                                           command=self.start_server, state="disabled")
        self.btn_start_server.pack(side="left", padx=(8, 0))
        self.btn_serve = ttk.Button(manual, text="散场", width=8, command=self.serve, state="disabled")
        self.btn_serve.pack(side="left", padx=(8, 0))
        ttk.Button(manual, text="打开备份", width=10, command=self._open_backups).pack(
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
            self.btn_advanced.configure(text="显示高级设置 ▸")
        else:
            self.advanced.pack(fill="x", pady=(8, 0))
            self.btn_advanced.configure(text="收起高级设置 ▴")

    def _toggle_logs(self) -> None:
        if self.txt.winfo_manager():
            self.txt.pack_forget()
            self.btn_logs.configure(text="显示日志 ▸")
        else:
            self.txt.pack(fill="both", expand=True, pady=(6, 0))
            self.btn_logs.configure(text="收起日志 ▾")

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
        self._team.clear()
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.lbl_team.configure(text=tr("已收 0 份"))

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
        self.var_auth.set(cfg.auth_enabled)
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

    def _connection_endpoints(self) -> list[str]:
        port_text = self.var_port.get().strip()
        try:
            port = int(port_text)
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            return []
        bind = self.var_ip.get().strip() or "127.0.0.1"
        endpoints: list[str] = []
        if bind == "0.0.0.0":
            endpoints = [f"{ip}:{port}" for ip in self._local_ipv4_addresses()]
        if not endpoints:
            endpoints = [f"{bind}:{port}"]
        return endpoints

    def _connection_text(self) -> str:
        endpoints = self._connection_endpoints()
        if not endpoints:
            return tr("先在高级设置里填好监听端口。")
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
        text = self._connection_text()
        if not self._connection_endpoints():
            messagebox.showwarning("端口有误", "监听端口必须是 1-65535 之间的数字。")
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
        self._set_hint(tr("监听端口未能启动。请先关闭游戏与 SPT 服务器；若仍失败，请在高级设置中更换端口。"), "#b91c1c")
        self.log("err", f"端口 {port} 无法监听：{exc}")
        self._refresh_primary()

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
        self._server_finished = False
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
            self._set_status(tr(f"检测到 {hit} 仍在运行"), "#b91c1c", "bad")
            self._set_hint(tr("请先完全关闭游戏与 SPT 服务器，再点击主按钮。"), "#b91c1c")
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
        # IP 栏允许填写端口转发 / 内网穿透工具提供的地址，或虚拟网卡地址：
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
        self.btn_receive.configure(text=tr("停止收档") if not serve else tr("停止回传"), state="normal")
        self.ent_port.configure(state="disabled")
        self.ent_ip.configure(state="disabled")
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

    def _check_fika_before_server(self, server_path: str, profile_dir: str,
                                  bind: str, port: int) -> None:
        """启动 SPT 前只读检查 FIKA；只有用户确认才写配置。"""
        try:
            checked = inspect_fika_backend(server_path, profile_dir, bind, port)
            if checked.status == "mismatch":
                prompt = (
                    tr("当前 FIKA 配置：") + f"{checked.old_ip}:{checked.old_port}\n"
                    + tr("本次连接信息：") + f"{checked.new_ip}:{checked.new_port}\n\n"
                    + tr("是否让本程序修改 FIKA 配置？") + "\n"
                    + tr("修改前会自动备份，只改 backendIp 和 backendPort，其余字段不变。") + "\n"
                    + tr("选择「否」将保持客户原有配置，只启动存档摆渡。")
                )
                if messagebox.askyesno(tr("FIKA 配置不一致"), prompt, default=messagebox.NO):
                    fixed = sync_fika_backend(server_path, profile_dir, bind, port)
                    if fixed.status == "fixed":
                        self.log("ok", f"FIKA 后端地址已同步为 {fixed.new_ip}:{fixed.new_port}（备份 {os.path.basename(fixed.backup)}）")
                        self._set_hint(tr("FIKA 网络配置已同步；队友进入大厅后应可正常进入战局。"), "#15803d")
                    elif fixed.status == "error":
                        self.log("warn", f"FIKA 配置未能同步：{fixed.status}")
                else:
                    self.log("info", "已保持 FIKA 配置不变（未获授权修改）")
            elif checked.status in ("error", "no_fields"):
                self.log("warn", f"FIKA 配置未能检查：{checked.status}")
        except Exception as exc:
            # 修 FIKA 失败不能挡住存档摆渡本身。
            self.log("warn", f"检查 FIKA 配置失败：{exc}")

    def stop_listen(self) -> None:
        if not self.server.running:
            return
        port = self.server.port
        was_serve = self._mode == MODE_SERVE
        self.server.stop()
        self._mode = MODE_RECEIVE
        self._snapshot_server_state()
        self.btn_receive.configure(text=tr("开始收档"), state="normal")
        self.btn_start_server.configure(state="disabled")
        self.btn_serve.configure(state="disabled")
        self.ent_port.configure(state="normal")
        self.ent_ip.configure(state="normal")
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
        if self.server.running:
            try:
                listen_port = self.server.port or int(self.var_port.get().strip())
            except ValueError:
                listen_port = 0
            listen_bind = self.server.bind_host or self.var_ip.get().strip() or "127.0.0.1"
            self._check_fika_before_server(path, profile_dir, listen_bind, listen_port)
        self._mode = MODE_RECEIVE
        self._server_finished = False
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
        if self._server_running_by_us():
            if not messagebox.askyesno(
                "确认散场",
                "将关闭由本程序启动的 SPT 服务器，并切换至回传模式。\n"
                "请确认所有队友均已退出游戏。\n\n是否继续？",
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
                f"检测到 {hit} 仍在运行。\n请先手动完全关闭服务器，再点击“散场”。",
            )
            return
        if self.server.running:
            self.stop_listen()
        self._mode = MODE_SERVE
        self.start_listen(serve=True)
        if self.server.running:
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
        self.lamp.set("bad")
        self.lbl_status.configure(
            text=tr(f"服务器已退出（代码 {code}）· 可重新启动或散场"), foreground="#b91c1c")
        if not self.server.running:
            self.btn_receive.configure(text=tr("开始收档"), state="normal")
            self.ent_port.configure(state="normal")
            self.ent_ip.configure(state="normal")
        self.btn_start_server.configure(state="normal")
        self.btn_serve.configure(state="normal")
        self.log("err", f"SPT 服务器已退出（退出码 {code}），未自动重启")
        self._refresh_primary()
        self.app.show_banner("服务器已退出；可重新启动，或点击“散场”让队友拉取存档", "warn")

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

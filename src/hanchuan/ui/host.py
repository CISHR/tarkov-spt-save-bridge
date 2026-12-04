# -*- coding: utf-8 -*-
"""开服端面板：接收上传、提供回传、启动服务器。"""

from __future__ import annotations

import os
import queue
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .. import winproc
from ..config import Config, ensure_host_code, save_config
from ..profiles import ProfileInfo, scan_profiles
from ..transfer import MODE_RECEIVE, MODE_SERVE, TransferServer
from .widgets import Lamp, fmt_size, open_folder


class HostPanel(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.root = app.root
        self.cfg: Config = app.cfg
        self._q: queue.Queue = queue.Queue()
        self._alive = True
        self._auto_started = False
        self._server_proc: subprocess.Popen | None = None
        self._team: dict[str, dict] = {}
        self.var_mode = tk.StringVar(value=MODE_RECEIVE)

        self.server = TransferServer(
            get_profile_dir=lambda: self.var_dir.get().strip(),
            get_code=self._current_code,
            get_mode=lambda: self.var_mode.get(),
            log=self._log_threadsafe,
            on_event=self._event_threadsafe,
            ask_download=self._ask_download,
        )

        self._build()
        self._load()
        self.root.after(80, self._drain)

    # ---------------- UI
    def _build(self) -> None:
        outer = ttk.Frame(self, padding=14)
        outer.pack(fill="both", expand=True)

        top = ttk.Frame(outer)
        top.pack(fill="x")
        ttk.Label(top, text="开服端", font=("Microsoft YaHei UI", 15, "bold")).pack(side="left")
        ttk.Label(top, text="这台电脑跑 SPT / FIKA，负责收档与回传",
                  foreground="#6b7280").pack(side="left", padx=(10, 0))

        # 配置
        box = ttk.LabelFrame(outer, text=" 监听与存档 ", padding=10)
        box.pack(fill="x", pady=(10, 0))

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
        ttk.Label(row2, text="绑定地址").pack(side="left")
        self.var_bind = tk.StringVar()
        self.cmb_bind = ttk.Combobox(row2, textvariable=self.var_bind, state="readonly", width=22,
                                     values=["仅本机（推荐，隧道）", "局域网（0.0.0.0）"])
        self.cmb_bind.pack(side="left", padx=(8, 0))

        row3 = ttk.Frame(box)
        row3.pack(fill="x", pady=(8, 0))
        ttk.Label(row3, text="连接码").pack(side="left")
        self.var_code = tk.StringVar()
        self.ent_code = ttk.Entry(row3, textvariable=self.var_code, width=10)
        self.ent_code.pack(side="left", padx=(8, 6))
        self.var_show = tk.BooleanVar(value=True)
        ttk.Checkbutton(row3, text="显示", variable=self.var_show,
                        command=self._toggle_show).pack(side="left")
        ttk.Button(row3, text="复制", width=6, command=self._copy_code).pack(side="left", padx=(8, 0))
        ttk.Button(row3, text="换一个", width=8, command=self._regen_code).pack(side="left", padx=(6, 0))
        self.var_auth = tk.BooleanVar(value=True)
        ttk.Checkbutton(row3, text="启用连接码", variable=self.var_auth,
                        command=self._toggle_auth).pack(side="left", padx=(12, 0))

        # 控制
        box2 = ttk.LabelFrame(outer, text=" 运行状态 ", padding=10)
        box2.pack(fill="x", pady=(10, 0))
        row5 = ttk.Frame(box2)
        row5.pack(fill="x")
        self.lamp = Lamp(row5)
        self.lamp.pack(side="left", padx=(2, 6))
        self.lbl_status = ttk.Label(row5, text="未开始接收", foreground="#6b7280")
        self.lbl_status.pack(side="left")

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
        box4 = ttk.LabelFrame(outer, text=" 开局 / 散场 ", padding=10)
        box4.pack(fill="x", pady=(10, 0))
        row6 = ttk.Frame(box4)
        row6.pack(fill="x")
        ttk.Label(row6, text="服务器路径").pack(side="left")
        self.var_server = tk.StringVar()
        self.ent_server = ttk.Entry(row6, textvariable=self.var_server)
        self.ent_server.pack(side="left", fill="x", expand=True, padx=(8, 6))
        ttk.Button(row6, text="浏览…", width=8, command=self._browse_server).pack(side="left")

        row7 = ttk.Frame(box4)
        row7.pack(fill="x", pady=(8, 0))
        self.var_expected = tk.StringVar(value="1")
        ttk.Label(row7, text="队伍人数").pack(side="left")
        ttk.Spinbox(row7, from_=1, to=64, width=4, textvariable=self.var_expected).pack(side="left", padx=(6, 14))
        self.var_confirm = tk.BooleanVar(value=True)
        ttk.Checkbutton(row7, text="每次回传需确认", variable=self.var_confirm).pack(side="left")
        self.var_auto = tk.BooleanVar(value=False)
        ttk.Checkbutton(row7, text="收齐后自动启动服务器", variable=self.var_auto).pack(side="left", padx=(14, 0))
        actions = ttk.Frame(row7)
        actions.pack(side="right")
        self.btn_receive = ttk.Button(actions, text="开始接收", width=10, command=self.toggle_receive)
        self.btn_receive.pack(side="left")
        self.btn_start_server = ttk.Button(actions, text="启动服务器", width=13, command=self.start_server,
                                           state="disabled")
        self.btn_start_server.pack(side="left", padx=(8, 0))
        self.btn_serve = ttk.Button(actions, text="散场", width=8, command=self.serve, state="disabled")
        self.btn_serve.pack(side="left", padx=(8, 0))

        # 日志
        ttk.Label(outer, text="日志").pack(anchor="w", pady=(10, 4))
        self.txt = tk.Text(outer, height=5, state="disabled", font=("Consolas", 9),
                           background="#111827", foreground="#d1d5db", relief="flat")
        self.txt.pack(fill="both", expand=True)
        for tag, color in (("info", "#d1d5db"), ("ok", "#86efac"), ("warn", "#fbbf24"), ("err", "#fca5a5")):
            self.txt.tag_configure(tag, foreground=color)

    # ---------------- 配置
    def _load(self) -> None:
        cfg = self.cfg
        self.var_dir.set(cfg.host_profile_dir)
        self.var_port.set(cfg.listen_port)
        self.var_bind.set("局域网（0.0.0.0）" if cfg.bind_host == "0.0.0.0" else "仅本机（推荐，隧道）")
        self.var_auth.set(cfg.auth_enabled)
        if cfg.auth_enabled and not cfg.connect_code:
            ensure_host_code(cfg)
            try:
                save_config(cfg)
            except Exception:
                pass
        self.var_code.set(cfg.connect_code)
        self.var_server.set(cfg.server_path)
        self.var_expected.set(str(cfg.expected_players))
        self.var_confirm.set(cfg.confirm_download)
        self.var_auto.set(cfg.auto_start_server)
        self._toggle_show()
        self._toggle_auth()
        self.var_mode.set(MODE_RECEIVE)

    def _sync(self) -> None:
        cfg = self.cfg
        cfg.host_profile_dir = self.var_dir.get().strip()
        cfg.listen_port = self.var_port.get().strip()
        cfg.bind_host = "0.0.0.0" if self.var_bind.get().startswith("局域网") else "127.0.0.1"
        cfg.auth_enabled = bool(self.var_auth.get())
        cfg.connect_code = self.var_code.get().strip()
        cfg.server_path = self.var_server.get().strip()
        try:
            cfg.expected_players = max(1, min(64, int(self.var_expected.get())))
        except ValueError:
            cfg.expected_players = 1
        cfg.confirm_download = bool(self.var_confirm.get())
        cfg.auto_start_server = bool(self.var_auto.get())
        if cfg.auth_enabled and not cfg.connect_code:
            ensure_host_code(cfg)
            self.var_code.set(cfg.connect_code)

    # ---------------- 小动作
    def _toggle_show(self) -> None:
        self.ent_code.configure(show="" if self.var_show.get() else "•")

    def _toggle_auth(self) -> None:
        enabled = bool(self.var_auth.get())
        self.ent_code.configure(state="normal" if enabled else "disabled")
        if enabled and not self.var_code.get().strip():
            self._regen_code()

    def _regen_code(self) -> None:
        from ..protocol import gen_connect_code
        self.var_code.set(gen_connect_code())
        self._sync()
        try:
            save_config(self.cfg)
        except Exception:
            pass

    def _copy_code(self) -> None:
        code = self.var_code.get().strip()
        if not code:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(code)
        self.log("info", "连接码已复制到剪贴板")

    def _browse_dir(self) -> None:
        path = filedialog.askdirectory(title="选择 SPT 存档目录（...\\user\\profiles）",
                                       initialdir=self.var_dir.get() or None)
        if path:
            self.var_dir.set(os.path.normpath(path))
            self._sync()

    def _open_dir(self) -> None:
        open_folder(self.var_dir.get().strip())

    def _browse_server(self) -> None:
        path = filedialog.askopenfilename(title="选择 SPT.Server.exe",
                                          filetypes=[("可执行文件", "*.exe"), ("所有文件", "*.*")])
        if path:
            self.var_server.set(os.path.normpath(path))
            self._sync()

    def _current_code(self) -> str:
        return self.var_code.get().strip() if self.var_auth.get() else ""

    # ---------------- 监听
    def toggle_receive(self) -> None:
        if self.server.running:
            self.stop_listen()
        else:
            self.start_listen()

    def start_listen(self, *, serve: bool = False) -> None:
        if self.server.running:
            return
        self._sync()
        try:
            port = int(self.var_port.get().strip())
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            messagebox.showwarning("端口有误", "监听端口必须是 1-65535 之间的数字。")
            return
        directory = self.var_dir.get().strip()
        if not directory or not os.path.isdir(directory):
            messagebox.showwarning("存档目录无效", "请先选择存在的 SPT profiles 目录。")
            return
        hit = winproc.server_running()
        if hit:
            messagebox.showwarning("请先关闭 SPT 服务器",
                                   f"检测到 {hit} 正在运行。\n接收/回传与 FIKA 互斥，请先关闭服务器。")
            return
        bind = "0.0.0.0" if self.var_bind.get().startswith("局域网") else "127.0.0.1"
        try:
            self.server.start(port, bind)
        except OSError as exc:
            self.lamp.set("bad")
            self.lbl_status.configure(text=f"监听失败：{exc}", foreground="#b91c1c")
            messagebox.showerror("监听失败", f"端口 {port} 无法监听：{exc}\n\n常见原因：端口被占用，或隧道映射冲突。")
            return
        self.btn_receive.configure(text="停止接收" if not serve else "停止回传", state="normal")
        self.ent_port.configure(state="disabled")
        self.cmb_bind.configure(state="disabled")
        self.lamp.set("ok")
        mode = "收档" if self.var_mode.get() == MODE_RECEIVE else "回传"
        self.lbl_status.configure(text=f"{'回传中' if serve else '接收中'} · {bind}:{port} · {mode}", foreground="#15803d")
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
        was_serve = self.var_mode.get() == MODE_SERVE
        self.server.stop()
        self.var_mode.set(MODE_RECEIVE)
        self.btn_receive.configure(text="开始接收", state="normal")
        self.btn_start_server.configure(state="disabled")
        self.btn_serve.configure(state="disabled")
        self.ent_port.configure(state="normal")
        self.cmb_bind.configure(state="readonly")
        self.lamp.set("off")
        self.lbl_status.configure(text="已停止回传" if was_serve else "已停止接收", foreground="#6b7280")
        self.log("info", f"停止{'回传' if was_serve else '接收'} {port}")

    def start_server(self) -> None:
        path = self.var_server.get().strip()
        if not path or not os.path.isfile(path):
            messagebox.showwarning("服务器路径无效", "请先选择 SPT.Server.exe。")
            return
        hit = winproc.server_running()
        if hit:
            messagebox.showinfo("服务器已在运行", f"检测到 {hit}，不需要重复启动。")
            return
        self.var_mode.set(MODE_RECEIVE)
        if self.server.running:
            self.stop_listen()
        try:
            cwd = os.path.dirname(path)
            flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
            self._server_proc = subprocess.Popen([path], cwd=cwd, creationflags=flags)
        except Exception as exc:
            self._server_proc = None
            messagebox.showerror("启动失败", f"无法启动服务器：{exc}")
            return
        self._auto_started = False
        self.btn_receive.configure(text="开始接收", state="disabled")
        self.btn_start_server.configure(state="disabled")
        self.btn_serve.configure(state="normal")
        self.log("ok", f"已启动服务器：{path}")
        self.lamp.set("ok")
        self.lbl_status.configure(text="服务器已启动 · 打完后点「散场」", foreground="#15803d")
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
        hit = winproc.server_running()
        if hit:
            messagebox.showwarning(
                "服务器还在运行",
                f"检测到 {hit} 仍在运行。\n请先手动完全关闭服务器，再点「散场」。",
            )
            return
        if self.server.running:
            self.stop_listen()
        self.var_mode.set(MODE_SERVE)
        self._auto_started = False
        self.start_listen(serve=True)
        if self.server.running:
            self.app.show_banner("已进入散场回传，队友可以拉取存档", "ok")

    def _server_running_by_us(self) -> bool:
        return self._server_proc is not None and self._server_proc.poll() is None

    def _stop_server_process(self) -> None:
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
        try:
            while True:
                kind, payload = self._q.get_nowait()
                if kind == "log":
                    self.log(*payload)
                else:
                    self._apply_event(payload)
        except queue.Empty:
            pass
        if self._alive:
            self.root.after(80, self._drain)

    def log(self, level: str, text: str) -> None:
        import datetime
        stamp = datetime.datetime.now().strftime("%H:%M:%S")
        self.txt.configure(state="normal")
        self.txt.insert("end", f"[{stamp}] {text}\n", level)
        lines = int(self.txt.index("end-1c").split(".")[0])
        if lines > 800:
            self.txt.delete("1.0", f"{lines - 680}.0")
        self.txt.see("end")
        self.txt.configure(state="disabled")

    def _apply_event(self, event: dict) -> None:
        pid = str(event.get("profile_id") or "")
        if not pid:
            return
        action = str(event.get("action") or "")
        row = self._team.get(pid)
        nick = self._nickname(pid)
        values = (nick, "已回传" if event.get("kind") == "download" else "已上传",
                  str(event.get("time") or "")[-8:])
        if row:
            self.tree.item(row, values=values)
        else:
            row = self.tree.insert("", "end", text=pid, values=values)
            self._team[pid] = row
        if event.get("kind") == "upload":
            count = sum(1 for iid in self._team.values()
                        if self.tree.item(iid, "values")[1] == "已上传")
            self.lbl_team.configure(text=f"已收 {count} 份 / 预期 {self.var_expected.get()} 份")
            self.app.show_banner(f"已接收 {nick}，等待其他队友或启动服务器", "ok")
            if self.var_auto.get() and not self._auto_started:
                try:
                    expected = max(1, int(self.var_expected.get()))
                except ValueError:
                    expected = 1
                if count >= expected:
                    self._auto_started = True
                    self.root.after(500, self.start_server)
        else:
            self.app.show_banner(f"已回传 {nick}，可以关闭程序", "ok")

    def _nickname(self, pid: str) -> str:
        try:
            directory = self.var_dir.get().strip()
            path = os.path.join(directory, pid + ".json")
            if os.path.isfile(path):
                info = ProfileInfo(path=path, profile_id=pid, nickname="", size=0, mtime=0)
                from ..profiles import read_profile
                info = read_profile(path)
                return info.nickname or "-"
        except Exception:
            pass
        return "-"

    def _ask_download(self, info: dict) -> bool:
        if not self.var_confirm.get():
            return True
        result: dict[str, bool] = {}
        done = threading.Event()

        def ask() -> None:
            try:
                result["ok"] = messagebox.askyesno(
                    "回传请求",
                    f"{info.get('ip')} 请求拉取玩家 {info.get('profile_id')} 的存档\n"
                    f"大小：{fmt_size(int(info.get('size') or 0))}\n\n是否允许？",
                )
            finally:
                done.set()

        self.root.after(0, ask)
        if not done.wait(120):
            return False
        return bool(result.get("ok"))

    # ---------------- 生命周期
    def busy(self) -> bool:
        return self.server.running

    def shutdown(self) -> None:
        self._alive = False
        self._sync()
        try:
            save_config(self.cfg)
        except Exception:
            pass
        self.server.stop()

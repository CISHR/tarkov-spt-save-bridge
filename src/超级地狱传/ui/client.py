# -*- coding: utf-8 -*-
"""加入端面板：上传自己的存档、散场后拉回。"""

from __future__ import annotations

import os
import queue
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .. import winproc
from ..config import Config, save_config
from ..i18n import tr
from ..profiles import ProfileInfo, scan_profiles
from ..transfer import MODE_RECEIVE, MODE_SERVE, Result
from ..transfer import download as transfer_download
from ..transfer import ping as transfer_ping
from ..transfer import upload as transfer_upload
from .connection import parse_connection_text
from .friendly import friendly_error
from .widgets import Lamp, ToggleSwitch, fmt_size, localize_tree, open_folder


class ClientPanel(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.root = app.root
        self.cfg: Config = app.cfg
        self._q: queue.Queue = queue.Queue()
        self._alive = True
        self._ping_token = 0
        self._ping_ok = False
        self._host_mode = ""
        self._profiles: dict[str, ProfileInfo] = {}
        self._busy = False
        self._cancel = threading.Event()
        self._ready = False
        self._refresh_job: str | None = None
        self._uploaded = False
        self._downloaded = False
        self._waiting_for_host = False
        self._auto_action = False
        self._ping_inflight = False
        self._quiet_ping = False
        self._last_mode = ""
        self._advanced_open = False
        self._logs_open = False
        self._poll_job: str | None = None

        self._build()
        self._load()
        localize_tree(self)
        self.root.after(80, self._drain)

    # ---------------- UI
    def _build(self) -> None:
        outer = ttk.Frame(self, padding=14)
        outer.pack(fill="both", expand=True)

        hero = ttk.LabelFrame(outer, text=" 一键联机 ", padding=14)
        hero.pack(fill="x")

        self.lbl_hint = tk.Label(
            hero,
            background="#f0f0f0",
            anchor="w",
            text="请选择本机存档，然后点击下方主按钮。程序将根据主机状态自动执行上传或拉取。",
            foreground="#4b5563",
            wraplength=680,
            height=2,
            justify="left",
        )
        self.lbl_hint.pack(anchor="w", pady=(0, 10))

        row2 = ttk.Frame(hero)
        row2.pack(fill="x")
        ttk.Label(row2, text="本机存档").pack(side="left")
        self.var_profile = tk.StringVar()
        self.cmb_profile = ttk.Combobox(row2, textvariable=self.var_profile, state="readonly")
        self.cmb_profile.pack(side="left", fill="x", expand=True, padx=(8, 6))
        self.cmb_profile.bind("<<ComboboxSelected>>", lambda _e: self._profile_changed())
        ttk.Button(row2, text="刷新", width=8, command=self.refresh_profiles).pack(side="left")
        self.lbl_profile = ttk.Label(hero, text="尚未识别到存档文件", foreground="#6b7280")
        self.lbl_profile.pack(anchor="w", pady=(6, 0))

        status_row = ttk.Frame(hero)
        status_row.pack(fill="x", pady=(12, 0))
        self.lamp = Lamp(status_row)
        self.lamp.pack(side="left", padx=(2, 6))
        self.lbl_status = ttk.Label(status_row, text="尚未连接主机", foreground="#6b7280")
        self.lbl_status.pack(side="left")
        self.progress = ttk.Progressbar(status_row, mode="determinate", length=220)

        action_row = ttk.Frame(hero)
        action_row.pack(fill="x", pady=(12, 0))
        self.btn_primary = ttk.Button(
            action_row, text="连接主机", width=26, command=self.primary_action
        )
        self.btn_primary.pack(side="left")
        self.btn_cancel = ttk.Button(
            action_row, text="取消", width=6, command=self.cancel, state="disabled"
        )
        self.btn_cancel.pack(side="left", padx=(8, 0))

        paste_box = ttk.LabelFrame(hero, text=" 主机连接信息（可选） ", padding=8)
        paste_box.pack(fill="x", pady=(12, 0))
        self.var_paste = tk.StringVar()
        self.ent_paste = ttk.Entry(paste_box, textvariable=self.var_paste)
        self.ent_paste.pack(side="left", fill="x", expand=True)
        self.ent_paste.bind("<Return>", lambda _e: self._apply_connection_text())
        ttk.Button(
            paste_box, text="应用连接信息", width=13, command=self._apply_connection_text
        ).pack(side="left", padx=(8, 0))

        self.btn_advanced = ttk.Button(
            outer, text="显示高级设置 ▸", width=16, command=self._toggle_advanced
        )
        self.btn_advanced.pack(anchor="w", pady=(10, 0))

        self.advanced = ttk.Frame(outer)

        box1 = ttk.LabelFrame(self.advanced, text=" 存档与连接（高级） ", padding=10)
        box1.pack(fill="x")

        row = ttk.Frame(box1)
        row.pack(fill="x")
        ttk.Label(row, text="存档目录").pack(side="left")
        self.var_dir = tk.StringVar()
        self.ent_dir = ttk.Entry(row, textvariable=self.var_dir)
        self.ent_dir.pack(side="left", fill="x", expand=True, padx=(8, 6))
        self.var_dir.trace_add("write", lambda *_: self._schedule_refresh())
        ttk.Button(row, text="浏览…", width=8, command=self._browse_dir).pack(side="left")
        ttk.Button(row, text="打开", width=6, command=lambda: open_folder(self.var_dir.get().strip())).pack(
            side="left", padx=(6, 0))

        row3 = ttk.Frame(box1)
        row3.pack(fill="x", pady=(8, 0))
        ttk.Label(row3, text="主机地址").pack(side="left")
        self.var_ip = tk.StringVar()
        self.ent_ip = ttk.Entry(row3, textvariable=self.var_ip, width=18)
        self.ent_ip.pack(side="left", padx=(8, 16))
        ttk.Label(row3, text="端口").pack(side="left")
        self.var_port = tk.StringVar()
        self.ent_port = ttk.Entry(row3, textvariable=self.var_port, width=8)
        self.ent_port.pack(side="left", padx=(8, 0))

        row4 = ttk.Frame(box1)
        row4.pack(fill="x", pady=(8, 0))
        row4.columnconfigure(1, weight=1)
        row4.rowconfigure(0, minsize=32)
        self.var_use_code = tk.BooleanVar(value=False)
        self.sw_code = ToggleSwitch(row4, text="使用连接码", variable=self.var_use_code,
                                    command=self._toggle_code)
        self.sw_code.grid(row=0, column=0, sticky="w")
        self.code_row = ttk.Frame(row4)
        self.code_row.grid(row=0, column=1, sticky="w", padx=(12, 0))
        self.code_inner = ttk.Frame(self.code_row)
        self.code_inner.pack(anchor="w")
        ttk.Label(self.code_inner, text="连接码").pack(side="left")
        self.var_code = tk.StringVar()
        self.ent_code = ttk.Entry(self.code_inner, textvariable=self.var_code, width=12)
        self.ent_code.pack(side="left", padx=(8, 0))

        for var in (self.var_ip, self.var_port, self.var_code):
            var.trace_add("write", lambda *_: self.invalidate_ping())

        row5 = ttk.Frame(box1)
        row5.pack(fill="x", pady=(8, 0))
        ttk.Label(row5, text="启动器路径（可选）").pack(side="left")
        self.var_launcher = tk.StringVar()
        self.ent_launcher = ttk.Entry(row5, textvariable=self.var_launcher)
        self.ent_launcher.pack(side="left", fill="x", expand=True, padx=(8, 6))
        ttk.Button(row5, text="浏览…", width=8, command=self._browse_launcher).pack(side="left")
        ttk.Button(row5, text="打开", width=6, command=self._open_launcher).pack(side="left", padx=(6, 0))

        manual = ttk.Frame(self.advanced)
        manual.pack(fill="x", pady=(8, 0))
        self.btn_test = ttk.Button(manual, text="仅测试连接", width=12, command=self.test_conn)
        self.btn_test.pack(side="left")
        self.btn_upload = ttk.Button(manual, text="手动上传", width=14,
                                     command=self.upload, state="disabled")
        self.btn_upload.pack(side="left", padx=(8, 0))
        self.btn_download = ttk.Button(manual, text="手动拉取", width=16,
                                       command=self.download, state="disabled")
        self.btn_download.pack(side="left", padx=(8, 0))
        ttk.Button(manual, text="打开备份", width=14, command=self._open_backups).pack(
            side="left", padx=(8, 0))

        self.btn_logs = ttk.Button(outer, text="显示日志 ▸", command=self._toggle_logs)
        self.btn_logs.pack(anchor="w", pady=(8, 0))

        self.txt = tk.Text(outer, height=6, state="disabled", font=("Consolas", 9),
                           background="#111827", foreground="#d1d5db", relief="flat")
        for tag, color in (("info", "#d1d5db"), ("ok", "#86efac"), ("warn", "#fbbf24"), ("err", "#fca5a5")):
            self.txt.tag_configure(tag, foreground=color)

    def _toggle_advanced(self) -> None:
        self._advanced_open = not self._advanced_open
        if self._advanced_open:
            self.advanced.pack(fill="x", pady=(8, 0))
            self.btn_advanced.configure(text=tr("收起高级设置 ▴"))
        else:
            self.advanced.pack_forget()
            self.btn_advanced.configure(text=tr("显示高级设置 ▸"))

    def _toggle_logs(self) -> None:
        self._logs_open = not self._logs_open
        if self._logs_open:
            self.txt.pack(fill="both", expand=True, pady=(6, 0))
            self.btn_logs.configure(text=tr("收起日志 ▾"))
        else:
            self.txt.pack_forget()
            self.btn_logs.configure(text=tr("显示日志 ▸"))

    def _set_hint(self, text: str, color: str = "#4b5563") -> None:
        self.lbl_hint.configure(text=text, foreground=color)

    def _set_status(self, text: str, color: str = "#6b7280", lamp: str = "off") -> None:
        self.lbl_status.configure(text=text, foreground=color)
        self.lamp.set(lamp)

    def _apply_connection_text(self) -> None:
        info = parse_connection_text(self.var_paste.get(), self.var_port.get() or "64542")
        if info is None:
            self._set_hint(tr("未能识别地址。请将主机发送的完整连接信息粘贴到此处。"), "#b45309")
            return
        self.var_ip.set(info.host)
        self.var_port.set(info.port)
        if info.code:
            self.var_use_code.set(True)
            self.var_code.set(info.code)
            self._toggle_code()
        self.invalidate_ping()
        self._set_hint(tr(f"已识别主机 {info.host}:{info.port}。请点击下方主按钮继续。"), "#15803d")
        self.log("info", f"从粘贴内容识别连接：{info.host}:{info.port}")
        self.test_conn(silent=True)

    # ---------------- 配置
    def _load(self) -> None:
        cfg = self.cfg
        self.var_dir.set(cfg.client_profile_dir)
        self.var_ip.set(cfg.server_ip)
        self.var_port.set(cfg.server_port)
        self.var_code.set(cfg.connect_code)
        self.var_use_code.set(cfg.client_auth_enabled)
        self.var_launcher.set(cfg.launcher_path)
        if not self.var_dir.get().strip():
            guessed = self._guess_profile_dir(self.var_launcher.get().strip())
            if guessed:
                self.var_dir.set(guessed)
                cfg.client_profile_dir = guessed
                self.log("info", f"自动找到存档目录：{guessed}")
        if cfg.client_profile_dir_ignored:
            cfg.client_profile_dir_ignored = False
            if not self.var_dir.get().strip():
                self._set_hint(
                    tr("检测到临时测试目录，已忽略；请选择实际的 SPT 存档目录。"),
                    "#b45309",
                )
        self._toggle_code()
        self.refresh_profiles()
        self._ready = True
        self._refresh_primary()

    @staticmethod
    def _guess_profile_dir(launcher_path: str) -> str:
        if not launcher_path or not os.path.isfile(launcher_path):
            return ""
        runtime = os.path.dirname(os.path.normpath(launcher_path))
        candidate = os.path.join(runtime, "user", "profiles")
        return candidate if os.path.isdir(candidate) else ""

    def _sync(self) -> None:
        cfg = self.cfg
        cfg.client_profile_dir = self.var_dir.get().strip()
        cfg.server_ip = self.var_ip.get().strip() or "127.0.0.1"
        cfg.server_port = self.var_port.get().strip() or "64542"
        cfg.connect_code = self.var_code.get().strip()
        cfg.client_auth_enabled = bool(self.var_use_code.get())
        cfg.launcher_path = self.var_launcher.get().strip()

    def _toggle_code(self) -> None:
        enabled = bool(self.var_use_code.get())
        if enabled:
            self.code_inner.pack(anchor="w")
            self.ent_code.configure(state="normal")
        else:
            self.code_inner.pack_forget()
            self.ent_code.configure(state="disabled")
        self._sync()
        if self._ready:
            self.invalidate_ping()

    def _current_code(self) -> str:
        return self.var_code.get().strip() if self.var_use_code.get() else ""

    def _browse_dir(self) -> None:
        path = filedialog.askdirectory(title=tr("选择 SPT 存档目录（...\\user\\profiles）"),
                                       initialdir=self.var_dir.get() or None)
        if path:
            self.var_dir.set(os.path.normpath(path))

    def _browse_launcher(self) -> None:
        path = filedialog.askopenfilename(title=tr("选择 SPT.Launcher.exe"),
                                          filetypes=[(tr("可执行文件"), "*.exe"), (tr("所有文件"), "*.*")])
        if path:
            self.var_launcher.set(os.path.normpath(path))
            self._sync()

    # ---------------- 存档
    def _schedule_refresh(self) -> None:
        """输入目录时延迟扫描，避免每敲一个字符都读一遍目录。"""
        if not self._ready or not self._alive:
            return
        if self._refresh_job is not None:
            try:
                self.root.after_cancel(self._refresh_job)
            except Exception:
                pass
        self._refresh_job = self.root.after(250, self._run_refresh)

    def _run_refresh(self) -> None:
        self._refresh_job = None
        if self._alive:
            self.refresh_profiles()

    def refresh_profiles(self) -> None:
        if not self._alive:
            return
        if self._refresh_job is not None:
            try:
                self.root.after_cancel(self._refresh_job)
            except Exception:
                pass
            self._refresh_job = None

        # 刷新会重建标签（含修改时间），先记住 profile_id，避免下载完成后
        # 标签变化把选择悄悄切到列表第一项。
        current_id = ""
        current = self._selected()
        if current is not None:
            current_id = current.profile_id

        directory = self.var_dir.get().strip().strip('"')
        items, skipped = scan_profiles(directory)
        self._profiles = {}
        labels = []
        for item in items:
            label = f"{item.nickname or tr('未命名')} · {item.profile_id} · {fmt_size(item.size)} · {item.mtime_text}"
            labels.append(label)
            self._profiles[label] = item
        self.cmb_profile.configure(values=labels)
        if labels:
            chosen = labels[0]
            if current_id:
                for label, item in self._profiles.items():
                    if item.profile_id == current_id:
                        chosen = label
                        break
            self.var_profile.set(chosen)
            self._profile_changed()
        else:
            self.var_profile.set("")
            self.lbl_profile.configure(text=tr("尚未识别到存档文件" + (f"（跳过 {skipped} 个）" if skipped else "")))
        if skipped and labels:
            self.log("warn", f"有 {skipped} 个文件不是合法存档，已跳过")
        if self._ready:
            self._refresh_primary()

    def _profile_changed(self) -> None:
        item = self._profiles.get(self.var_profile.get())
        if item:
            self.lbl_profile.configure(
                text=tr(f"玩家：{item.nickname or tr('未命名')} · ID：{item.profile_id} · {fmt_size(item.size)} · 最后修改 {item.mtime_text}")
            )
        if self._ready:
            # 选中档位后必须重算主按钮；否则先连接、后选目录时，
            # 按钮会一直停留在“请先选择存档”的禁用状态。
            self._refresh_primary()

    def _selected(self) -> ProfileInfo | None:
        return self._profiles.get(self.var_profile.get())

    # ---------------- 一键流程
    def _refresh_primary(self) -> None:
        button = getattr(self, "btn_primary", None)
        if button is None:
            return
        self._sync_manual_buttons()
        if self._busy:
            button.configure(text=tr("正在传输…"), state="disabled")
            return
        if self._waiting_for_host and not self._ping_ok:
            # 自动轮询会继续；同时保留手动重连入口，避免主机长期离线时
            # 主按钮永久禁用、只能重启程序。
            button.configure(text=tr("重新连接主机"), state="normal")
            return
        if not self._ping_ok:
            button.configure(text=tr("连接主机"), state="normal")
            return
        item = self._selected()
        if item is None:
            button.configure(text=tr("请先选择存档"), state="disabled")
            return
        if self._host_mode == MODE_RECEIVE:
            if self._uploaded:
                button.configure(text=tr("已上传 · 等待主机开服"), state="disabled")
            else:
                button.configure(text=tr("上传本机存档"), state="normal")
        elif self._host_mode == MODE_SERVE:
            if self._downloaded:
                button.configure(text=tr("已拉取 · 可以进入游戏"), state="disabled")
            else:
                button.configure(text=tr("拉取最新存档"), state="normal")
        else:
            button.configure(text=tr("等待主机就绪"), state="disabled")

    def _sync_manual_buttons(self) -> None:
        """手动按钮也遵守当前连接/选档状态，避免可点后弹警告。"""
        if not hasattr(self, "btn_upload"):
            return
        upload_ok = not self._busy and self._can_upload() and self._selected() is not None
        download_ok = not self._busy and self._can_download()
        test_ok = not self._busy and not self._ping_inflight
        self.btn_upload.configure(state="normal" if upload_ok else "disabled")
        self.btn_download.configure(state="normal" if download_ok else "disabled")
        self.btn_test.configure(state="normal" if test_ok else "disabled")

    def primary_action(self) -> None:
        if self._busy:
            return
        if not self._selected():
            self._set_status(tr("未找到存档，请先点击“刷新”"), "#b45309", "bad")
            self._set_hint(tr("若仍未找到，请打开“高级设置”重新选择 profiles 文件夹。"), "#b45309")
            return
        if not self._ping_ok:
            self._auto_action = True
            self.test_conn(silent=True)
            return
        self._do_primary()

    def _do_primary(self) -> None:
        if self._busy:
            return
        if self._host_mode == MODE_RECEIVE:
            self.upload()
        elif self._host_mode == MODE_SERVE:
            self.download()
        else:
            self._set_status(tr("主机尚未就绪，请等待主机点击“开始收档”"), "#b45309", "wait")

    def _auto_connect(self) -> None:
        if not self._alive or self._busy:
            return
        if self.var_ip.get().strip() and self._selected():
            self.test_conn(silent=True)

    def _schedule_poll(self) -> None:
        if not self._alive or self._poll_job is not None:
            return
        try:
            self._poll_job = self.root.after(5000, self._poll_host)
        except Exception:
            self._poll_job = None

    def _poll_host(self) -> None:
        self._poll_job = None
        if not self._alive:
            return
        # 上传后主机会停掉监听去开服，连接会断一段时间；继续轮询，
        # 等它散场重新监听时自动恢复，不能因为一次失败就停掉。
        if not self._busy and (self._uploaded or self._downloaded):
            self.test_conn(silent=True, quiet=True)
        self._schedule_poll()

    # ---------------- 连通
    def _can_upload(self) -> bool:
        return self._ping_ok and self._host_mode in ("", MODE_RECEIVE)

    def _can_download(self) -> bool:
        return self._ping_ok and self._host_mode in ("", MODE_SERVE)

    def invalidate_ping(self) -> None:
        if not self._ready:
            return
        self._ping_token += 1
        self._ping_ok = False
        self._host_mode = ""
        self._ping_inflight = False
        self._uploaded = False
        self._downloaded = False
        self._waiting_for_host = False
        self._auto_action = False
        self.btn_upload.configure(state="disabled")
        self.btn_download.configure(state="disabled")
        if not self._busy:
            self.btn_test.configure(state="normal")
        self._set_status(tr("连接信息已变更，请点击主按钮重新连接"), "#6b7280", "off")
        self._refresh_primary()

    def test_conn(self, silent: bool = False, quiet: bool = False) -> None:
        self._sync()
        try:
            port = int(self.var_port.get().strip())
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            if silent:
                self._set_status(tr("端口无效。请点击“应用连接信息”，重新粘贴主机发送的内容。"), "#b91c1c", "bad")
            else:
                messagebox.showwarning("端口有误", "端口必须是 1-65535 之间的数字。")
            self._refresh_primary()
            return
        ip = self.var_ip.get().strip()
        if not ip:
            if silent:
                self._set_status(tr("尚未填写主机地址。请将主机发送的连接信息粘贴到下方。"), "#b45309", "bad")
            else:
                messagebox.showwarning("地址为空", "请填写主机地址（IP 或域名）。")
            self._refresh_primary()
            return
        if self._ping_inflight:
            return
        # 每次测试都推进令牌，慢返回的旧结果不能覆盖新结果。
        self._ping_token += 1
        token = self._ping_token
        code = self._current_code()
        # 重新测试时先收起旧状态，避免主机已切换模式但按钮仍可点。
        self._ping_inflight = True
        self._quiet_ping = quiet
        self._last_mode = self._host_mode
        self._ping_ok = False
        self._host_mode = ""
        self.btn_upload.configure(state="disabled")
        self.btn_download.configure(state="disabled")
        self.btn_test.configure(state="disabled")
        if not quiet:
            self._set_status(tr("正在连接主机…"), "#b45309", "wait")
            self._refresh_primary()
            self.log("info", f"开始测试连通 {ip}:{port}（仅探测，不传输存档）")

        def work() -> None:
            result = transfer_ping(ip, port, code)
            self._q.put(("ping", token, result))

        threading.Thread(target=work, daemon=True).start()

    def _apply_ping(self, token: int, result) -> None:
        if token != self._ping_token:
            return
        self._ping_inflight = False
        self.btn_test.configure(state="normal")
        if result.ok:
            mode = str(result.data.get("mode") or "")
            if mode not in (MODE_RECEIVE, MODE_SERVE):
                mode = ""
            self._waiting_for_host = False
            self._host_mode = mode
            self._ping_ok = True
            self.btn_upload.configure(state="normal" if self._can_upload() else "disabled")
            self.btn_download.configure(state="normal" if self._can_download() else "disabled")
            note = str(result.data.get("note") or "")
            suffix = f" · {tr(note)}" if note else ""
            changed = mode != self._last_mode
            if changed:
                if mode == MODE_RECEIVE:
                    self._uploaded = False
                    self._downloaded = False
                elif mode == MODE_SERVE:
                    self._downloaded = False
            if mode == MODE_RECEIVE:
                if not self._quiet_ping or changed:
                    self._set_status(tr("已连接 · 主机正在收档，可以上传") + suffix, "#15803d", "ok")
                    self.log("ok", "已连接；主机正在收档，可以上传" + (f"；{note}" if note else ""))
            elif mode == MODE_SERVE:
                if not self._quiet_ping or changed:
                    self._set_status(tr("已连接 · 主机已散场，可以拉取") + suffix, "#15803d", "ok")
                    self.log("ok", "已连接；主机已散场，可以拉取" + (f"；{note}" if note else ""))
            else:
                if not self._quiet_ping or changed:
                    self._set_status(tr("已连接 · 等待主机就绪") + suffix, "#15803d", "ok")
                    self.log("ok", "已连接" + (f"；{note}" if note else ""))
            self._last_mode = mode
            if changed and self._quiet_ping:
                if mode == MODE_SERVE:
                    self.app.show_banner("主机已进入回传模式，可以拉取", "ok")
                elif mode == MODE_RECEIVE:
                    self.app.show_banner("主机正在收档，可以上传", "ok")
            self._refresh_primary()
            self._schedule_poll()
            if self._auto_action:
                self._auto_action = False
                self.root.after(30, self._do_primary)
        else:
            self._ping_ok = False
            self._host_mode = ""
            self._auto_action = False
            self.btn_upload.configure(state="disabled")
            self.btn_download.configure(state="disabled")
            if self._quiet_ping and (self._uploaded or self._downloaded):
                was_waiting = self._waiting_for_host
                self._waiting_for_host = True
                if not was_waiting:
                    self.log("info", "主机暂时离线（可能正在开服）；程序会继续自动重试")
                self._set_status(
                    tr("主机正在启动服务器或暂时离线，散场后将自动恢复"), "#b45309", "wait")
                self._refresh_primary()
                return
            self._set_status(friendly_error(result.message), "#b91c1c", "bad")
            self.log("err", f"连通失败：{result.message}")
            self._refresh_primary()

    def _handle_mode_switch(self, mode: str, message: str) -> None:
        """把服务端返回的 MODE 错误转成界面状态，省得用户再猜。"""
        self._ping_ok = True
        self._host_mode = mode
        self._uploaded = False
        self._downloaded = False
        self.btn_upload.configure(state="normal" if self._can_upload() else "disabled")
        self.btn_download.configure(state="normal" if self._can_download() else "disabled")
        if mode == MODE_SERVE:
            text = tr("主机已切换至回传模式，现在可以拉取")
        else:
            text = tr("主机已切换至收档模式，现在可以上传")
        self._set_status(text, "#b45309", "wait")
        self.log("warn", message or text)
        self.app.show_banner(text, "warn")
        self._refresh_primary()

    # ---------------- 上传
    def upload(self) -> None:
        if not self._ping_ok:
            return
        item = self._selected()
        if not item:
            messagebox.showwarning("没有存档", "请先选择要上传的存档文件。")
            return
        hit = winproc.game_running()
        if hit:
            self._set_status(tr(f"游戏仍在运行：{hit}"), "#b91c1c", "bad")
            self._set_hint(tr("请先完全退出游戏，再点击主按钮，以免存档写入不完整。"), "#b91c1c")
            return
        self._sync()
        ip = self.var_ip.get().strip()
        port_text = self.var_port.get().strip()
        code = self._current_code()
        try:
            port = int(port_text)
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            messagebox.showwarning("端口有误", "端口必须是 1-65535 之间的数字。")
            return

        self._set_busy(True)
        self.progress.configure(value=0, maximum=100)
        self.log("info", f"开始上传 {item.profile_id}（{fmt_size(item.size)}）")

        def progress(done: int, total: int) -> None:
            self._q.put(("progress", done, total))

        def work() -> None:
            try:
                result = transfer_upload(
                    ip, port, code, item.path, item.profile_id,
                    progress=progress, cancelled=self._cancel,
                )
            except Exception as exc:
                result = Result(False, "INTERNAL", f"上传失败：{exc}")
            self._q.put(("upload_done", result, item))

        threading.Thread(target=work, daemon=True).start()

    def _upload_done(self, result, item: ProfileInfo) -> None:
        self._set_busy(False)
        if result.ok:
            self.progress.configure(value=100)
            self._uploaded = True
            self._set_status(tr("上传成功 · 等待主机启动服务器"), "#15803d", "ok")
            self.log("ok", f"上传成功：{item.profile_id}（{result.data.get('action', '')}）")
            self.app.show_banner("上传成功，等待主机启动服务器", "ok")
            self._refresh_primary()
        elif result.code == "CANCELLED":
            self._set_status(tr("已取消上传"), "#6b7280", "off")
            self.log("warn", "已取消上传")
            self._refresh_primary()
        elif result.code == "MODE":
            self._handle_mode_switch(MODE_SERVE, result.message)
        else:
            self._set_status(friendly_error(result.message), "#b91c1c", "bad")
            self.log("err", f"上传失败：{result.message}")
            self._set_hint(tr("上传未成功。请点击主按钮重试；若仍失败，请联系主机查看日志。"), "#b91c1c")
            self._refresh_primary()

    # ---------------- 拉取
    def download(self) -> None:
        if not self._ping_ok:
            return
        item = self._selected()
        if not item:
            messagebox.showwarning("没有存档", "请先选择本机对应的玩家存档。")
            return
        hit = winproc.game_running()
        if hit:
            self._set_status(tr(f"游戏仍在运行：{hit}"), "#b91c1c", "bad")
            self._set_hint(tr("请先完全退出游戏，再执行拉取，以免覆盖正在使用的存档。"), "#b91c1c")
            return
        self._sync()
        ip = self.var_ip.get().strip()
        port_text = self.var_port.get().strip()
        code = self._current_code()
        directory = self.var_dir.get().strip().strip('"')
        try:
            port = int(port_text)
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            messagebox.showwarning("端口有误", "端口必须是 1-65535 之间的数字。")
            return

        self._set_busy(True)
        self.progress.configure(value=0, maximum=100)
        self.log("info", f"请求回传 {item.profile_id}，正在获取主机元信息…")
        self.log("warn", "拉取会覆盖本机同名存档；程序会先留快照和 .bak。")

        def progress(done: int, total: int) -> None:
            self._q.put(("progress", done, total))

        def work() -> None:
            try:
                result = transfer_download(
                    ip, port, code, item.profile_id, directory,
                    progress=progress,
                    cancelled=self._cancel, make_backup=True,
                    protect_newer_local=True,
                )
            except Exception as exc:
                result = Result(False, "INTERNAL", f"拉取失败：{exc}")
            self._q.put(("download_done", result, item))

        threading.Thread(target=work, daemon=True).start()

    def _download_done(self, result, item: ProfileInfo) -> None:
        self._set_busy(False)
        if result.ok:
            self.progress.configure(value=100)
            self._downloaded = True
            backup = result.data.get("backup") or ""
            conflict = bool(result.data.get("conflict"))
            if conflict:
                path = result.data.get("path") or ""
                self._set_status(tr("本机存档较新，主机存档已另存"), "#b45309", "warn")
                self.log("warn", f"本机档较新，未覆盖；主机档另存为 {path}")
                self._set_hint(tr("本机进度未被覆盖。主机存档已另存；如需使用，请在高级设置中手动处理。"), "#b45309")
                self.app.show_banner("本机存档较新，主机存档已另存，未覆盖本机进度", "warn")
            else:
                self._set_status(tr("拉取成功 · 可以进入游戏"), "#15803d", "ok")
                self.log("ok", f"拉取成功：{item.profile_id}" + (f"，旧档备份到 {os.path.basename(backup)}" if backup else ""))
                self._set_hint(tr("存档已拉取并通过校验，可以进入游戏。"), "#15803d")
                self.app.show_banner("拉取成功，可以进入游戏", "ok")
            self.refresh_profiles()
            self._refresh_primary()
        elif result.code == "CANCELLED":
            self._set_status(tr("已取消拉取"), "#6b7280", "off")
            self.log("warn", "已取消拉取")
            self._refresh_primary()
        elif result.code == "MODE":
            self._handle_mode_switch(MODE_RECEIVE, result.message)
        else:
            self._set_status(friendly_error(result.message), "#b91c1c", "bad")
            self.log("err", f"拉取失败：{result.message}")
            self._set_hint(tr("拉取未成功。本机原有存档未被修改，请点击主按钮重试。"), "#b91c1c")
            self._refresh_primary()

    # ---------------- 状态
    def cancel(self) -> None:
        self._cancel.set()
        self.log("warn", "正在取消当前传输…")

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        state = "disabled" if busy else "normal"
        self.btn_test.configure(state=state)
        self.btn_upload.configure(
            state="normal" if not busy and self._can_upload() else "disabled")
        self.btn_download.configure(
            state="normal" if not busy and self._can_download() else "disabled")
        self.btn_cancel.configure(state="normal" if busy else "disabled")
        if busy:
            self.progress.pack(side="right")
            self.progress.configure(value=0)
            self._cancel.clear()
            self.lamp.set("wait")
        else:
            self.progress.pack_forget()
        self._refresh_primary()

    def _open_launcher(self) -> None:
        path = self.var_launcher.get().strip()
        if not path or not os.path.isfile(path):
            messagebox.showwarning("启动器路径无效", "请先选择有效的 SPT.Launcher.exe。")
            return
        try:
            subprocess.Popen([path], cwd=os.path.dirname(path))
            self.log("info", f"已打开启动器：{path}")
        except Exception as exc:
            self.log("err", f"打开启动器失败：{exc}")
            messagebox.showerror("打开失败", f"无法打开启动器：{exc}")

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

    # ---------------- 线程 → UI
    def _drain(self) -> None:
        while True:
            try:
                kind, *payload = self._q.get_nowait()
            except queue.Empty:
                break
            try:
                if kind == "ping":
                    self._apply_ping(*payload)
                elif kind == "progress":
                    done, total = payload
                    self.progress.configure(maximum=max(total, 1), value=done)
                elif kind == "upload_done":
                    self._upload_done(*payload)
                elif kind == "download_done":
                    self._download_done(*payload)
                elif kind == "log":
                    self.log(*payload)
            except Exception as exc:
                # 单个界面事件失败不能终止轮询，否则忙碌状态会永久卡住。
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

    # ---------------- 生命周期
    def busy(self) -> bool:
        return self._busy

    def shutdown(self) -> None:
        self._alive = False
        if self._refresh_job is not None:
            try:
                self.root.after_cancel(self._refresh_job)
            except Exception:
                pass
            self._refresh_job = None
        if self._poll_job is not None:
            try:
                self.root.after_cancel(self._poll_job)
            except Exception:
                pass
            self._poll_job = None
        self._sync()
        try:
            save_config(self.cfg)
        except Exception:
            pass
        self._cancel.set()

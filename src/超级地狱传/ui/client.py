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
from ..profiles import ProfileInfo, read_profile, scan_profiles
from ..transfer import MODE_RECEIVE, MODE_SERVE, Result
from ..transfer import download as transfer_download
from ..transfer import ping as transfer_ping
from ..transfer import upload as transfer_upload
from .dialogs import DownloadConfirmDialog, UploadConfirmDialog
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

        self._build()
        self._load()
        localize_tree(self)
        self.root.after(80, self._drain)

    # ---------------- UI
    def _build(self) -> None:
        outer = ttk.Frame(self, padding=14)
        outer.pack(fill="both", expand=True)

        # 存档与连接
        box1 = ttk.LabelFrame(outer, text=" 存档与连接 ", padding=10)
        box1.pack(fill="x", pady=(0, 0))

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

        row2 = ttk.Frame(box1)
        row2.pack(fill="x", pady=(8, 0))
        ttk.Label(row2, text="存档文件").pack(side="left")
        self.var_profile = tk.StringVar()
        self.cmb_profile = ttk.Combobox(row2, textvariable=self.var_profile, state="readonly")
        self.cmb_profile.pack(side="left", fill="x", expand=True, padx=(8, 6))
        self.cmb_profile.bind("<<ComboboxSelected>>", lambda _e: self._profile_changed())
        ttk.Button(row2, text="刷新", width=8, command=self.refresh_profiles).pack(side="left")
        self.lbl_profile = ttk.Label(box1, text="未识别到存档文件", foreground="#6b7280")
        self.lbl_profile.pack(anchor="w", pady=(6, 0))

        row3 = ttk.Frame(box1)
        row3.pack(fill="x", pady=(8, 0))
        ttk.Label(row3, text="服务器 IP").pack(side="left")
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
        self.var_use_code = tk.BooleanVar(value=True)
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

        # 运行状态
        box2 = ttk.LabelFrame(outer, text=" 运行状态 ", padding=10)
        box2.pack(fill="x", pady=(10, 0))
        row5 = ttk.Frame(box2)
        row5.pack(fill="x")
        self.lamp = Lamp(row5)
        self.lamp.pack(side="left", padx=(2, 6))
        self.lbl_status = ttk.Label(row5, text="尚未检测连通", foreground="#6b7280")
        self.lbl_status.pack(side="left")
        self.progress = ttk.Progressbar(row5, mode="determinate", length=220)

        # 操作
        row6 = ttk.Frame(box2)
        row6.pack(fill="x", pady=(8, 0))
        self.btn_test = ttk.Button(row6, text="测试连通", width=12, command=self.test_conn)
        self.btn_test.pack(side="left")
        actions = ttk.Frame(row6)
        actions.pack(side="right")
        self.btn_cancel = ttk.Button(actions, text="取消", width=6, command=self.cancel,
                                     state="disabled")
        self.btn_cancel.pack(side="right")
        self.btn_download = ttk.Button(actions, text="拉取存档（散场后）", width=18,
                                       command=self.download, state="disabled")
        self.btn_download.pack(side="right", padx=(0, 8))
        self.btn_upload = ttk.Button(actions, text="上传存档（开局前）", width=18,
                                     command=self.upload, state="disabled")
        self.btn_upload.pack(side="right", padx=(0, 8))

        # 启动器
        box4 = ttk.LabelFrame(outer, text=" 启动器（可选） ", padding=10)
        box4.pack(fill="x", pady=(10, 0))
        row7 = ttk.Frame(box4)
        row7.pack(fill="x")
        ttk.Label(row7, text="启动器路径").pack(side="left")
        self.var_launcher = tk.StringVar()
        self.ent_launcher = ttk.Entry(row7, textvariable=self.var_launcher)
        self.ent_launcher.pack(side="left", fill="x", expand=True, padx=(8, 6))
        ttk.Button(row7, text="浏览…", width=8, command=self._browse_launcher).pack(side="left")
        ttk.Button(row7, text="打开", width=6, command=self._open_launcher).pack(side="left", padx=(6, 0))

        # 日志
        ttk.Label(outer, text="日志").pack(anchor="w", pady=(10, 4))
        self.txt = tk.Text(outer, height=4, state="disabled", font=("Consolas", 9),
                           background="#111827", foreground="#d1d5db", relief="flat")
        self.txt.pack(fill="both", expand=True)
        for tag, color in (("info", "#d1d5db"), ("ok", "#86efac"), ("warn", "#fbbf24"), ("err", "#fca5a5")):
            self.txt.tag_configure(tag, foreground=color)
        localize_tree(self)

    # ---------------- 配置
    def _load(self) -> None:
        cfg = self.cfg
        self.var_dir.set(cfg.client_profile_dir)
        self.var_ip.set(cfg.server_ip)
        self.var_port.set(cfg.server_port)
        self.var_code.set(cfg.connect_code)
        self.var_use_code.set(cfg.client_auth_enabled)
        self.var_launcher.set(cfg.launcher_path)
        self._toggle_code()
        self.refresh_profiles()
        self._ready = True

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
            self.lbl_profile.configure(text=tr("未识别到存档文件" + (f"（跳过 {skipped} 个）" if skipped else "")))
        if skipped and labels:
            self.log("warn", f"有 {skipped} 个文件不是合法存档，已跳过")

    def _profile_changed(self) -> None:
        item = self._profiles.get(self.var_profile.get())
        if item:
            self.lbl_profile.configure(
                text=tr(f"玩家：{item.nickname or tr('未命名')} · ID：{item.profile_id} · {fmt_size(item.size)} · 最后修改 {item.mtime_text}")
            )

    def _selected(self) -> ProfileInfo | None:
        return self._profiles.get(self.var_profile.get())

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
        self.btn_upload.configure(state="disabled")
        self.btn_download.configure(state="disabled")
        if not self._busy:
            self.btn_test.configure(state="normal")
        self.lamp.set("off")
        self.lbl_status.configure(text=tr("连接参数已改变，请重新测试"), foreground="#6b7280")

    def test_conn(self) -> None:
        self._sync()
        try:
            port = int(self.var_port.get().strip())
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            messagebox.showwarning("端口有误", "端口必须是 1-65535 之间的数字。")
            return
        ip = self.var_ip.get().strip()
        if not ip:
            messagebox.showwarning("地址为空", "请填写服务器 IP 或域名。")
            return
        # 每次测试都推进令牌，慢返回的旧结果不能覆盖新结果。
        self._ping_token += 1
        token = self._ping_token
        code = self._current_code()
        # 重新测试时先收起旧状态，避免主机已切换模式但按钮仍可点。
        self._ping_ok = False
        self._host_mode = ""
        self.btn_upload.configure(state="disabled")
        self.btn_download.configure(state="disabled")
        self.btn_test.configure(state="disabled")
        self.lamp.set("wait")
        self.lbl_status.configure(text=tr("正在测试连通…"), foreground="#b45309")
        self.log("info", f"开始测试连通 {ip}:{port}（仅探测，不传输存档）")

        def work() -> None:
            result = transfer_ping(ip, port, code)
            self._q.put(("ping", token, result))

        threading.Thread(target=work, daemon=True).start()

    def _apply_ping(self, token: int, result) -> None:
        if token != self._ping_token:
            return
        self.btn_test.configure(state="normal")
        if result.ok:
            mode = str(result.data.get("mode") or "")
            if mode not in (MODE_RECEIVE, MODE_SERVE):
                mode = ""
            self._host_mode = mode
            self._ping_ok = True
            self.btn_upload.configure(state="normal" if self._can_upload() else "disabled")
            self.btn_download.configure(state="normal" if self._can_download() else "disabled")
            self.lamp.set("ok")
            note = str(result.data.get("note") or "")
            suffix = f" · {tr(note)}" if note else ""
            if mode == MODE_RECEIVE:
                self.lbl_status.configure(
                    text=tr("连通正常 · 主机正在收档，可以上传" + suffix), foreground="#15803d")
                self.log("ok", "连通正常；主机正在收档，可以上传" + (f"；{note}" if note else ""))
                self.app.show_banner("连通正常：主机正在收档，可以上传", "ok")
            elif mode == MODE_SERVE:
                self.lbl_status.configure(
                    text=tr("连通正常 · 主机已散场，可以拉取" + suffix), foreground="#15803d")
                self.log("ok", "连通正常；主机已散场，可以拉取" + (f"；{note}" if note else ""))
                self.app.show_banner("连通正常：主机已散场，可以拉取", "ok")
            else:
                self.lbl_status.configure(text=tr("连通正常" + suffix), foreground="#15803d")
                self.log("ok", "连通正常" + (f"；{note}" if note else ""))
                self.app.show_banner("连通正常，可以上传或拉取", "ok")
        else:
            self._ping_ok = False
            self._host_mode = ""
            self.btn_upload.configure(state="disabled")
            self.btn_download.configure(state="disabled")
            self.lamp.set("bad")
            self.lbl_status.configure(text=tr(f"连通失败：{result.message}"), foreground="#b91c1c")
            self.log("err", f"连通失败：{result.message}")

    def _handle_mode_switch(self, mode: str, message: str) -> None:
        """把服务端返回的 MODE 错误转成界面状态，省得用户再猜。"""
        self._ping_ok = True
        self._host_mode = mode
        self.btn_upload.configure(state="normal" if self._can_upload() else "disabled")
        self.btn_download.configure(state="normal" if self._can_download() else "disabled")
        self.lamp.set("wait")
        if mode == MODE_SERVE:
            text = tr("主机已切换到回传模式，可以拉取存档")
        else:
            text = tr("主机已切回收档模式，可以上传存档")
        self.lbl_status.configure(text=text, foreground="#b45309")
        self.log("warn", message or text)
        self.app.show_banner(text, "warn")
        messagebox.showwarning(tr("主机模式已变化"),
                               tr(message or "主机模式已变化") + "\n\n" + text)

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
            messagebox.showwarning("游戏还在运行",
                                   f"检测到 {hit}。请完全退出游戏后再上传，避免存档写一半。")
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
        target = f"{ip}:{port_text}"
        if not UploadConfirmDialog(self.root, item, target).show():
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
            self.lamp.set("ok")
            self.lbl_status.configure(text=tr("上传成功"), foreground="#15803d")
            self.log("ok", f"上传成功：{item.profile_id}（{result.data.get('action', '')}）")
            self.app.show_banner("上传成功，通知主机启动服务器", "ok")
            messagebox.showinfo("上传成功", "存档已上传并校验通过。\n\n通知主机：等队友到齐后再启动 FIKA。")
        elif result.code == "CANCELLED":
            self.lamp.set("wait")
            self.lbl_status.configure(text=tr("已取消上传"), foreground="#6b7280")
            self.log("warn", "已取消上传")
        elif result.code == "MODE":
            self._handle_mode_switch(MODE_SERVE, result.message)
        else:
            self.lamp.set("bad")
            self.lbl_status.configure(text=tr(f"上传失败：{result.message}"), foreground="#b91c1c")
            self.log("err", f"上传失败：{result.message}")
            messagebox.showerror("上传失败", result.message or "未知错误")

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
            messagebox.showwarning("游戏还在运行",
                                   f"检测到 {hit}。请完全退出游戏后再拉取，避免覆盖正在使用的存档。")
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
        local_path = os.path.join(directory, item.profile_id + ".json")

        self._set_busy(True)
        self.progress.configure(value=0, maximum=100)
        self.log("info", f"请求回传 {item.profile_id}，正在获取主机元信息…")

        def confirm_meta(meta: dict) -> bool:
            result: dict[str, bool] = {}
            done = threading.Event()
            # 读本地旧档和弹窗分开：读文件留在工作线程，Tk 对话框只回 UI 线程。
            local = read_profile(local_path) if os.path.isfile(local_path) else None
            self._q.put(("confirm_meta", local, item.profile_id, meta, done, result))
            if not done.wait(180):
                return False
            return bool(result.get("ok"))

        def progress(done: int, total: int) -> None:
            self._q.put(("progress", done, total))

        def work() -> None:
            try:
                result = transfer_download(
                    ip, port, code, item.profile_id, directory,
                    progress=progress,
                    cancelled=self._cancel, confirm_meta=confirm_meta, make_backup=True,
                )
            except Exception as exc:
                result = Result(False, "INTERNAL", f"拉取失败：{exc}")
            self._q.put(("download_done", result, item))

        threading.Thread(target=work, daemon=True).start()

    def _handle_confirm_meta(self, local: ProfileInfo | None, profile_id: str, meta: dict,
                             done: threading.Event, result: dict[str, bool]) -> None:
        try:
            result["ok"] = DownloadConfirmDialog(
                self.root, profile_id, local, meta
            ).show() is True
        except Exception:
            result["ok"] = False
        finally:
            done.set()

    def _download_done(self, result, item: ProfileInfo) -> None:
        self._set_busy(False)
        if result.ok:
            self.progress.configure(value=100)
            self.lamp.set("ok")
            self.lbl_status.configure(text=tr("拉取成功"), foreground="#15803d")
            backup = result.data.get("backup") or ""
            self.log("ok", f"拉取成功：{item.profile_id}" + (f"，旧档备份到 {os.path.basename(backup)}" if backup else ""))
            self.app.show_banner("拉取成功，可以单机游玩", "ok")
            self.refresh_profiles()
            messagebox.showinfo("拉取成功",
                                "主机存档已拉回并通过校验。\n"
                                + (f"本机旧档已备份：{os.path.basename(backup)}\n" if backup else "")
                                + "\n现在可以离线单机游玩。")
        elif result.code == "CANCELLED":
            self.lamp.set("wait")
            self.lbl_status.configure(text=tr("已取消拉取"), foreground="#6b7280")
            self.log("warn", "已取消拉取")
        elif result.code == "MODE":
            self._handle_mode_switch(MODE_RECEIVE, result.message)
        else:
            self.lamp.set("bad")
            self.lbl_status.configure(text=tr(f"拉取失败：{result.message}"), foreground="#b91c1c")
            self.log("err", f"拉取失败：{result.message}")
            messagebox.showerror("拉取失败", result.message or "未知错误")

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
                elif kind == "confirm_meta":
                    self._handle_confirm_meta(*payload)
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
        self._sync()
        try:
            save_config(self.cfg)
        except Exception:
            pass
        self._cancel.set()

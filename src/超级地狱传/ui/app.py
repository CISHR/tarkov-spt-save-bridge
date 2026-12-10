# -*- coding: utf-8 -*-
"""单窗口应用：启动选择角色 + 共用横幅。"""

from __future__ import annotations

import os
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, ttk

from ..config import ROLE_CLIENT, ROLE_HOST, load_config, save_config
from ..diagnostics import build_report, save_report
from ..i18n import install_messagebox_translation, tr
from ..protocol import APP_VERSION
from ..update import check_async
from .client import ClientPanel
from .dialogs import WelcomeDialog
from .host import HostPanel
from .widgets import ScrollFrame, apply_icon, localize_tree


class App:
    def __init__(self, root: tk.Tk, show_welcome: bool = True):
        install_messagebox_translation()
        self.root = root
        self.cfg = load_config()
        self.panel = None
        self._banner_after = None
        self._update_url = ""

        apply_icon(root)
        root.title(tr(f"超级地狱传 · SPT 存档摆渡 v{APP_VERSION}"))
        root.withdraw()
        screen_w = root.winfo_screenwidth()
        screen_h = root.winfo_screenheight()
        win_w = min(1000, max(760, screen_w - 60))
        win_h = min(820, max(520, screen_h - 100))
        pos_x = max(0, (screen_w - win_w) // 2)
        pos_y = max(0, (screen_h - win_h) // 2 - 20)
        self._win_w = win_w
        self._win_h = win_h
        self._min_h = min(560, max(480, screen_h - 80))
        self._pos_x = pos_x
        root.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
        root.minsize(min(900, max(760, screen_w - 40)), self._min_h)

        if show_welcome:
            role = WelcomeDialog(root).show()
            if role not in (ROLE_HOST, ROLE_CLIENT):
                root.destroy()
                return
            self.cfg.role = role
            try:
                save_config(self.cfg)
            except Exception:
                pass
        elif not self.cfg.role:
            self.cfg.role = ROLE_HOST

        self._build()
        self._mount_panel()
        localize_tree(self.root)
        self._fit_window_height()
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        root.deiconify()
        apply_icon(root)
        check_async(self._on_update_check)

    def _on_update_check(self, info) -> None:
        """后台线程回调，切回 UI 线程更新提示。"""
        if not info.available or not info.url:
            return
        try:
            self.root.after(0, lambda: self._show_update(info.latest, info.url))
        except Exception:
            pass

    def _show_update(self, latest: str, url: str) -> None:
        self._update_url = url
        self.lbl_update.configure(text=tr("发现新版本 ") + latest + tr("，点击查看"))

    def _open_release(self, _event=None) -> None:
        if not self._update_url:
            return
        try:
            webbrowser.open(self._update_url)
        except Exception:
            pass

    def _build(self) -> None:
        self.header = ttk.Frame(self.root, padding=(14, 12, 14, 0))
        self.header.pack(fill="x")
        left = ttk.Frame(self.header)
        left.pack(side="left", fill="x", expand=True)
        ttk.Label(left, text="超级地狱传", font=("Microsoft YaHei UI", 18, "bold")).pack(side="left")

        self.lbl_update = tk.Label(
            self.header, text="", foreground="#2563eb", cursor="hand2",
            font=("Microsoft YaHei UI", 9, "bold"))
        self.lbl_update.pack(side="right", padx=(0, 8))
        self.lbl_update.bind("<Button-1>", self._open_release)

        ttk.Label(self.header, text=f"v{APP_VERSION}", foreground="#9ca3af").pack(side="right", padx=(0, 12))

        self.banner = tk.Label(self.root, text="", height=2, bg="#f3f4f6", fg="#6b7280",
                               font=("Microsoft YaHei UI", 10, "bold"))
        self.banner.pack(fill="x", padx=14, pady=(10, 0))

        self.scroll = ScrollFrame(self.root)
        self.scroll.pack(fill="both", expand=True)
        self.content = self.scroll.inner

    def _mount_panel(self) -> None:
        if self.panel is not None:
            self.panel.destroy()
        if self.cfg.role == ROLE_HOST:
            self.panel = HostPanel(self.content, self)
        else:
            self.panel = ClientPanel(self.content, self)
        self.panel.pack(fill="both", expand=True)
        self.scroll.bind_wheel(self.panel)
        self.show_banner(
            "请先收齐队友存档，再启动服务器" if self.cfg.role == ROLE_HOST
            else "开局前上传存档，散场后拉取存档",
            "idle",
        )

    def _fit_window_height(self) -> None:
        """按当前面板需要的高度收紧窗口，避免日志下方留下大片空白。"""
        if self.panel is None:
            return
        self.root.update_idletasks()
        chrome = self.header.winfo_reqheight() + self.banner.winfo_reqheight() + 14
        target = max(self._min_h, min(self._win_h, self.panel.winfo_reqheight() + chrome))
        y = max(0, (self.root.winfo_screenheight() - target) // 2 - 20)
        self.root.geometry(f"{self._win_w}x{target}+{self._pos_x}+{y}")

    def show_banner(self, text: str, level: str = "idle") -> None:
        colors = {
            "idle": ("#f3f4f6", "#6b7280"),
            "ok": ("#16a34a", "#ffffff"),
            "warn": ("#f59e0b", "#ffffff"),
            "bad": ("#dc2626", "#ffffff"),
        }
        bg, fg = colors.get(level, colors["idle"])
        self.banner.configure(text=tr(text), bg=bg, fg=fg)
        if self._banner_after:
            try:
                self.root.after_cancel(self._banner_after)
            except Exception:
                pass
            self._banner_after = None
        if level != "idle":
            self._banner_after = self.root.after(8000, lambda: self.show_banner(
                "请先收齐队友存档，再启动服务器" if self.cfg.role == ROLE_HOST
                else "开局前上传存档，散场后拉取存档", "idle"))

    def export_diagnostics(self) -> None:
        """导出一份可发给朋友排障的诊断报告，路径由用户选择。"""
        logs: list[str] = []
        widget = getattr(self.panel, "txt", None)
        if widget is not None:
            try:
                logs = widget.get("1.0", "end").splitlines()
            except Exception:
                logs = []
        path = filedialog.asksaveasfilename(
            title=tr("保存诊断报告"),
            defaultextension=".txt",
            initialfile="超级地狱传-诊断报告.txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            save_report(path, build_report(self.cfg, logs))
            self.show_banner(tr("诊断报告已保存"), "ok")
        except Exception as exc:
            messagebox.showerror(tr("导出失败"), str(exc))

    def on_close(self) -> None:
        if self.panel is not None and self.panel.busy():
            if not messagebox.askyesno("正在传输", "当前任务尚未结束，确定退出？"):
                return
        if self.panel is not None:
            self.panel.shutdown()
        try:
            save_config(self.cfg)
        except Exception as exc:
            messagebox.showwarning("配置保存失败", f"设置没能写入磁盘：{exc}")
        self.root.destroy()

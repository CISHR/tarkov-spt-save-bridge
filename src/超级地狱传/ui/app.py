# -*- coding: utf-8 -*-
"""单窗口应用：启动选择角色 + 共用横幅。"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from ..config import ROLE_CLIENT, ROLE_HOST, ensure_host_code, load_config, save_config
from ..i18n import install_messagebox_translation, tr
from ..protocol import APP_VERSION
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
            if role == ROLE_HOST:
                ensure_host_code(self.cfg)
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

    def _build(self) -> None:
        self.header = ttk.Frame(self.root, padding=(14, 12, 14, 0))
        self.header.pack(fill="x")
        left = ttk.Frame(self.header)
        left.pack(side="left", fill="x", expand=True)
        ttk.Label(left, text="超级地狱传", font=("Microsoft YaHei UI", 18, "bold")).pack(side="left")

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

# -*- coding: utf-8 -*-
"""单窗口应用：角色切换 + 共用横幅。"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from ..config import ROLE_CLIENT, ROLE_HOST, ensure_host_code, load_config, save_config
from ..protocol import APP_VERSION
from .client import ClientPanel
from .dialogs import RoleDialog
from .host import HostPanel
from .widgets import ScrollFrame, apply_icon


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.cfg = load_config()
        self.panel = None
        self._banner_after = None

        apply_icon(root)
        root.title(f"超级地狱传 · SPT 存档摆渡 v{APP_VERSION}")
        screen_w = root.winfo_screenwidth()
        screen_h = root.winfo_screenheight()
        win_w = min(1000, max(760, screen_w - 60))
        win_h = min(820, max(520, screen_h - 100))
        pos_x = max(0, (screen_w - win_w) // 2)
        pos_y = max(0, (screen_h - win_h) // 2 - 20)
        root.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
        root.minsize(min(900, max(760, screen_w - 40)), min(560, max(480, screen_h - 80)))

        if not self.cfg.role:
            role = RoleDialog(root).show()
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

        self._build()
        self._mount_panel()
        root.protocol("WM_DELETE_WINDOW", self.on_close)

    def _build(self) -> None:
        header = ttk.Frame(self.root, padding=(14, 12, 14, 0))
        header.pack(fill="x")
        left = ttk.Frame(header)
        left.pack(side="left", fill="x", expand=True)
        ttk.Label(left, text="超级地狱传", font=("Microsoft YaHei UI", 18, "bold")).pack(side="left")
        self.lbl_role = ttk.Label(left, text="", font=("Microsoft YaHei UI", 10, "bold"))
        self.lbl_role.pack(side="left", padx=(12, 0))

        ttk.Button(header, text="切换角色", width=10, command=self.switch_role).pack(side="right")
        ttk.Label(header, text=f"v{APP_VERSION}", foreground="#9ca3af").pack(side="right", padx=(0, 12))

        self.banner = tk.Label(self.root, text="", height=2, bg="#f3f4f6", fg="#6b7280",
                               font=("Microsoft YaHei UI", 10, "bold"))
        self.banner.pack(fill="x", padx=14, pady=(10, 0))

        self.scroll = ScrollFrame(self.root)
        self.scroll.pack(fill="both", expand=True)
        self.content = self.scroll.inner

    def _mount_panel(self) -> None:
        if self.panel is not None:
            self.panel.destroy()
        self._update_role_label()
        if self.cfg.role == ROLE_HOST:
            self.panel = HostPanel(self.content, self)
        else:
            self.panel = ClientPanel(self.content, self)
        self.panel.pack(fill="both", expand=True)
        self.scroll.bind_wheel(self.panel)
        self.show_banner(
            "开服端：先收齐队友存档，再启动服务器" if self.cfg.role == ROLE_HOST
            else "加入端：开局前上传，散场后拉回",
            "idle",
        )

    def _update_role_label(self) -> None:
        if self.cfg.role == ROLE_HOST:
            self.lbl_role.configure(text="开服端", foreground="#b45309")
        else:
            self.lbl_role.configure(text="加入端", foreground="#0e7490")

    def show_banner(self, text: str, level: str = "idle") -> None:
        colors = {
            "idle": ("#f3f4f6", "#6b7280"),
            "ok": ("#16a34a", "#ffffff"),
            "warn": ("#f59e0b", "#ffffff"),
            "bad": ("#dc2626", "#ffffff"),
        }
        bg, fg = colors.get(level, colors["idle"])
        self.banner.configure(text=text, bg=bg, fg=fg)
        if self._banner_after:
            try:
                self.root.after_cancel(self._banner_after)
            except Exception:
                pass
            self._banner_after = None
        if level != "idle":
            self._banner_after = self.root.after(8000, lambda: self.show_banner(
                "开服端：先收齐队友存档，再启动服务器" if self.cfg.role == ROLE_HOST
                else "加入端：开局前上传，散场后拉回", "idle"))

    def switch_role(self) -> None:
        if self.panel is not None and self.panel.busy():
            messagebox.showwarning("正在传输", "请先停止监听或等待当前传输结束，再切换角色。")
            return
        new_role = ROLE_CLIENT if self.cfg.role == ROLE_HOST else ROLE_HOST
        label = "加入端" if new_role == ROLE_CLIENT else "开服端"
        if not messagebox.askyesno("切换角色", f"切换到「{label}」？\n配置会分别保存，不会丢失。"):
            return
        if self.panel is not None:
            self.panel.shutdown()
            self.panel = None
        self.cfg.role = new_role
        if new_role == ROLE_HOST:
            ensure_host_code(self.cfg)
        try:
            save_config(self.cfg)
        except Exception:
            pass
        self._mount_panel()

    def on_close(self) -> None:
        if self.panel is not None and self.panel.busy():
            if not messagebox.askyesno("正在传输", "当前传输还没结束，确定退出？"):
                return
        if self.panel is not None:
            self.panel.shutdown()
        try:
            save_config(self.cfg)
        except Exception as exc:
            messagebox.showwarning("配置保存失败", f"设置没能写入磁盘：{exc}")
        self.root.destroy()


def run() -> None:
    root = tk.Tk()
    app = App(root)
    if app.panel is None and not root.winfo_exists():
        return
    root.mainloop()

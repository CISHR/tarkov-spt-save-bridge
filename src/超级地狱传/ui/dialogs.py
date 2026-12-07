# -*- coding: utf-8 -*-
"""角色选择。"""

from __future__ import annotations

import os
import tkinter as tk
from tkinter import ttk

from ..i18n import tr
from ..protocol import APP_VERSION
from .widgets import localize_tree, resource_path


class _BaseDialog(tk.Toplevel):
    def __init__(self, root: tk.Tk, title: str, width: int, height: int,
                 transient: bool = True):
        super().__init__(root)
        self.withdraw()
        self.title(tr(title))
        self.resizable(False, False)
        if transient:
            self.transient(root)
        self.result = None
        self._owner = root
        self._width = width
        self._height = height
        self.configure(bg="#f3f4f6")
        self.protocol("WM_DELETE_WINDOW", self._cancel)

    def _center(self) -> None:
        self.update_idletasks()
        # 高 DPI / 大字体下，固定高度会把底部按钮裁掉；按内容实际需求放大。
        width = max(self._width, self.winfo_reqwidth())
        height = max(self._height, self.winfo_reqheight())
        width = min(width, max(200, self.winfo_screenwidth() - 32))
        height = min(height, max(200, self.winfo_screenheight() - 96))
        x = self._owner.winfo_rootx() + (self._owner.winfo_width() - width) // 2
        y = self._owner.winfo_rooty() + (self._owner.winfo_height() - height) // 3
        self.geometry(f"{width}x{height}+{max(0, x)}+{max(0, y)}")

    def show(self):
        self._center()
        self.deiconify()
        self.lift()
        self.focus_force()
        self._on_shown()
        self.grab_set()
        self.wait_window(self)
        return self.result

    def _on_shown(self) -> None:
        pass

    def _cancel(self) -> None:
        self.result = None
        self.destroy()


class WelcomeDialog(_BaseDialog):
    """启动欢迎页：每次打开都重新选择开服端 / 客户端。"""

    def __init__(self, root: tk.Tk):
        super().__init__(root, "选择角色 · 超级地狱传", 720, 390, transient=False)
        self._logo_ref = None
        self._build()
        localize_tree(self)
        if self._logo_ref is not None:
            try:
                self.iconphoto(False, self._logo_ref)
            except tk.TclError:
                pass
        self.bind("<Escape>", lambda _e: self._cancel())

    def _build(self) -> None:
        header = ttk.Frame(self, padding=(16, 14, 16, 0))
        header.pack(fill="x")
        left = ttk.Frame(header)
        left.pack(side="left", fill="x", expand=True)
        self._build_logo(left)
        brand = ttk.Frame(left)
        brand.pack(side="left")
        ttk.Label(brand, text="超级地狱传",
                  font=("Microsoft YaHei UI", 18, "bold")).pack(anchor="w")
        ttk.Label(brand, text="SPT 存档摆渡", foreground="#9ca3af").pack(anchor="w", pady=(2, 0))
        ttk.Label(header, text=f"v{APP_VERSION}", foreground="#9ca3af").pack(
            side="right", padx=(0, 2), anchor="n")

        banner = tk.Label(self,
                          text="请选择本次使用的角色：开服端负责整场服务器，客户端用于加入他人服务器。",
                          height=2, bg="#f3f4f6", fg="#6b7280",
                          font=("Microsoft YaHei UI", 10, "bold"))
        banner.pack(fill="x", padx=16, pady=(10, 0))

        body = ttk.Frame(self, padding=(16, 2, 16, 16))
        body.pack(fill="both", expand=True)
        cards = ttk.Frame(body)
        cards.pack(fill="both", expand=True, pady=(10, 0))
        self._make_card(cards, "host", "开服端", "在本机开启服务器",
                        "接收队友存档、启动服务器，并在散场后回传存档",
                        ("收齐队友存档", "启动 SPT 服务器", "散场后回传存档"),
                        "进入开服端").pack(
            side="left", fill="both", expand=True, padx=(0, 6))
        self._make_card(cards, "client", "客户端", "加入他人的服务器",
                        "开局前上传本机存档，散场后拉取最新存档",
                        ("开局前上传", "散场后拉取", "覆盖前自动备份"),
                        "进入客户端").pack(
            side="left", fill="both", expand=True, padx=(6, 0))

    def _build_logo(self, parent: ttk.Frame) -> None:
        path = resource_path(os.path.join("assets", "icons", "超级地狱传-64.png"))
        if os.path.isfile(path):
            try:
                image = tk.PhotoImage(file=path)
                self._logo_ref = image
                ttk.Label(parent, image=image).pack(side="left", padx=(0, 12))
                return
            except tk.TclError:
                pass
        ttk.Label(parent, text="存", font=("Microsoft YaHei UI", 20, "bold"),
                  foreground="#374151").pack(side="left", padx=(4, 18))

    def _make_card(self, parent: ttk.Frame, role: str, title: str,
                   lead: str, detail: str, features: tuple[str, ...],
                   button_text: str) -> ttk.LabelFrame:
        card = ttk.LabelFrame(parent, text=f" {title} ", padding=14, cursor="hand2")
        lead_label = ttk.Label(card, text=lead, font=("Microsoft YaHei UI", 12, "bold"))
        lead_label.pack(anchor="w")
        detail_label = ttk.Label(card, text=detail, foreground="#6b7280",
                                 justify="left", wraplength=270)
        detail_label.pack(anchor="w", pady=(4, 0))
        ttk.Separator(card, orient="horizontal").pack(fill="x", pady=(10, 8))
        feature_text = "\n".join(f"·  {item}" for item in features)
        feature_label = ttk.Label(card, text=feature_text, foreground="#374151",
                                  justify="left")
        feature_label.pack(anchor="w")
        ttk.Frame(card).pack(fill="both", expand=True)
        button = ttk.Button(card, text=button_text, width=16,
                            command=lambda: self._choose(role))
        button.pack(anchor="w", pady=(12, 0))

        for widget in (card, lead_label, detail_label, feature_label):
            widget.bind("<Button-1>", lambda _e, value=role: self._choose(value))
        return card

    def _center(self) -> None:
        self.update_idletasks()
        # 固定高度会在高 DPI / 大字体 / 英文界面下裁掉底部按钮。
        # 按内容实际需求放大，同时限制在屏幕可用区域内。
        width = max(self._width, self.winfo_reqwidth())
        height = max(self._height, self.winfo_reqheight())
        width = min(width, max(200, self.winfo_screenwidth() - 32))
        height = min(height, max(200, self.winfo_screenheight() - 96))
        x = max(0, (self.winfo_screenwidth() - width) // 2)
        y = max(0, (self.winfo_screenheight() - height) // 2 - 24)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _choose(self, role: str) -> None:
        self.result = role
        self.destroy()


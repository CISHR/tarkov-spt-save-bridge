# -*- coding: utf-8 -*-
"""角色选择、上传核对、回传核对。"""

from __future__ import annotations

import os
import tkinter as tk
from tkinter import ttk

from ..profiles import ProfileInfo
from ..i18n import tr
from ..protocol import APP_VERSION
from .widgets import fmt_size, localize_tree, resource_path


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
                          text="选择这次的角色：开服端负责整场服务器，客户端加入朋友的服务器。",
                          height=2, bg="#f3f4f6", fg="#6b7280",
                          font=("Microsoft YaHei UI", 10, "bold"))
        banner.pack(fill="x", padx=16, pady=(10, 0))

        body = ttk.Frame(self, padding=(16, 2, 16, 16))
        body.pack(fill="both", expand=True)
        cards = ttk.Frame(body)
        cards.pack(fill="both", expand=True, pady=(10, 0))
        self._make_card(cards, "host", "开服端", "在这台电脑开服",
                        "收队友存档、启动服务器，散场后回传",
                        ("收齐队友存档", "启动 SPT 服务器", "散场后回传存档"),
                        "进入开服端").pack(
            side="left", fill="both", expand=True, padx=(0, 6))
        self._make_card(cards, "client", "客户端", "加入朋友的服务器",
                        "开局上传存档，散场后把新档拉回来",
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
        x = max(0, (self.winfo_screenwidth() - self._width) // 2)
        y = max(0, (self.winfo_screenheight() - self._height) // 2 - 24)
        self.geometry(f"{self._width}x{self._height}+{x}+{y}")

    def _choose(self, role: str) -> None:
        self.result = role
        self.destroy()


class UploadConfirmDialog(_BaseDialog):
    def __init__(self, root: tk.Tk, info: ProfileInfo, target: str):
        super().__init__(root, "确认上传存档", 500, 360)
        outer = ttk.Frame(self, padding=22)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="请核对要上传的存档",
                  font=("Microsoft YaHei UI", 15, "bold")).pack(anchor="w")
        ttk.Label(outer,
                  text="确认后覆盖主机同名存档，主机旧档会被替换；主机会保留一份 .bak。",
                  foreground="#b45309", wraplength=460).pack(anchor="w", pady=(4, 14))

        rows = [
            ("玩家 ID", info.profile_id),
            ("游戏昵称", info.nickname or "（未读取到）"),
            ("存档文件", os.path.basename(info.path)),
            ("文件大小", fmt_size(info.size)),
            ("最后修改", info.mtime_text),
            ("目标主机", target),
        ]
        # 先占住底部，窗口被系统缩放压矮时也不会把确认按钮裁掉。
        btns = ttk.Frame(outer)
        btns.pack(side="bottom", fill="x", pady=(20, 0))
        ttk.Button(btns, text="取消", width=10, command=self._cancel).pack(side="right")
        ttk.Button(btns, text="确认上传", width=12, command=self._ok).pack(side="right", padx=(0, 8))

        body = ttk.Frame(outer)
        body.pack(fill="x")
        for index, (key, value) in enumerate(rows):
            ttk.Label(body, text=key, foreground="#6b7280", width=10, anchor="w").grid(
                row=index, column=0, sticky="w", pady=4)
            ttk.Label(body, text=value, font=("Microsoft YaHei UI", 10, "bold")).grid(
                row=index, column=1, sticky="w", pady=4)

        self.bind("<Return>", lambda _e: self._ok())
        self.bind("<Escape>", lambda _e: self._cancel())
        localize_tree(self)

    def _ok(self) -> None:
        self.result = True
        self.destroy()


class DownloadConfirmDialog(_BaseDialog):
    def __init__(self, root: tk.Tk, profile_id: str, local: ProfileInfo | None, meta: dict):
        super().__init__(root, "确认拉取存档", 540, 330)
        outer = ttk.Frame(self, padding=22)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="确认从主机拉取这份存档",
                  font=("Microsoft YaHei UI", 15, "bold")).pack(anchor="w")

        try:
            remote_size = int(meta.get("size") or 0)
        except (TypeError, ValueError):
            remote_size = 0
        try:
            remote_mtime = float(meta.get("mtime") or 0)
        except (TypeError, ValueError):
            remote_mtime = 0.0
        remote_time = "-"
        if remote_mtime:
            import datetime
            try:
                remote_time = datetime.datetime.fromtimestamp(remote_mtime).strftime("%Y-%m-%d %H:%M:%S")
            except (OSError, ValueError):
                pass

        warning = ""
        if local and local.mtime > remote_mtime + 60:
            warning = "本机存档比主机新。继续拉取会用主机档覆盖本机档，先确认没有单机进度。"
        ttk.Label(outer,
                  text=warning or "拉取会覆盖本机同名存档；程序会先保留一份 .bak。",
                  foreground="#b91c1c" if warning else "#b45309",
                  wraplength=500).pack(anchor="w", pady=(4, 14))

        rows = [
            ("玩家 ID", profile_id),
            ("本机存档", f"{fmt_size(local.size)} · {local.mtime_text}" if local else "（本机没有同名档）"),
            ("主机存档", f"{fmt_size(remote_size)} · {remote_time}"),
            ("SHA256", str(meta.get("sha256") or "")[:16] + "…"),
        ]
        # 先占住底部，窗口被系统缩放压矮时也不会把确认按钮裁掉。
        btns = ttk.Frame(outer)
        btns.pack(side="bottom", fill="x", pady=(22, 0))
        ttk.Button(btns, text="取消", width=10, command=self._cancel).pack(side="right")
        ttk.Button(btns, text="确认拉取", width=12, command=self._ok).pack(side="right", padx=(0, 8))

        body = ttk.Frame(outer)
        body.pack(fill="x")
        for index, (key, value) in enumerate(rows):
            ttk.Label(body, text=key, foreground="#6b7280", width=10, anchor="w").grid(
                row=index, column=0, sticky="w", pady=6)
            ttk.Label(body, text=value, font=("Microsoft YaHei UI", 10, "bold")).grid(
                row=index, column=1, sticky="w", pady=6)

        self.bind("<Return>", lambda _e: self._ok())
        self.bind("<Escape>", lambda _e: self._cancel())
        localize_tree(self)

    def _ok(self) -> None:
        self.result = True
        self.destroy()

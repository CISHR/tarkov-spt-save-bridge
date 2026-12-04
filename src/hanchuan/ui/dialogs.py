# -*- coding: utf-8 -*-
"""角色选择、上传核对、回传核对。"""

from __future__ import annotations

import ctypes
import os
import sys
import tkinter as tk
from tkinter import ttk

from ..profiles import ProfileInfo
from ..protocol import APP_VERSION
from .widgets import fmt_size, resource_path


class _BaseDialog(tk.Toplevel):
    def __init__(self, root: tk.Tk, title: str, width: int, height: int,
                 transient: bool = True):
        super().__init__(root)
        self.withdraw()
        self.title(title)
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
        x = self._owner.winfo_rootx() + (self._owner.winfo_width() - self._width) // 2
        y = self._owner.winfo_rooty() + (self._owner.winfo_height() - self._height) // 3
        self.geometry(f"{self._width}x{self._height}+{max(0, x)}+{max(0, y)}")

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

    BG = "#0b1220"
    TEXT = "#f8fafc"
    MUTED = "#94a3b8"
    AMBER = "#f59e0b"
    CYAN = "#22d3ee"

    def __init__(self, root: tk.Tk):
        super().__init__(root, "欢迎使用超级地狱传", 760, 500, transient=False)
        self.configure(bg=self.BG)
        self._logo_ref = None
        self._build()
        if self._logo_ref is not None:
            try:
                self.iconphoto(False, self._logo_ref)
            except tk.TclError:
                pass
        self.bind("<Escape>", lambda _e: self._cancel())

    def _build(self) -> None:
        stripe = tk.Frame(self, bg=self.AMBER, height=4)
        stripe.pack(fill="x")
        stripe.pack_propagate(False)

        outer = tk.Frame(self, bg=self.BG, padx=32, pady=22)
        outer.pack(fill="both", expand=True)

        head = tk.Frame(outer, bg=self.BG)
        head.pack(fill="x")
        self._build_logo(head)

        brand = tk.Frame(head, bg=self.BG)
        brand.pack(side="left")
        tk.Label(brand, text="超级地狱传", bg=self.BG, fg=self.TEXT,
                 font=("Microsoft YaHei UI", 22, "bold")).pack(anchor="w")
        tk.Label(brand, text=f"SPT 存档摆渡 · v{APP_VERSION}", bg=self.BG, fg=self.MUTED,
                 font=("Microsoft YaHei UI", 10)).pack(anchor="w", pady=(2, 0))

        tk.Label(outer, text="欢迎使用", bg=self.BG, fg=self.AMBER,
                 font=("Microsoft YaHei UI", 10, "bold")).pack(anchor="w", pady=(22, 0))
        tk.Label(outer, text="这台电脑这次做什么？", bg=self.BG, fg=self.TEXT,
                 font=("Microsoft YaHei UI", 18, "bold")).pack(anchor="w", pady=(2, 0))
        tk.Label(outer, text="开服端负责整场服务器；客户端加入朋友的服务器。每次启动都可以重新选择。",
                 bg=self.BG, fg=self.MUTED, font=("Microsoft YaHei UI", 10)).pack(anchor="w", pady=(4, 0))

        cards = tk.Frame(outer, bg=self.BG)
        cards.pack(fill="both", expand=True, pady=(18, 0))
        self._make_card(cards, "host", "开服端", "HOST", "在这台电脑开服",
                        "收队友存档、启动服务器，散场后回传",
                        ("收齐队友存档", "启动 SPT 服务器", "散场后回传存档"),
                        self.AMBER, "#111c2e", "进入开服端").pack(
            side="left", fill="both", expand=True, padx=(0, 8))
        self._make_card(cards, "client", "客户端", "CLIENT", "加入朋友的服务器",
                        "开局上传存档，散场后把新档拉回来",
                        ("开局前上传", "散场后拉取", "覆盖前自动备份"),
                        self.CYAN, "#0d1b23", "进入客户端").pack(
            side="left", fill="both", expand=True, padx=(8, 0))

    def _build_logo(self, parent: tk.Frame) -> None:
        path = resource_path(os.path.join("assets", "icons", "超级地狱传-64.png"))
        if os.path.isfile(path):
            try:
                image = tk.PhotoImage(file=path)
                self._logo_ref = image
                tk.Label(parent, image=image, bg=self.BG).pack(side="left", padx=(0, 14))
                return
            except tk.TclError:
                pass
        badge = tk.Canvas(parent, width=58, height=58, bg=self.BG, highlightthickness=0)
        badge.create_rectangle(2, 2, 56, 56, fill="#111827", outline=self.AMBER)
        badge.create_text(29, 29, text="存", fill=self.AMBER,
                          font=("Microsoft YaHei UI", 20, "bold"))
        badge.pack(side="left", padx=(0, 14))

    def _make_card(self, parent: tk.Frame, role: str, title: str, badge_text: str,
                   lead: str, detail: str, features: tuple[str, ...],
                   accent: str, bg: str, button_text: str) -> tk.Frame:
        card = tk.Frame(parent, bg=bg, highlightbackground="#26364a",
                        highlightthickness=1, cursor="hand2")
        stripe = tk.Frame(card, bg=accent, height=3)
        stripe.pack(fill="x")
        stripe.pack_propagate(False)
        body = tk.Frame(card, bg=bg, padx=18, pady=12)
        body.pack(fill="both", expand=True)

        top = tk.Frame(body, bg=bg)
        top.pack(fill="x")
        title_label = tk.Label(top, text=title, bg=bg, fg=accent,
                               font=("Microsoft YaHei UI", 17, "bold"))
        title_label.pack(side="left")
        badge = tk.Label(top, text=badge_text, bg="#1e293b", fg=accent,
                         font=("Consolas", 8, "bold"), padx=7, pady=2)
        badge.pack(side="right")

        lead_label = tk.Label(body, text=lead, bg=bg, fg=self.TEXT,
                              font=("Microsoft YaHei UI", 11, "bold"))
        lead_label.pack(anchor="w", pady=(12, 2))
        detail_label = tk.Label(body, text=detail, bg=bg, fg=self.MUTED,
                                font=("Microsoft YaHei UI", 9), justify="left",
                                wraplength=290)
        detail_label.pack(anchor="w")

        line = tk.Frame(body, bg="#243447", height=1)
        line.pack(fill="x", pady=(12, 9))
        feature_text = "\n".join(f"·  {item}" for item in features)
        feature_label = tk.Label(body, text=feature_text, bg=bg, fg="#cbd5e1",
                                 font=("Microsoft YaHei UI", 9), justify="left")
        feature_label.pack(anchor="w")

        button = tk.Button(body, text=button_text, command=lambda: self._choose(role),
                           bg=accent, fg="#08111f", activebackground=accent,
                           activeforeground="#08111f", relief="flat", bd=0,
                           padx=16, pady=7, cursor="hand2",
                           font=("Microsoft YaHei UI", 9, "bold"))
        button.pack(anchor="w", pady=(14, 0))

        for widget in (card, stripe, body, top, title_label, badge, lead_label,
                       detail_label, line, feature_label):
            widget.bind("<Button-1>", lambda _e, value=role: self._choose(value))
        return card

    def _center(self) -> None:
        self.update_idletasks()
        x = max(0, (self.winfo_screenwidth() - self._width) // 2)
        y = max(0, (self.winfo_screenheight() - self._height) // 2 - 24)
        self.geometry(f"{self._width}x{self._height}+{x}+{y}")

    def _on_shown(self) -> None:
        self._apply_dark_titlebar()

    def _apply_dark_titlebar(self) -> None:
        if sys.platform != "win32":
            return
        try:
            hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
            enabled = ctypes.c_int(1)
            for attribute in (20, 19):
                if ctypes.windll.dwmapi.DwmSetWindowAttribute(
                        hwnd, attribute, ctypes.byref(enabled), ctypes.sizeof(enabled)) == 0:
                    return
        except Exception:
            pass

    def _choose(self, role: str) -> None:
        self.result = role
        self.destroy()


class UploadConfirmDialog(_BaseDialog):
    def __init__(self, root: tk.Tk, info: ProfileInfo, target: str):
        super().__init__(root, "确认上传存档", 520, 400)
        outer = ttk.Frame(self, padding=22)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="请核对要上传的存档",
                  font=("Microsoft YaHei UI", 15, "bold")).pack(anchor="w")
        ttk.Label(outer,
                  text="确认后覆盖主机同名存档，主机旧档会被替换；主机端会按设置保留备份。",
                  foreground="#b45309", wraplength=460).pack(anchor="w", pady=(4, 14))

        rows = [
            ("玩家 ID", info.profile_id),
            ("游戏昵称", info.nickname or "（未读取到）"),
            ("存档文件", os.path.basename(info.path)),
            ("文件大小", fmt_size(info.size)),
            ("最后修改", info.mtime_text),
            ("目标主机", target),
        ]
        body = ttk.Frame(outer)
        body.pack(fill="x")
        for index, (key, value) in enumerate(rows):
            ttk.Label(body, text=key, foreground="#6b7280", width=10, anchor="w").grid(
                row=index, column=0, sticky="w", pady=4)
            ttk.Label(body, text=value, font=("Microsoft YaHei UI", 10, "bold")).grid(
                row=index, column=1, sticky="w", pady=4)

        btns = ttk.Frame(outer)
        btns.pack(fill="x", pady=(20, 0))
        ttk.Button(btns, text="取消", width=10, command=self._cancel).pack(side="right")
        ttk.Button(btns, text="确认上传", width=12, command=self._ok).pack(side="right", padx=(0, 8))
        self.bind("<Return>", lambda _e: self._ok())
        self.bind("<Escape>", lambda _e: self._cancel())

    def _ok(self) -> None:
        self.result = True
        self.destroy()


class DownloadConfirmDialog(_BaseDialog):
    def __init__(self, root: tk.Tk, profile_id: str, local: ProfileInfo | None, meta: dict):
        super().__init__(root, "确认拉取存档", 560, 430)
        outer = ttk.Frame(self, padding=22)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="确认从主机拉取这份存档",
                  font=("Microsoft YaHei UI", 15, "bold")).pack(anchor="w")

        remote_size = int(meta.get("size") or 0)
        remote_mtime = float(meta.get("mtime") or 0)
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
        body = ttk.Frame(outer)
        body.pack(fill="x")
        for index, (key, value) in enumerate(rows):
            ttk.Label(body, text=key, foreground="#6b7280", width=10, anchor="w").grid(
                row=index, column=0, sticky="w", pady=6)
            ttk.Label(body, text=value, font=("Microsoft YaHei UI", 10, "bold")).grid(
                row=index, column=1, sticky="w", pady=6)

        btns = ttk.Frame(outer)
        btns.pack(fill="x", pady=(22, 0))
        ttk.Button(btns, text="取消", width=10, command=self._cancel).pack(side="right")
        ttk.Button(btns, text="确认拉取", width=12, command=self._ok).pack(side="right", padx=(0, 8))
        self.bind("<Return>", lambda _e: self._ok())
        self.bind("<Escape>", lambda _e: self._cancel())

    def _ok(self) -> None:
        self.result = True
        self.destroy()

# -*- coding: utf-8 -*-
"""角色选择、上传核对、回传核对。"""

from __future__ import annotations

import os
import tkinter as tk
from tkinter import ttk

from ..profiles import ProfileInfo
from .widgets import fmt_size


class _BaseDialog(tk.Toplevel):
    def __init__(self, root: tk.Tk, title: str, width: int, height: int):
        super().__init__(root)
        self.withdraw()
        self.title(title)
        self.resizable(False, False)
        self.transient(root)
        self.result = None
        self._root = root
        self._width = width
        self._height = height
        self.configure(bg="#f3f4f6")
        self.protocol("WM_DELETE_WINDOW", self._cancel)

    def _center(self) -> None:
        self.update_idletasks()
        x = self._root.winfo_rootx() + (self._root.winfo_width() - self._width) // 2
        y = self._root.winfo_rooty() + (self._root.winfo_height() - self._height) // 3
        self.geometry(f"{self._width}x{self._height}+{max(0, x)}+{max(0, y)}")

    def show(self):
        self._center()
        self.deiconify()
        self.grab_set()
        self.wait_window(self)
        return self.result

    def _cancel(self) -> None:
        self.result = None
        self.destroy()


class RoleDialog(_BaseDialog):
    def __init__(self, root: tk.Tk):
        super().__init__(root, "选择这台电脑的角色", 640, 360)
        outer = ttk.Frame(self, padding=24)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="这台电脑在这次联机里做什么？",
                  font=("Microsoft YaHei UI", 16, "bold")).pack(anchor="w")
        ttk.Label(outer, text="选错也没关系，主界面顶部可以随时切换。",
                  foreground="#6b7280").pack(anchor="w", pady=(4, 18))

        cards = ttk.Frame(outer)
        cards.pack(fill="both", expand=True)

        host = tk.Frame(cards, bg="#fff7ed", highlightbackground="#f59e0b",
                        highlightthickness=1, padx=18, pady=16)
        host.pack(side="left", fill="both", expand=True, padx=(0, 10))
        tk.Label(host, text="我开服", bg="#fff7ed", fg="#9a3412",
                 font=("Microsoft YaHei UI", 14, "bold")).pack(anchor="w")
        tk.Label(host, text="这台电脑跑 SPT / FIKA 服务器\n接收队友存档，散场后回传",
                 bg="#fff7ed", fg="#7c2d12", justify="left").pack(anchor="w", pady=(8, 16))
        ttk.Button(host, text="选这个", command=lambda: self._choose("host")).pack(anchor="w")

        client = tk.Frame(cards, bg="#ecfeff", highlightbackground="#0891b2",
                          highlightthickness=1, padx=18, pady=16)
        client.pack(side="left", fill="both", expand=True, padx=(10, 0))
        tk.Label(client, text="我加入", bg="#ecfeff", fg="#155e75",
                 font=("Microsoft YaHei UI", 14, "bold")).pack(anchor="w")
        tk.Label(client, text="连朋友的服务器\n开局上传存档，散场后拉回来",
                 bg="#ecfeff", fg="#164e63", justify="left").pack(anchor="w", pady=(8, 16))
        ttk.Button(client, text="选这个", command=lambda: self._choose("client")).pack(anchor="w")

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

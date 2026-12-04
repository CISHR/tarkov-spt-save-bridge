# -*- coding: utf-8 -*-
"""界面共用的小组件与路径工具。"""

from __future__ import annotations

import os
import sys
import tkinter as tk
from pathlib import Path

from ..protocol import APP_VERSION


def resource_path(relative: str) -> str:
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return os.path.join(base, relative)
    root = Path(__file__).resolve().parents[3]
    return str(root / relative)


def apply_icon(root: tk.Tk) -> None:
    for name in ("超级地狱传-64.png", "超级地狱传.ico"):
        path = resource_path(os.path.join("assets", "icons", name))
        if not os.path.isfile(path):
            continue
        try:
            if name.endswith(".png"):
                img = tk.PhotoImage(file=path)
                root.iconphoto(True, img)
                root._icon_ref = img
            else:
                root.iconbitmap(default=path)
            return
        except Exception:
            continue


def fmt_size(num: int) -> str:
    if num < 1024:
        return f"{num} B"
    if num < 1024 * 1024:
        return f"{num / 1024:.1f} KB"
    return f"{num / 1024 / 1024:.2f} MB"


def open_folder(path: str) -> None:
    if path and os.path.isdir(path):
        os.startfile(path)


class Lamp(tk.Canvas):
    COLORS = {
        "off": "#9aa4b2",
        "ok": "#22c55e",
        "bad": "#ef4444",
        "wait": "#f59e0b",
    }

    def __init__(self, master, size: int = 18):
        super().__init__(master, width=size, height=size, highlightthickness=0, bd=0)
        self._dot = self.create_oval(3, 3, size - 3, size - 3, fill=self.COLORS["off"], outline="")

    def set(self, state: str) -> None:
        self.itemconfig(self._dot, fill=self.COLORS.get(state, self.COLORS["off"]))


def version_text() -> str:
    return f"v{APP_VERSION}"

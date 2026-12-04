# -*- coding: utf-8 -*-
"""界面共用的小组件与路径工具。"""

from __future__ import annotations

import os
import sys
import tkinter as tk
from tkinter import ttk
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


class ScrollFrame(ttk.Frame):
    """带纵向滚动条的容器：窗口被压小时内容可滚动，而不是被裁掉。"""

    def __init__(self, master):
        super().__init__(master)
        self.canvas = tk.Canvas(self, highlightthickness=0, bd=0, background="#f0f0f0",
                                yscrollincrement=16)
        self.vbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.vbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = ttk.Frame(self.canvas)
        self._window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self._bar_visible = False
        self.inner.bind("<Configure>", self._on_inner)
        self.canvas.bind("<Configure>", self._on_canvas)
        self.canvas.bind("<MouseWheel>", self._on_wheel)

    def _on_inner(self, _event=None) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self._sync_bar()

    def _on_canvas(self, event) -> None:
        self.canvas.itemconfigure(self._window, width=event.width)
        self._sync_bar()

    def _sync_bar(self) -> None:
        needed = self.inner.winfo_reqheight() > self.canvas.winfo_height() + 2
        if needed and not self._bar_visible:
            self.vbar.pack(side="right", fill="y")
            self._bar_visible = True
        elif not needed and self._bar_visible:
            self.vbar.pack_forget()
            self._bar_visible = False
            self.canvas.yview_moveto(0)

    def bind_wheel(self, widget=None) -> None:
        """把滚轮绑到面板内的普通控件；日志 Text 保留自己的滚动。"""
        widget = widget or self.inner
        if not isinstance(widget, tk.Text):
            widget.bind("<MouseWheel>", self._on_wheel, add="+")
        for child in widget.winfo_children():
            self.bind_wheel(child)

    def _on_wheel(self, event):
        if not self._bar_visible:
            return None
        step = -1 if event.delta > 0 else 1
        self.canvas.yview_scroll(step * 2, "units")
        return "break"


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

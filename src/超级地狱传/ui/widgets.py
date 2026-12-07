# -*- coding: utf-8 -*-
"""界面共用的小组件与路径工具。"""

from __future__ import annotations

import os
import sys
import tkinter as tk
from tkinter import ttk
from pathlib import Path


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


def localize_tree(widget) -> None:
    """英文构建时翻译已经创建好的静态控件文字。

    动态状态文字仍由各面板在 configure 时调用 tr()；这里只处理
    标签、按钮、标题、表头这类构建期固定的文字。
    """
    from ..i18n import BUILD_LANG, tr_exact as tr

    if BUILD_LANG != "en":
        return

    def walk(node) -> None:
        if isinstance(node, (tk.Tk, tk.Toplevel)):
            try:
                title = node.title()
                if title:
                    node.title(tr(title))
            except Exception:
                pass
        try:
            text = node.cget("text")
            if isinstance(text, str) and text:
                translated = tr(text)
                if translated != text:
                    node.configure(text=translated)
        except Exception:
            pass
        if isinstance(node, ttk.Treeview):
            try:
                columns = ("#0",) + tuple(node["columns"])
            except Exception:
                columns = ("#0",)
            for column in columns:
                try:
                    text = node.heading(column, "text")
                    if isinstance(text, str) and text:
                        translated = tr(text)
                        if translated != text:
                            node.heading(column, text=translated)
                except Exception:
                    pass
        try:
            children = node.winfo_children()
        except Exception:
            children = []
        for child in children:
            walk(child)

    walk(widget)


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
        # 滚动条用 place 浮在画布右侧，不占用布局宽度；始终预留一条窄槽，
        # 这样“显示高级设置”导致滚动条出现/消失时，主界面不会横向跳一下。
        self._gutter = 18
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
        self.canvas.itemconfigure(self._window, width=max(1, event.width - self._gutter))
        self._sync_bar()

    def _sync_bar(self) -> None:
        needed = self.inner.winfo_reqheight() > self.canvas.winfo_height() + 2
        if needed and not self._bar_visible:
            self.vbar.place(relx=1.0, y=0, rely=0, relheight=1.0, anchor="ne")
            self._bar_visible = True
        elif not needed and self._bar_visible:
            self.vbar.place_forget()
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


class ToggleSwitch(ttk.Frame):
    """带文字的轻量滑块开关。"""

    def __init__(self, master, text: str = "", variable: tk.BooleanVar | None = None,
                 command=None, width: int = 42, height: int = 22):
        super().__init__(master)
        self.variable = variable if variable is not None else tk.BooleanVar(value=False)
        self.command = command
        self._switch_w = width
        self._switch_h = height
        try:
            bg = self.winfo_toplevel().cget("background")
        except Exception:
            bg = "#f0f0f0"
        self.canvas = tk.Canvas(self, width=width, height=height, bg=bg,
                                highlightthickness=0, bd=0, cursor="hand2")
        self.canvas.pack(side="left")
        self.label = ttk.Label(self, text=text, cursor="hand2")
        self.label.pack(side="left", padx=(6, 0))
        self._track = [
            self.canvas.create_oval(1, 1, height - 1, height - 1, outline="", fill="#cbd5e1"),
            self.canvas.create_oval(width - height + 1, 1, width - 1, height - 1, outline="", fill="#cbd5e1"),
            self.canvas.create_rectangle(height // 2, 1, width - height // 2, height - 1, outline="", fill="#cbd5e1"),
        ]
        r = height // 2 - 3
        self._knob = self.canvas.create_oval(0, 0, r * 2, r * 2, outline="", fill="#ffffff")
        self.canvas.bind("<Button-1>", self._click)
        self.label.bind("<Button-1>", self._click)
        self.variable.trace_add("write", lambda *_: self._draw())
        self._draw()

    def _click(self, _event=None):
        self.variable.set(not bool(self.variable.get()))
        self._draw()
        if self.command:
            self.command()
        return "break"

    def _draw(self) -> None:
        on = bool(self.variable.get())
        color = "#2563eb" if on else "#cbd5e1"
        for part in self._track:
            self.canvas.itemconfigure(part, fill=color)
        r = self._switch_h // 2 - 3
        x = self._switch_w - self._switch_h // 2 if on else self._switch_h // 2
        self.canvas.coords(self._knob, x - r, self._switch_h // 2 - r, x + r, self._switch_h // 2 + r)

    def get(self) -> bool:
        return bool(self.variable.get())

    def set(self, value: bool) -> None:
        self.variable.set(bool(value))
        self._draw()

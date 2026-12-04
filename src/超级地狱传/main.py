# -*- coding: utf-8 -*-
"""程序入口：设置 DPI，再启动单窗口应用。"""

from __future__ import annotations

import ctypes
import os
import tkinter as tk
from tkinter import messagebox


def _set_dpi_awareness() -> None:
    if os.name != "nt":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def main() -> None:
    _set_dpi_awareness()
    from .ui.app import App

    root = tk.Tk()
    try:
        app = App(root)
    except Exception as exc:
        messagebox.showerror("启动失败", f"程序启动失败：{exc}")
        root.destroy()
        return
    if app.panel is None:
        return
    root.mainloop()


if __name__ == "__main__":
    main()

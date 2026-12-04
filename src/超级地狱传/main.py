# -*- coding: utf-8 -*-
"""程序入口：设置 DPI，再启动单窗口应用。"""

from __future__ import annotations

import ctypes
import os
import tkinter as tk
from tkinter import messagebox

from .i18n import install_messagebox_translation, tr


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
    install_messagebox_translation()
    from .ui.app import App

    root = tk.Tk()
    try:
        app = App(root)
    except Exception as exc:
        messagebox.showerror(tr("启动失败"), tr(f"程序启动失败：{exc}"))
        root.destroy()
        return
    if app.panel is None:
        return
    root.mainloop()


if __name__ == "__main__":
    main()

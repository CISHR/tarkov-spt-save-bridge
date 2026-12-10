# -*- coding: utf-8 -*-
"""UI 冒烟：按 exe 真实路径构建两端界面，不进入主循环。

无 tkinter 的环境自动跳过，避免让 CI 因系统依赖失败。
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

try:
    import tkinter as tk
except ImportError:  # pragma: no cover - 取决于运行环境
    tk = None

# 仅 import 成功不代表有可用显示：CI 的无桌面会话里 Tk() 会抛 TclError。
# 真正建一次窗口再销毁，确认显示可用才跑冒烟测试。
_display_ok = False
if tk is not None:
    try:
        _probe = tk.Tk()
        _probe.withdraw()
        _probe.update()
        _probe.destroy()
        _display_ok = True
    except Exception:
        _display_ok = False

if _display_ok:
    from 超级地狱传.ui.app import App
    from 超级地狱传.ui.dialogs import WelcomeDialog


@unittest.skipIf(not _display_ok, "tkinter 或显示不可用，跳过 UI 冒烟")
class UiSmokeTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self._old_config = os.environ.get("SUPER_HELL_CONFIG")
        self.config = os.path.join(self._tmp.name, "config.ini")

    def tearDown(self) -> None:
        if self._old_config is None:
            os.environ.pop("SUPER_HELL_CONFIG", None)
        else:
            os.environ["SUPER_HELL_CONFIG"] = self._old_config
        self._tmp.cleanup()

    def build(self, role: str, with_welcome: bool):
        os.environ["SUPER_HELL_CONFIG"] = self.config
        with open(self.config, "w", encoding="utf-8") as f:
            f.write(f"[app]\nrole = {role}\n")

        root = tk.Tk()
        if with_welcome:
            original = WelcomeDialog.show

            def fake_show(self):
                self.result = role
                self.destroy()
                return role

            WelcomeDialog.show = fake_show
            try:
                app = App(root, show_welcome=True)
            finally:
                WelcomeDialog.show = original
        else:
            app = App(root, show_welcome=False)
        root.update()
        return root, app

    def test_host_panel_builds(self) -> None:
        root, app = self.build("host", with_welcome=False)
        try:
            self.assertEqual(type(app.panel).__name__, "HostPanel")
            self.assertIsNotNone(app.panel.winfo_manager())
        finally:
            root.destroy()

    def test_client_panel_builds(self) -> None:
        root, app = self.build("client", with_welcome=False)
        try:
            self.assertEqual(type(app.panel).__name__, "ClientPanel")
            self.assertIsNotNone(app.panel.winfo_manager())
        finally:
            root.destroy()

    def test_host_builds_through_welcome(self) -> None:
        root, app = self.build("host", with_welcome=True)
        try:
            self.assertEqual(type(app.panel).__name__, "HostPanel")
        finally:
            root.destroy()

    def test_client_builds_through_welcome(self) -> None:
        root, app = self.build("client", with_welcome=True)
        try:
            self.assertEqual(type(app.panel).__name__, "ClientPanel")
        finally:
            root.destroy()

    def test_switching_profile_resets_done_state(self) -> None:
        # 上传 A 后切到 B：B 不能继承 A 的“已上传/已拉取”状态。
        root, app = self.build("client", with_welcome=False)
        try:
            panel = app.panel
            # 造两份不同的存档档位。
            from 超级地狱传.profiles import ProfileInfo

            first = ProfileInfo(path="a.json", profile_id="a", nickname="", size=1, mtime=0)
            second = ProfileInfo(path="b.json", profile_id="b", nickname="", size=1, mtime=0)
            panel._profiles = {"A": first, "B": second}
            # 先切到 A 建立基线，再模拟“A 已上传/已拉取”。
            panel.var_profile.set("A")
            panel._profile_changed()
            panel._uploaded = True
            panel._downloaded = True
            panel._download_conflict = True
            # 切到 B：B 不能继承 A 的完成状态。
            panel.var_profile.set("B")
            panel._profile_changed()
            self.assertFalse(panel._uploaded)
            self.assertFalse(panel._downloaded)
            self.assertFalse(panel._download_conflict)
            # 同一档位内刷新不应清掉状态（refresh_profiles 会重调 _profile_changed）。
            panel._uploaded = True
            panel._profile_changed()
            self.assertTrue(panel._uploaded)
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()

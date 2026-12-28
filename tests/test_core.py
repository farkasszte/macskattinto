# -*- coding: utf-8 -*-
"""Csomag- és GUI-független egységtesztek (üres `pets/` mappával, CI-ben is fut)."""
import json
import math
import os
import stat
import tempfile
import unittest
from collections import OrderedDict
from unittest.mock import patch

from macskattinto import app as appmod, brain, config, effects, panel, sprites, updater, win32


class FakeSprites:
    """Minimális mock a Brain tesztekhez (nem igényel pets/ fájlt)."""

    dirs = ["right", "down_right", "down", "down_left", "left", "up_left", "up", "up_right"]
    animations = {
        "loading": {"frames": 16, "duration_ms": 3200, "loop": False},
        "idle": {"frames": 16, "duration_ms": 4000, "loop": True},
        "walk": {"frames": 16, "duration_ms": 720, "loop": True},
        "run": {"frames": 12, "duration_ms": 440, "loop": True},
        "sit": {"frames": 16, "duration_ms": 4000, "loop": True},
        "lie_down": {"frames": 16, "duration_ms": 2100, "loop": False},
        "sleep": {"frames": 16, "duration_ms": 3600, "loop": True},
        "wake_up": {"frames": 16, "duration_ms": 2800, "loop": False},
        "left_paw": {"frames": 16, "duration_ms": 420, "loop": False},
        "right_paw": {"frames": 16, "duration_ms": 420, "loop": False},
        "both_paws": {"frames": 16, "duration_ms": 520, "loop": False},
        "spin_and_fall": {"frames": 16, "duration_ms": 3600, "loop": False},
        "purr_and_turn": {"frames": 16, "duration_ms": 2600, "loop": False},
        "stretch": {"frames": 16, "duration_ms": 2800, "loop": False},
        "meow": {"frames": 16, "duration_ms": 1800, "loop": False},
        "roll": {"frames": 16, "duration_ms": 1200, "loop": False},
    }

    def anim(self, name):
        return self.animations[name]


class TestMacskattintoCore(unittest.TestCase):
    def setUp(self):
        self.sp = FakeSprites()
        self.mk = sprites.Marker(0.0)

    def test_petting_triggers_purr(self):
        b = brain.Brain(self.sp, 0.0, 500, 500, 500, 500)
        t = 0.0
        for x in (512, 488, 514, 490, 510):
            t += 0.08
            b.tick(t, 0.08, x, 500, [], self.mk.pop)
        self.assertEqual(b.state, "purr")
        self.assertEqual(b.anim, "purr_and_turn")

    def test_circling_triggers_spin(self):
        b = brain.Brain(self.sp, 0.0, 500, 500, 560, 500)
        t = 0.0
        for i in range(50):
            t += 0.025
            ang = i * (2.0 * math.pi / 18.0)
            b.tick(t, 0.025, 500 + 60 * math.cos(ang), 500 + 60 * math.sin(ang), [], self.mk.pop)
            if b.state == "spin":
                break
        self.assertEqual(b.state, "spin")
        self.assertEqual(b.anim, "spin_and_fall")
        self.assertAlmostEqual(b.anim_dur, 3.6 / brain.SPIN_SPEED, places=4)

    def test_roll_faces_down_and_up(self):
        b = brain.Brain(self.sp, 0.0, 500, 500, 500, 500)
        b.dir = 0  # right
        b.tick(0.02, 0.02, 500, 500, [("wheel", -120)], self.mk.pop)
        self.assertEqual(b.state, "roll")
        self.assertEqual(b.anim, "roll")
        self.assertEqual(b.dir, self.sp.dirs.index("down"))
        b.tick(0.04, 0.02, 500, 500, [("wheel", 120)], self.mk.pop)
        self.assertEqual(b.state, "roll")
        self.assertEqual(b.dir, self.sp.dirs.index("up"))

    def test_drag_mode_sit(self):
        b = brain.Brain(self.sp, 0.0, 500, 500, 500, 500)
        b.drag_mode = "sit"
        b.tick(0.02, 0.02, 500, 500, [("down", 1, 500, 500)], self.mk.pop)
        b.tick(0.04, 0.02, 650, 520, [], self.mk.pop)
        b.tick(0.06, 0.02, 700, 520, [], self.mk.pop)
        self.assertEqual(b.state, "drag_sit")
        self.assertAlmostEqual(b.x, 500.0)
        b.tick(0.08, 0.02, 700, 520, [("up", 1)], self.mk.pop)
        self.assertIn(b.state, ("idle", "walk", "run"))

    def test_meow_after_long_sleep(self):
        b = brain.Brain(self.sp, 0.0, 500, 500, 500, 500)
        for i in range(1, 2000):
            b.tick(i * 0.02, 0.02, 500, 500, [], self.mk.pop)
        self.assertEqual(b.state, "sleep")
        b.tick(40.02, 0.02, 540, 500, [], self.mk.pop)
        self.assertEqual(b.state, "wake")
        for i in range(30):
            b.tick(40.02 + (i + 1) * 0.02, 0.02, 540, 500, [], self.mk.pop)
            if b.state == "meow":
                break
        self.assertEqual(b.state, "meow")

    def test_config_readonly_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            loc_dir = os.path.join(td, "prog")
            app_dir = os.path.join(td, "roaming")
            os.makedirs(loc_dir)
            loc_cfg = os.path.join(loc_dir, "config.json")
            with open(loc_cfg, "w", encoding="utf-8") as f:
                json.dump({"size": 0.75}, f)
            os.chmod(loc_cfg, stat.S_IREAD)
            try:
                with patch.object(config, "HERE", loc_dir), patch.dict(os.environ, {"APPDATA": app_dir}):
                    self.assertEqual(config.load_config()["size"], 0.75)
                    config.save_config({"size": 1.25})
                    self.assertEqual(config.load_config()["size"], 1.25)
            finally:
                os.chmod(loc_cfg, stat.S_IWRITE | stat.S_IREAD)

    def test_effects_render(self):
        for st in ("sleep", "purr", "spin"):
            res = effects.render_effect_frame(st, 0.4, 1.0)
            self.assertIsNotNone(res)
            w, h, data = res
            self.assertEqual(len(data), w * h * 4)
        self.assertIsNone(effects.render_effect_frame("idle", 0.4, 1.0))

    def test_layered_window_destroy_frees_dibs(self):
        lw = object.__new__(win32.LayeredWindow)
        lw._dibs = OrderedDict([((10, 10), (11, 22, 33))])
        lw.hwnd = None
        deleted = []
        with patch.object(win32.gdi32, "DeleteDC", lambda h: deleted.append(("dc", h))), \
             patch.object(win32.gdi32, "DeleteObject", lambda h: deleted.append(("obj", h))):
            lw.destroy()
        self.assertEqual(deleted, [("dc", 11), ("obj", 22)])
        self.assertEqual(len(lw._dibs), 0)

    def test_panel_balanced_pet_rows_and_corners(self):
        for count, show_c in ((5, False), (5, True), (8, False), (8, True)):
            class FakeApp:
                dpi = 1.0
                cfg = dict(config.DEFAULT_CONFIG, rest_corner=show_c, rest_pos="tl")

                class sprites:
                    @staticmethod
                    def pets_info():
                        return [(f"p{i}", f"Pet{i} macska", (80, 80, 80)) for i in range(count)]

            w, h, _d, regs = panel.Panel(FakeApp())._draw()
            acts = [r[0] for r in regs]
            self.assertEqual(w, panel.PANEL_W)
            self.assertEqual(len([a for a in acts if a.startswith("pet:")]), count)
            self.assertEqual("rest_pos:tl" in acts, show_c)


    def test_all_window_classes_registered(self):
        import re

        registered = []
        fake_app = object.__new__(appmod.App)
        fake_app.wndproc_cb = win32.WNDPROC(lambda h, m, w, l: 0)
        with patch.object(win32.user32, "RegisterClassExW",
                          lambda p: registered.append(p._obj.lpszClassName) or 1):
            fake_app._register_classes()
        pkg_dir = os.path.dirname(appmod.__file__)
        used = set()
        for fn in os.listdir(pkg_dir):
            if not fn.endswith(".py"):
                continue
            with open(os.path.join(pkg_dir, fn), encoding="utf-8") as f:
                src = f.read()
            used.update(re.findall(r'LayeredWindow\("([^"]+)"', src))
            used.update(re.findall(r'CreateWindowExW\([^,]+,\s*"([^"]+)"', src))
        self.assertTrue(used)
        self.assertTrue(used.issubset(set(registered)),
                        f"Nem regisztrált ablakosztályok: {sorted(used - set(registered))}")

    def test_context_cursor_markers(self):
        ib = sprites._make_ibeam_marker()
        hd = sprites._make_hand_marker()
        self.assertEqual(ib.size, (48, 48))
        self.assertEqual(hd.size, (48, 48))

    def test_hide_system_cursor_replaces_normal_ibeam_hand(self):
        replaced = []
        restored = []
        prev = win32.HIDDEN_CURSOR
        win32.HIDDEN_CURSOR = False
        seq = iter([101, 102, 103])
        try:
            with patch.object(win32.user32, "CreateCursor", lambda *a: next(seq)), \
                 patch.object(win32.user32, "SetSystemCursor", lambda h, cid: replaced.append((h, cid)) or 1), \
                 patch.object(win32.user32, "SystemParametersInfoW", lambda *a: restored.append(a[0]) or 1):
                win32.hide_system_cursor(True)
                self.assertEqual(replaced, [(101, win32.OCR_NORMAL), (102, win32.OCR_IBEAM), (103, win32.OCR_HAND)])
                self.assertTrue(win32.HIDDEN_CURSOR)
                win32.hide_system_cursor(False)
                self.assertEqual(restored, [win32.SPI_SETCURSORS])
                self.assertFalse(win32.HIDDEN_CURSOR)
        finally:
            win32.HIDDEN_CURSOR = prev

    def test_shell_overlay_detection(self):
        def fake_cls(name):
            def _fn(hwnd, buf, n):
                buf.value = name
                return len(name)
            return _fn

        with patch.object(win32.user32, "GetForegroundWindow", return_value=123), \
             patch.object(win32.user32, "GetClassNameW", side_effect=fake_cls("XamlExplorerHostIslandWindow")):
            self.assertTrue(win32.is_shell_overlay_active())
        with patch.object(win32.user32, "GetForegroundWindow", return_value=123), \
             patch.object(win32.user32, "GetClassNameW", side_effect=fake_cls("MultitaskingViewFrame")):
            self.assertTrue(win32.is_shell_overlay_active())
        with patch.object(win32.user32, "GetForegroundWindow", return_value=123), \
             patch.object(win32.user32, "GetClassNameW", side_effect=fake_cls("ControlCenterWindow")):
            self.assertTrue(win32.is_shell_overlay_active())
        with patch.object(win32.user32, "GetForegroundWindow", return_value=123), \
             patch.object(win32.user32, "GetClassNameW", side_effect=fake_cls("Chrome_WidgetWin_1")), \
             patch.object(win32.user32, "GetWindowThreadProcessId", return_value=1), \
             patch.object(win32, "is_capture_hotkey_down", return_value=False), \
             patch.object(win32, "has_visible_capture_overlay", return_value=False):
            self.assertFalse(win32.is_shell_overlay_active())
        def fake_pid(_hwnd, ptr):
            ptr._obj.value = 4242
            return 1

        for exe_path, expected in (
            (r"C:\Windows\SystemApps\ShellHost.exe", True),
            (r"C:\Windows\SystemApps\ScreenClippingHost.exe", True),
            # SnippingTool.exe szerkesztőablak magában NE állítsa meg a macskát
            (r"C:\Program Files\WindowsApps\SnippingTool.exe", False),
        ):
            def _make_exe(p):
                def _fn(_hp, _fl, buf, sz_ptr):
                    buf.value = p
                    sz_ptr._obj.value = len(p)
                    return 1
                return _fn

            with patch.object(win32.user32, "GetForegroundWindow", return_value=123), \
                 patch.object(win32.user32, "GetClassNameW", side_effect=fake_cls("Windows.UI.Core.CoreWindow")), \
                 patch.object(win32.user32, "GetWindowThreadProcessId", side_effect=fake_pid), \
                 patch.object(win32.kernel32, "OpenProcess", return_value=999), \
                 patch.object(win32.kernel32, "QueryFullProcessImageNameW", side_effect=_make_exe(exe_path)), \
                 patch.object(win32.kernel32, "CloseHandle", return_value=1), \
                 patch.object(win32, "is_capture_hotkey_down", return_value=False), \
                 patch.object(win32, "has_visible_capture_overlay", return_value=False):
                self.assertEqual(win32.is_shell_overlay_active(), expected, exe_path)

    def test_cursor_kind_distinguishes_custom_and_hidden(self):
        mapping = {
            win32.OCR_NORMAL: 1001,
            win32.OCR_IBEAM: 1002,
            win32.OCR_HAND: 1003,
            win32.OCR_SIZEWE: 1004,
        }

        def fake_info(flags, hcur):
            def _fn(ptr):
                ci = ptr._obj
                ci.flags = flags
                ci.hCursor = hcur
                return 1
            return _fn

        win32._CURSOR_CACHE.clear()
        with patch.object(win32.user32, "LoadCursorW", lambda _h, cid: mapping.get(cid.value, 9000 + cid.value)):
            for flags, hcur, exp in (
                (win32.CURSOR_SHOWING, 1001, "arrow"),
                (win32.CURSOR_SHOWING, 1002, "ibeam"),
                (win32.CURSOR_SHOWING, 1003, "hand"),
                (win32.CURSOR_SHOWING, 1004, "system"),
                (win32.CURSOR_SHOWING, 777777, "custom"),
                (0, 1001, "hidden"),
            ):
                with patch.object(win32.user32, "GetCursorInfo", side_effect=fake_info(flags, hcur)):
                    self.assertEqual(win32.cursor_kind(), exp)
        win32._CURSOR_CACHE.clear()

    def test_config_migrates_blender_pet_id(self):
        with tempfile.TemporaryDirectory() as td:
            cfg_path = os.path.join(td, "config.json")
            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump({"pet": "blender"}, f)
            with patch.object(config, "HERE", td), patch.dict(os.environ, {"APPDATA": os.path.join(td, "empty")}):
                self.assertEqual(config.load_config()["pet"], "orange")

    def test_config_sanitizes_invalid_values(self):
        with tempfile.TemporaryDirectory() as td:
            cfg_path = os.path.join(td, "config.json")
            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump({"size": 1, "marker": 123, "rest_pos": 999, "drag_mode": "bad", "hotkey": None}, f)
            with patch.object(config, "HERE", td), patch.dict(os.environ, {"APPDATA": os.path.join(td, "empty")}):
                cfg = config.load_config()
                self.assertIs(type(cfg["size"]), float)
                self.assertEqual(cfg["size"], 1.0)
                self.assertEqual(cfg["marker"], config.DEFAULT_CONFIG["marker"])
                self.assertEqual(cfg["rest_pos"], config.DEFAULT_CONFIG["rest_pos"])
                self.assertEqual(cfg["drag_mode"], config.DEFAULT_CONFIG["drag_mode"])
                self.assertEqual(cfg["hotkey"], config.DEFAULT_CONFIG["hotkey"])

    def test_rest_corner_click_swats_instead_of_drag(self):
        b = brain.Brain(self.sp, 0.0, 1800, 950, 1800, 950)
        b.tick(0.02, 0.02, 1800, 950, [("down", 1, 500, 400)], self.mk.pop, real_px=500, real_py=400)
        b.tick(0.04, 0.02, 1800, 950, [("up", 1)], self.mk.pop, real_px=500, real_py=400)
        self.assertEqual(b.state, "swat")
        self.assertEqual(b.anim, "left_paw")

    def test_wheel_ignored_during_drag_sit(self):
        b = brain.Brain(self.sp, 0.0, 500, 500, 500, 500)
        b.drag_mode = "sit"
        b.tick(0.02, 0.02, 500, 500, [("down", 1, 500, 500)], self.mk.pop)
        b.tick(0.04, 0.02, 620, 500, [], self.mk.pop)
        b.tick(0.06, 0.02, 640, 500, [("wheel", 120)], self.mk.pop)
        self.assertEqual(b.state, "drag_sit")

    def test_sleep_t0_cleared_on_roll(self):
        b = brain.Brain(self.sp, 0.0, 500, 500, 500, 500)
        b.state = "sleep"
        b.sleep_t0 = 1.0
        b.tick(30.0, 0.02, 500, 500, [("wheel", 120)], self.mk.pop)
        self.assertEqual(b.state, "roll")
        self.assertIsNone(b.sleep_t0)

    def test_sleep_t0_cleared_on_swat_and_pet(self):
        b = brain.Brain(self.sp, 0.0, 500, 500, 500, 500)
        b.state = "sleep"
        b.sleep_t0 = 1.0
        b._swat(10.0, 1)
        self.assertIsNone(b.sleep_t0)
        b.state = "sleep"
        b.sleep_t0 = 1.0
        b.trigger_meow(12.0)
        self.assertIsNone(b.sleep_t0)

    def test_config_rejects_bool_size(self):
        with tempfile.TemporaryDirectory() as td:
            cfg_path = os.path.join(td, "config.json")
            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump({"size": True}, f)
            with patch.object(config, "HERE", td), patch.dict(os.environ, {"APPDATA": os.path.join(td, "empty")}):
                self.assertEqual(config.load_config()["size"], config.DEFAULT_CONFIG["size"])

    def test_panel_refresh_clamps_to_work_area(self):
        class FakeApp:
            dpi = 1.0
            cfg = dict(config.DEFAULT_CONFIG, rest_corner=True, rest_pos="br")

            class sprites:
                @staticmethod
                def pets_info():
                    return [("orange", "Vörös macska", (242, 146, 52))]

        p = panel.Panel(FakeApp())
        p.win = type("W", (), {"visible": True, "blit": lambda *a: None})()
        p._x, p._y = 1480, 900  # túl lent egy 1920x1032 munkaterülethez

        def fake_mon(_hm, ptr):
            mi = ptr._obj
            mi.rcWork.left, mi.rcWork.top, mi.rcWork.right, mi.rcWork.bottom = 0, 0, 1920, 1032
            return 1

        with patch.object(panel.user32, "MonitorFromPoint", return_value=1), \
             patch.object(panel.user32, "GetMonitorInfoW", side_effect=fake_mon):
            p.refresh()
        self.assertLessEqual(p._y + p.h, 1032 - 8)
        self.assertLessEqual(p._x + p.w, 1920 - 8)

    def test_over_panel_helper(self):
        a = object.__new__(appmod.App)
        a.panel = type("P", (), {"is_open": True, "_x": 100, "_y": 200, "w": 430, "h": 500})()
        self.assertTrue(a._over_panel(200, 300))
        self.assertFalse(a._over_panel(50, 300))
        a.panel.is_open = False
        self.assertFalse(a._over_panel(200, 300))

    def test_panel_wm_setcursor_hides_system_cursor(self):
        a = object.__new__(appmod.App)
        a.cfg = dict(config.DEFAULT_CONFIG, hide_pointer=True, visible=True, rest_corner=False)
        a._shell_overlay = False
        a.panel = type("P", (), {"win": type("W", (), {"hwnd": 777})()})()
        seen = []
        with patch.object(win32.user32, "SetCursor", lambda h: seen.append(h) or 0):
            res = a._wndproc(777, win32.WM_SETCURSOR, 0, 0)
        self.assertEqual(res, 1)
        self.assertEqual(seen, [None])

    def test_capture_wins_even_over_open_panel(self):
        with patch.object(win32, "is_capture_active", return_value=True):
            self.assertTrue(win32.is_shell_overlay_active(ignore_tray_overflow=True))

        def fake_cls(name):
            def _fn(_hwnd, buf, _n):
                buf.value = name
                return len(name)
            return _fn

        with patch.object(win32, "is_capture_active", return_value=False), \
             patch.object(win32.user32, "GetForegroundWindow", return_value=123), \
             patch.object(win32.user32, "GetClassNameW", side_effect=fake_cls("TopLevelWindowForOverflowXamlIsland")), \
             patch.object(win32, "_hwnd_exe_name", return_value="explorer.exe"):
            self.assertFalse(win32.is_shell_overlay_active(ignore_tray_overflow=True))
            self.assertTrue(win32.is_shell_overlay_active(ignore_tray_overflow=False))

    def test_panel_github_link(self):
        class FakeApp:
            dpi = 1.0
            _hotkey_ok = True
            _picking_spot = False
            cfg = dict(config.DEFAULT_CONFIG)

            class sprites:
                @staticmethod
                def pets_info():
                    return [("orange", "Vörös macska", (242, 146, 52))]

        _w, _h, _d, regs = panel.Panel(FakeApp())._draw()
        self.assertIn("github", [r[0] for r in regs])
        a = object.__new__(appmod.App)
        a.panel = type("P", (), {"refresh": lambda *x: None})()
        with patch.object(appmod.webbrowser, "open") as wb:
            a.panel_action("github")
        wb.assert_called_once_with(f"https://github.com/{config.GITHUB_REPO}")

    def test_panel_dark_theme_renders(self):
        class FakeApp:
            dpi = 1.0
            _hotkey_ok = True
            _picking_spot = False
            cfg = dict(config.DEFAULT_CONFIG)

            class sprites:
                @staticmethod
                def pets_info():
                    return [(f"p{i}", f"Pet{i} macska", (120, 120, 120)) for i in range(6)]

        with patch.object(panel, "system_dark_theme", return_value=True):
            w, h, data, regs = panel.Panel(FakeApp())._draw()
        self.assertEqual(w, panel.PANEL_W)
        self.assertEqual(len(data), w * h * 4)
        self.assertEqual(len([r for r in regs if r[0].startswith("pet:")]), 6)

    def test_sprites_roll_fallback_to_down_up(self):
        with tempfile.TemporaryDirectory() as td:
            os.makedirs(os.path.join(td, "down"))
            os.makedirs(os.path.join(td, "up"))
            from PIL import Image
            Image.new("RGBA", (174 * 2, 194), (255, 0, 0, 255)).save(os.path.join(td, "down", "roll.webp"))
            Image.new("RGBA", (174 * 2, 194), (0, 255, 0, 255)).save(os.path.join(td, "up", "roll.webp"))
            sp = object.__new__(sprites.Sprites)
            sp.frames_dir = td
            sp._strips = sprites.OrderedDict()
            im_left = sp._strip("left", "roll")
            im_up_r = sp._strip("up_right", "roll")
            self.assertEqual(im_left.getpixel((10, 10))[0], 255)
            self.assertEqual(im_up_r.getpixel((10, 10))[1], 255)

    def test_shell_overlay_pauses_and_unhooks(self):
        a = object.__new__(appmod.App)
        a.cfg = dict(config.DEFAULT_CONFIG, hide_pointer=True, visible=True, rest_corner=False)
        a._shell_overlay = False
        a._overlay_next = 0.0
        a._overlay_hold_until = 0.0
        a._cursor_suppressed = False
        a.hook = 555
        a.hook_cb = None
        a.events = appmod.deque([("down", 1, 10, 10)])
        a._cat_moving = True
        a.panel = type("P", (), {"is_open": False, "_x": 0, "_y": 0, "w": 0, "h": 0})()

        class _W:
            def __init__(self):
                self.visible = True

            def hide(self):
                self.visible = False

        a.cat_win, a.fx_win, a.marker_win = _W(), _W(), _W()
        a.brain = type("B", (), {"last_px": 0, "last_py": 0})()
        unhooked = []
        rehooked = []
        with patch.object(appmod, "is_shell_overlay_active", return_value=True), \
             patch.object(appmod, "hide_system_cursor") as hc, \
             patch.object(win32.user32, "UnhookWindowsHookEx", lambda h: unhooked.append(h) or 1), \
             patch.object(win32.user32, "SetWindowsHookExW", lambda *x: rehooked.append(1) or 999):
            a._sync_shell_overlay(1.0, 500, 500)
            self.assertTrue(a._shell_overlay)
            self.assertEqual(unhooked, [555])
            self.assertIsNone(a.hook)
            self.assertEqual(len(a.events), 0)
            self.assertFalse(a.cat_win.visible)
            hc.assert_called_with(False)
        with patch.object(appmod, "is_shell_overlay_active", return_value=False), \
             patch.object(appmod, "hide_system_cursor") as hc, \
             patch.object(win32.user32, "SetWindowsHookExW", lambda *x: rehooked.append(1) or 999):
            a._sync_shell_overlay(2.0, 500, 500)
            self.assertFalse(a._shell_overlay)
            self.assertEqual(a.hook, 999)
            self.assertTrue(rehooked)
            hc.assert_called_with(True)

    def test_reduce_motion_blocks_spin_roll_purr(self):
        b = brain.Brain(self.sp, 0.0, 500, 500, 500, 500)
        b.reduce_motion = True
        b.tick(0.02, 0.02, 500, 500, [("wheel", 120)], self.mk.pop)
        self.assertNotEqual(b.state, "roll")
        t = 0.02
        for x in (512, 488, 514, 490, 510):
            t += 0.08
            b.tick(t, 0.08, x, 500, [], self.mk.pop)
        self.assertNotEqual(b.state, "purr")
        b.path.clear()
        for i, x in enumerate((500, 560, 500, 560, 500, 560)):
            b.path.append((t + i * 0.05, x, 500))
        self.assertFalse(b.try_shake(t + 0.3, 560, 500))

    def test_press_on_text_forces_drag_sit(self):
        b = brain.Brain(self.sp, 0.0, 500, 500, 500, 500)
        b.drag_mode = "stretch"
        b.next_press_on_text = True
        b.tick(0.02, 0.02, 500, 500, [("down", 1, 500, 500)], self.mk.pop)
        b.next_press_on_text = False
        b.tick(0.04, 0.02, 620, 500, [], self.mk.pop)
        self.assertEqual(b.state, "drag_sit")
        b.tick(0.06, 0.02, 620, 500, [("up", 1)], self.mk.pop)
        self.assertFalse(b.press_on_text)

    def test_updater_parse_and_check(self):
        self.assertEqual(updater.parse_version("v1.2.3"), (1, 2, 3))
        self.assertGreater(updater.parse_version("v1.0.3"), updater.parse_version("1.0.2"))

        class FakeResp:
            def __init__(self, payload):
                self._b = json.dumps(payload).encode("utf-8")

            def read(self):
                return self._b

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        with patch.object(updater.urllib.request, "urlopen",
                          return_value=FakeResp({"tag_name": "v9.9.9", "html_url": "https://example.com/r"})):
            res = updater.check_latest_release("1.0.2")
            self.assertEqual(res["status"], "update")
            self.assertEqual(res["latest"], "v9.9.9")
        with patch.object(updater.urllib.request, "urlopen",
                          return_value=FakeResp({"tag_name": "v1.0.2", "html_url": "https://example.com/r"})):
            self.assertEqual(updater.check_latest_release("1.0.2")["status"], "up_to_date")

    def test_follow_target_guard_dodge_dist_and_custom(self):
        a = object.__new__(appmod.App)
        a.cfg = dict(config.DEFAULT_CONFIG, guard_mode="dodge", follow_dist="near", rest_corner=False)
        a.k = 1.0
        a.dpi = 1.0
        a._shell_overlay = False
        a._trail_ux, a._trail_uy = -1.0, 0.0
        a._trail_last = (500, 500)
        a._dodge_sx = a._dodge_sy = 1
        a.panel = type("P", (), {"is_open": False, "_x": 0, "_y": 0, "w": 0, "h": 0})()
        a.brain = brain.Brain(self.sp, 0.0, 500, 500, 500, 500)
        with patch.object(appmod, "monitor_work_area", return_value=(0, 0, 1920, 1032)):
            tx, ty = a._follow_target(500, 500, "ibeam")
            self.assertGreater(tx, 520)
            a.cfg["guard_mode"] = "stay"
            a.cfg["follow_dist"] = "far"
            tx2, ty2 = a._follow_target(500, 500, "arrow")
            self.assertLess(tx2, 430)
            # 120 tick álló egérnél: a macska nyugodtan megáll, NEM oszcillál oda-vissza!
            t = 0.0
            for _ in range(120):
                t += 1.0 / 60.0
                a._update_trail(500, 500, 1.0 / 60.0)
                ttx, tty = a._follow_target(500, 500, "arrow")
                a.brain.tick(t, 1.0 / 60.0, ttx, tty, [], self.mk.pop, real_px=500, real_py=500)
            self.assertIn(a.brain.state, ("idle", "sit"))
            self.assertAlmostEqual(a.brain.x, tx2, delta=1.0)
            a.cfg["rest_corner"] = True
            a.cfg["rest_pos"] = "custom"
            a.cfg["rest_custom"] = [300, 400]
            self.assertEqual(a._follow_target(900, 900, "arrow"), (300.0, 400.0))

    def test_guard_hold_smooths_line_gaps(self):
        a = object.__new__(appmod.App)
        a.cfg = dict(config.DEFAULT_CONFIG, guard_mode="hide", rest_corner=False)
        a._shell_overlay = False
        a._guard_until = 0.0
        a._guard_active = False
        a.panel = type("P", (), {"is_open": False, "_x": 0, "_y": 0, "w": 0, "h": 0})()
        self.assertTrue(a._update_guard(1.0, 500, 500, "ibeam"))
        # sorközben 0.15s múlva arrow-t ad vissza → még aktív marad!
        self.assertTrue(a._update_guard(1.15, 500, 505, "arrow"))
        # GUARD_HOLD lejárta után kikapcsol
        self.assertFalse(a._update_guard(1.0 + appmod.GUARD_HOLD + 0.05, 500, 505, "arrow"))

    def test_config_validates_new_fields(self):
        with tempfile.TemporaryDirectory() as td:
            cfg_path = os.path.join(td, "config.json")
            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump({"guard_mode": "invalid", "follow_dist": 42, "rest_custom": [100, "x"], "reduce_motion": 1}, f)
            with patch.object(config, "HERE", td), patch.dict(os.environ, {"APPDATA": os.path.join(td, "empty")}):
                cfg = config.load_config()
                self.assertEqual(cfg["guard_mode"], "stay")
                self.assertEqual(cfg["follow_dist"], "near")
                self.assertIsNone(cfg["rest_custom"])
                self.assertTrue(cfg["reduce_motion"])


if __name__ == "__main__":
    unittest.main()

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

from macskattinto import app as appmod, brain, config, effects, panel, sprites, win32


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

    def test_roll_faces_down(self):
        b = brain.Brain(self.sp, 0.0, 500, 500, 500, 500)
        b.dir = 0  # right
        b.tick(0.02, 0.02, 500, 500, [("wheel", 120)], self.mk.pop)
        self.assertEqual(b.state, "roll")
        self.assertEqual(b.anim, "roll")
        self.assertEqual(b.dir, self.sp.dirs.index("down"))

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
            self.assertEqual(w, 430)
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
             patch.object(win32.user32, "GetClassNameW", side_effect=fake_cls("Chrome_WidgetWin_1")), \
             patch.object(win32.user32, "GetWindowThreadProcessId", return_value=1):
            self.assertFalse(win32.is_shell_overlay_active())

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


if __name__ == "__main__":
    unittest.main()

# -*- coding: utf-8 -*-
"""Grafikus beállítás-panel: réteg-ablakban Pillow-val rajzolt kártyák."""
import ctypes
import math
import os
from PIL import Image, ImageDraw, ImageFont

from .config import (
    DRAG_MODES,
    FOLLOW_DISTS,
    GUARD_MODES,
    HOTKEYS,
    MARKERS,
    REST_CORNERS,
    SIZES,
    autostart_enabled,
    system_dark_theme,
)
from .sprites import premul_bgra
from .win32 import MONITORINFOEXW, POINT, LayeredWindow, user32

PANEL_W = 460          # logikai px szélesség
LIGHT_THEME = {
    "panel_bg": (248, 248, 244, 255),
    "card_bg": (236, 236, 232, 255),
    "txt": (26, 26, 28, 255),
    "txt2": (108, 108, 112, 255),
    "accent": (243, 182, 49, 255),
    "seg_bg": (223, 223, 219, 255),
    "seg_sel": (255, 255, 255, 255),
    "border": (208, 208, 203, 255),
    "tog_off": (203, 203, 199, 255),
    "knob_off": (52, 52, 54, 255),
    "btn_bg": (228, 228, 224, 255),
    "quit_bg": (229, 229, 225, 255),
    "danger": (176, 44, 44, 255),
    "warn": (196, 48, 48, 255),
    "link": (46, 102, 184, 255),
    "sw_border": (0, 0, 0, 64),
}
DARK_THEME = {
    "panel_bg": (30, 31, 36, 255),
    "card_bg": (42, 44, 51, 255),
    "txt": (238, 240, 245, 255),
    "txt2": (162, 166, 178, 255),
    "accent": (243, 182, 49, 255),
    "seg_bg": (54, 57, 66, 255),
    "seg_sel": (32, 34, 40, 255),
    "border": (68, 71, 82, 255),
    "tog_off": (76, 80, 92, 255),
    "knob_off": (212, 215, 224, 255),
    "btn_bg": (56, 59, 68, 255),
    "quit_bg": (56, 59, 68, 255),
    "danger": (244, 114, 114, 255),
    "warn": (244, 114, 114, 255),
    "link": (118, 174, 252, 255),
    "sw_border": (255, 255, 255, 72),
}
_FONTS = {}


def _font(px, bold=False):
    key = (max(6, int(round(px))), bool(bold))
    f = _FONTS.get(key)
    if f is None:
        try:
            fname = "segoeuib.ttf" if bold else "segoeui.ttf"
            f = ImageFont.truetype(os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", fname), key[0])
        except Exception:
            f = ImageFont.load_default()
        _FONTS[key] = f
    return f


class _PanelPainter:
    """Segédosztály a beállítás-panel Pillow-s elemeinek (kártya, kapcsoló, szegmens) rajzolásához."""

    def __init__(self, scale, dark=False):
        self.s = max(0.5, float(scale or 1.0))
        self.pal = DARK_THEME if dark else LIGHT_THEME
        self.f_title = _font(15 * self.s, True)
        self.f_label = _font(12.5 * self.s)
        self.f_seg = _font(11.5 * self.s)
        self.f_small = _font(10.5 * self.s)
        self.canvas = Image.new("RGBA", (self.px(PANEL_W), self.px(1400)), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.canvas)
        self.regions = []

    def px(self, v):
        return int(round(v * self.s))

    def card(self, y, h):
        p = self.px
        self.d.rounded_rectangle([p(10), p(y), p(PANEL_W - 10), p(y + h)],
                                 radius=p(12), fill=self.pal["card_bg"])

    def toggle(self, x, y, w, h, on):
        p = self.px
        self.d.rounded_rectangle([p(x), p(y), p(x + w), p(y + h)],
                                 radius=p(h / 2.0), fill=self.pal["accent"] if on else self.pal["tog_off"])
        r = h / 2.0 - 2.5
        cx = (x + w - h / 2.0) if on else (x + h / 2.0)
        cy = y + h / 2.0
        self.d.ellipse([p(cx - r), p(cy - r), p(cx + r), p(cy + r)],
                       fill=(255, 255, 255, 255) if on else self.pal["knob_off"])

    def trow(self, y, label, on, act):
        p = self.px
        self.d.text((p(20), p(y + 15)), label, font=self.f_label, fill=self.pal["txt"], anchor="lm")
        self.toggle(PANEL_W - 20 - 44, y + 4, 44, 22, on)
        self.regions.append((act, p(12), p(y), p(PANEL_W - 12), p(y + 30)))
        return y + 34

    def seg(self, x, y, w, h, items, sel, fnt=None):
        n = len(items)
        if not n:
            return
        p = self.px
        fnt = fnt or self.f_seg
        self.d.rounded_rectangle([p(x), p(y), p(x + w), p(y + h)], radius=p(10), fill=self.pal["seg_bg"])
        cw = w / float(n)
        for i, (key, label, sw) in enumerate(items):
            ix = x + i * cw
            on = (key == sel)
            if on:
                self.d.rounded_rectangle([p(ix + 2), p(y + 2), p(ix + cw - 2), p(y + h - 2)],
                                         radius=p(8), fill=self.pal["seg_sel"], outline=self.pal["accent"],
                                         width=max(1, p(1.6)))
            tw = self.d.textlength(label, font=fnt) / self.s
            tot = tw + (14.0 if sw is not None else 0.0)
            tx = ix + (cw - tot) / 2.0
            if sw is not None:
                self.d.ellipse([p(tx), p(y + h / 2.0 - 4.5), p(tx + 9), p(y + h / 2.0 + 4.5)],
                               fill=sw + (255,), outline=self.pal["sw_border"])
                tx += 14.0
            self.d.text((p(tx), p(y + h / 2.0)), label, font=fnt,
                        fill=self.pal["txt"] if on else self.pal["txt2"], anchor="lm")
            self.regions.append((key, p(ix), p(y), p(ix + cw), p(y + h)))

    def sblock(self, y, caption, items, sel, fnt=None, warn=None):
        p = self.px
        if caption:
            self.d.text((p(20), p(y)), caption, font=self.f_label, fill=self.pal["txt"])
            if warn:
                self.d.text((p(PANEL_W - 20), p(y + 1)), warn, font=self.f_small,
                            fill=self.pal["warn"], anchor="rt")
            y += 18
        self.seg(20, y, PANEL_W - 40, 27, items, sel, fnt)
        return y + 33

    def sblock_pair(self, y, cap_l, items_l, sel_l, cap_r, items_r, sel_r, fnt=None):
        """Két szegmentált választó egymás mellett (helytakarékos elrendezés)."""
        p = self.px
        gap = 12
        hw = (PANEL_W - 40 - gap) / 2.0
        lx = 20
        rx = 20 + hw + gap
        self.d.text((p(lx), p(y)), cap_l, font=self.f_label, fill=self.pal["txt"])
        self.d.text((p(rx), p(y)), cap_r, font=self.f_label, fill=self.pal["txt"])
        y += 18
        self.seg(lx, y, hw, 27, items_l, sel_l, fnt)
        self.seg(rx, y, hw, 27, items_r, sel_r, fnt)
        return y + 33

    def finish(self, height):
        pw, ph = self.px(PANEL_W), self.px(height)
        img = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
        dd = ImageDraw.Draw(img)
        dd.rounded_rectangle([0, 0, pw - 1, ph - 1], radius=self.px(16), fill=self.pal["panel_bg"],
                             outline=self.pal["border"], width=max(1, self.px(1)))
        img.alpha_composite(self.canvas.crop((0, 0, pw, ph)))
        return pw, ph, premul_bgra(img.convert("RGBa")), self.regions


class Panel:
    """Grafikus beállítás-panel: réteg-ablakban Pillow-val rajzolt kártyák.

    Nem záródik be kattintásra (mint a natív menü): a beállítás azonnal életbe lép és a
    panel újrarajzolódik. Zárja: a ×, a panelen kívüli kattintás, vagy a tálcaikon újbóli
    klikkje (a tálcaikon bal klikkje nyit/zár)."""

    def __init__(self, app):
        self.app = app
        self.win = None
        self._x = self._y = 0
        self.w = self.h = 0
        self.data = None
        self.regions = []

    @property
    def is_open(self):
        return self.win is not None and self.win.visible

    def open(self):
        if self.win is None:
            self.win = LayeredWindow("CatCursorPanel", 8, 8, 0, 0, click_through=False)
            self.win.hide()
        self.render()
        self.place()
        self.win.set_exclude_capture(bool(self.app.cfg.get("hide_capture")))
        self.win.show()
        self.app._raise()          # azonnal a helyére: panel alul, macska fölötte

    def hide(self):
        if self.win is not None:
            self.win.hide()

    def toggle(self):
        if self.is_open:
            self.hide()
        else:
            self.open()

    def render(self):
        self.w, self.h, self.data, self.regions = self._draw()

    def blit(self):
        self.win.blit(self.w, self.h, self.data, self._x, self._y)

    def _clamp_pos(self, ref_x=None, ref_y=None):
        """A panelt a monitor munkaterületére szorítja (méret- vagy DPI-változásnál ne lógjon ki)."""
        if ref_x is None or ref_y is None:
            ref_x = self._x + self.w // 2
            ref_y = self._y + self.h // 2
        L, T, R, B = 0, 0, 1920, 1080
        hm = user32.MonitorFromPoint(POINT(int(ref_x), int(ref_y)), 2)
        mi = MONITORINFOEXW()
        mi.cbSize = ctypes.sizeof(mi)
        if hm and user32.GetMonitorInfoW(hm, ctypes.byref(mi)):
            L, T, R, B = mi.rcWork.left, mi.rcWork.top, mi.rcWork.right, mi.rcWork.bottom
        self._x = max(L + 8, min(self._x, R - self.w - 8))
        self._y = max(T + 8, min(self._y, B - self.h - 8))

    def place(self):
        """A kurzorhoz igazítva (balra-felé), a monitor munkaterületére szorítva."""
        pt = POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        self._x = int(pt.x) - self.w - 10
        self._y = int(pt.y) - self.h - 10
        self._clamp_pos(pt.x, pt.y)
        self.blit()

    def refresh(self):
        if self.is_open:
            self.render()
            self._clamp_pos()
            self.blit()

    def click(self, lx, ly):
        for act, x0, y0, x1, y1 in self.regions:
            if x0 <= lx < x1 and y0 <= ly < y1:
                self.app.panel_action(act)
                return True
        return False

    def _draw(self):
        """(w, h, premultiplied BGRA, régiók) — a teljes panel kirajzolása."""
        pt = _PanelPainter(getattr(self.app, "dpi", 1.0), dark=system_dark_theme())
        p = pt.px
        cfg = self.app.cfg

        # fejléc
        y = 7
        pt.d.text((p(18), p(y + 17)), "Macskattintó", font=pt.f_title, fill=pt.pal["txt"], anchor="lm")
        bx = PANEL_W - 18 - 26
        pt.d.rounded_rectangle([p(bx), p(y + 5), p(bx + 26), p(y + 31)],
                               radius=p(8), fill=pt.pal["btn_bg"])
        pt.d.line([p(bx + 8), p(y + 13), p(bx + 18), p(y + 23)], fill=pt.pal["txt2"], width=max(1, p(1.7)))
        pt.d.line([p(bx + 18), p(y + 13), p(bx + 8), p(y + 23)], fill=pt.pal["txt2"], width=max(1, p(1.7)))
        pt.regions.append(("close", p(bx - 4), p(y + 1), p(bx + 30), p(y + 35)))
        y += 38 + 6

        # 1. kártya: macska
        show_corners = bool(cfg.get("rest_corner"))
        show_custom_btn = show_corners and cfg.get("rest_pos") == "custom"
        h1 = 286 + (33 if show_corners else 0) + (33 if show_custom_btn else 0)
        pt.card(y, h1)
        ty = y + 8
        ty = pt.trow(ty, "Megjelenítés", bool(cfg.get("visible")), "visible")
        ty = pt.trow(ty, "Rendszerkurzor elrejtése", bool(cfg.get("hide_pointer")), "hide_pointer")
        ty = pt.trow(ty, "Elrejtés képernyőképről", bool(cfg.get("hide_capture")), "hide_capture")
        ty = pt.trow(ty, "Csökkentett mozgás", bool(cfg.get("reduce_motion")), "reduce_motion")
        ty = pt.trow(ty, "Sarokban pihenés", show_corners, "rest_corner")
        if show_corners:
            ty = pt.sblock(ty, "",
                           [("rest_pos:" + k, lab, None) for k, lab in REST_CORNERS],
                           "rest_pos:" + cfg.get("rest_pos", "br"), pt.f_small)
            if show_custom_btn:
                picking = bool(getattr(self.app, "_picking_spot", False))
                rc = cfg.get("rest_custom")
                if picking:
                    lab = "Kattints a képernyőre a hely kijelöléséhez…"
                elif isinstance(rc, (list, tuple)) and len(rc) == 2:
                    lab = f"Hely kijelölése… (jelenleg: {int(rc[0])}, {int(rc[1])})"
                else:
                    lab = "Hely kijelölése…"
                ty = pt.sblock(ty, "", [("pick_spot", lab, None)], "pick_spot" if picking else "", pt.f_small)
        ty = pt.sblock_pair(
            ty,
            "Szöveg fölött",
            [("guard_mode:" + k, lab, None) for k, lab in GUARD_MODES],
            "guard_mode:" + cfg.get("guard_mode", "stay"),
            "Követési távolság",
            [("follow_dist:" + k, lab, None) for k, lab in FOLLOW_DISTS],
            "follow_dist:" + cfg.get("follow_dist", "near"),
            pt.f_small,
        )
        pt.sblock(ty, "Húzáskor",
                  [("drag_mode:" + k, lab, None) for k, lab in DRAG_MODES],
                  "drag_mode:" + cfg.get("drag_mode", "stretch"))
        y += h1 + 6

        # 2. kártya: jelölő (3-as sorokban, hogy kényelmesen elférjen mind a 6 típus)
        m_rows = [MARKERS[i:i + 3] for i in range(0, len(MARKERS), 3)]
        h2 = 12 + 51 * 2 + 33 * (len(m_rows) - 1)
        pt.card(y, h2)
        sy = y + 8
        for ri, chunk in enumerate(m_rows):
            sy = pt.sblock(sy, "Jelölő típusa" if ri == 0 else "",
                           [("marker:" + k, lab, None) for k, lab in chunk],
                           "marker:" + cfg.get("marker", "paw"))
        sy = pt.sblock(sy, "Mikor látszódjon",
                       [("always:1", "Mindig", None), ("always:0", "Kattintáskor", None)],
                       "always:1" if cfg.get("marker_always") else "always:0")
        y += h2 + 6

        # 3. kártya: megjelenés (kiegyenlített sorok: 5 → 3+2, 8 → 4+4)
        pets = self.app.sprites.pets_info()
        if pets:
            n_rows = max(1, math.ceil(len(pets) / 4.0))
            per_row = math.ceil(len(pets) / float(n_rows))
            rows = [pets[i:i + per_row] for i in range(0, len(pets), per_row)]
        else:
            rows = [[]]
        h3 = 12 + 51 * 2 + 33 * (len(rows) - 1)
        pt.card(y, h3)
        sy = y + 8
        sy = pt.sblock(sy, "Méret",
                       [("size:%s" % s_, "{}%".format(int(round(s_ * 100))), None) for s_ in SIZES],
                       "size:%s" % cfg.get("size"))
        for ri, chunk in enumerate(rows):
            sy = pt.sblock(sy, "Kisállat" if ri == 0 else "",
                           [("pet:" + pid, lab.replace(" macska", ""), sw) for pid, lab, sw in chunk],
                           "pet:" + cfg.get("pet", ""))
        y += h3 + 6

        # 4. kártya: rendszer
        hk_warn = None
        if cfg.get("hotkey", HOTKEYS[0][0]) != "Nincs" and not getattr(self.app, "_hotkey_ok", True):
            hk_warn = "Foglalt kombináció!"
        h4 = 95
        pt.card(y, h4)
        ty = y + 8
        ty = pt.trow(ty, "Indulás a Windows-zal", bool(autostart_enabled()), "autostart")
        ty = pt.sblock(ty, "Gyorsbillentyű",
                       [("hotkey:" + nm, nm, None) for nm, _m, _v in HOTKEYS],
                       "hotkey:" + cfg.get("hotkey", HOTKEYS[0][0]), pt.f_small, warn=hk_warn)
        y += h4 + 6

        # lábléc: Kilépés + súgó
        pt.d.rounded_rectangle([p(20), p(y), p(20 + 88), p(y + 29)],
                               radius=p(8), fill=pt.pal["quit_bg"])
        pt.d.text((p(20 + 44), p(y + 14.5)), "Kilépés",
                  font=pt.f_label, fill=pt.pal["danger"], anchor="mm")
        pt.regions.append(("quit", p(16), p(y - 2), p(20 + 92), p(y + 31)))
        gh_txt = "github.com/farkasszte/macskattinto"
        gh_w = pt.d.textlength(gh_txt, font=pt.f_small) / pt.s
        gh_x1 = PANEL_W - 20
        gh_x0 = gh_x1 - gh_w
        gh_col = pt.pal["link"]
        pt.d.text((p(gh_x1), p(y + 14.5)), gh_txt,
                  font=pt.f_small, fill=gh_col, anchor="rm")
        pt.d.line([(p(gh_x0), p(y + 21)), (p(gh_x1), p(y + 21))],
                  fill=gh_col, width=max(1, p(1)))
        pt.regions.append(("github", p(gh_x0 - 4), p(y + 2), p(gh_x1 + 4), p(y + 27)))
        y += 29 + 7

        return pt.finish(y + 2)

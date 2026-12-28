# -*- coding: utf-8 -*-
"""Grafikus beállítás-panel: réteg-ablakban Pillow-val rajzolt kártyák."""
import ctypes
import math
import os
from PIL import Image, ImageDraw, ImageFont

from .config import DRAG_MODES, HOTKEYS, MARKERS, REST_CORNERS, SIZES, autostart_enabled
from .sprites import premul_bgra
from .win32 import MONITORINFOEXW, POINT, LayeredWindow, user32

PANEL_W = 430          # logikai px szélesség
PANEL_BG = (248, 248, 244, 255)
CARD_BG = (236, 236, 232, 255)
TXT = (26, 26, 28, 255)
TXT2 = (108, 108, 112, 255)
ACCENT = (243, 182, 49, 255)
SEG_BG = (223, 223, 219, 255)
SEG_SEL = (255, 255, 255, 255)
PANEL_BORDER = (208, 208, 203, 255)
TOG_OFF = (203, 203, 199, 255)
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

    def __init__(self, scale):
        self.s = max(0.5, float(scale or 1.0))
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
                                 radius=p(12), fill=CARD_BG)

    def toggle(self, x, y, w, h, on):
        p = self.px
        self.d.rounded_rectangle([p(x), p(y), p(x + w), p(y + h)],
                                 radius=p(h / 2.0), fill=ACCENT if on else TOG_OFF)
        r = h / 2.0 - 2.5
        cx = (x + w - h / 2.0) if on else (x + h / 2.0)
        cy = y + h / 2.0
        self.d.ellipse([p(cx - r), p(cy - r), p(cx + r), p(cy + r)],
                       fill=(255, 255, 255, 255) if on else (52, 52, 54, 255))

    def trow(self, y, label, on, act):
        p = self.px
        self.d.text((p(22), p(y + 17)), label, font=self.f_label, fill=TXT, anchor="lm")
        self.toggle(PANEL_W - 22 - 46, y + 5, 46, 24, on)
        self.regions.append((act, p(12), p(y), p(PANEL_W - 12), p(y + 34)))
        return y + 40

    def seg(self, x, y, w, h, items, sel, fnt=None):
        n = len(items)
        if not n:
            return
        p = self.px
        fnt = fnt or self.f_seg
        self.d.rounded_rectangle([p(x), p(y), p(x + w), p(y + h)], radius=p(10), fill=SEG_BG)
        cw = w / float(n)
        for i, (key, label, sw) in enumerate(items):
            ix = x + i * cw
            on = (key == sel)
            if on:
                self.d.rounded_rectangle([p(ix + 2), p(y + 2), p(ix + cw - 2), p(y + h - 2)],
                                         radius=p(8), fill=SEG_SEL, outline=ACCENT,
                                         width=max(1, p(1.6)))
            tw = self.d.textlength(label, font=fnt) / self.s
            tot = tw + (14.0 if sw is not None else 0.0)
            tx = ix + (cw - tot) / 2.0
            if sw is not None:
                self.d.ellipse([p(tx), p(y + h / 2.0 - 4.5), p(tx + 9), p(y + h / 2.0 + 4.5)],
                               fill=sw + (255,), outline=(0, 0, 0, 64))
                tx += 14.0
            self.d.text((p(tx), p(y + h / 2.0)), label, font=fnt,
                        fill=TXT if on else TXT2, anchor="lm")
            self.regions.append((key, p(ix), p(y), p(ix + cw), p(y + h)))

    def sblock(self, y, caption, items, sel, fnt=None):
        p = self.px
        if caption:
            self.d.text((p(22), p(y)), caption, font=self.f_label, fill=TXT)
            y += 21
        self.seg(22, y, PANEL_W - 44, 30, items, sel, fnt)
        return y + 38

    def finish(self, height):
        pw, ph = self.px(PANEL_W), self.px(height)
        img = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
        dd = ImageDraw.Draw(img)
        dd.rounded_rectangle([0, 0, pw - 1, ph - 1], radius=self.px(16), fill=PANEL_BG,
                             outline=PANEL_BORDER, width=max(1, self.px(1)))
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
        pt = _PanelPainter(getattr(self.app, "dpi", 1.0))
        p = pt.px
        cfg = self.app.cfg

        # fejléc
        y = 8
        pt.d.text((p(18), p(y + 19)), "Macskattintó", font=pt.f_title, fill=TXT, anchor="lm")
        bx = PANEL_W - 18 - 28
        pt.d.rounded_rectangle([p(bx), p(y + 6), p(bx + 28), p(y + 34)],
                               radius=p(9), fill=(228, 228, 224, 255))
        pt.d.line([p(bx + 9), p(y + 14), p(bx + 19), p(y + 26)], fill=TXT2, width=max(1, p(1.7)))
        pt.d.line([p(bx + 19), p(y + 14), p(bx + 9), p(y + 26)], fill=TXT2, width=max(1, p(1.7)))
        pt.regions.append(("close", p(bx - 4), p(y + 2), p(bx + 32), p(y + 38)))
        y += 42 + 8

        # 1. kártya: macska
        show_corners = bool(cfg.get("rest_corner"))
        h1 = 233 + (38 if show_corners else 0)
        pt.card(y, h1)
        ty = y + 10
        ty = pt.trow(ty, "Megjelenítése", bool(cfg.get("visible")), "visible")
        ty = pt.trow(ty, "Rendszerkurzor elrejtése", bool(cfg.get("hide_pointer")), "hide_pointer")
        ty = pt.trow(ty, "Elrejtés képernyőképről", bool(cfg.get("hide_capture")), "hide_capture")
        ty = pt.trow(ty, "Sarokban pihenés", show_corners, "rest_corner")
        if show_corners:
            ty = pt.sblock(ty, "",
                           [("rest_pos:" + k, lab, None) for k, lab in REST_CORNERS],
                           "rest_pos:" + cfg.get("rest_pos", "br"), pt.f_small)
        pt.sblock(ty, "Húzáskor",
                  [("drag_mode:" + k, lab, None) for k, lab in DRAG_MODES],
                  "drag_mode:" + cfg.get("drag_mode", "stretch"))
        y += h1 + 8

        # 2. kártya: jelölő (3-as sorokban, hogy kényelmesen elférjen mind a 6 típus)
        m_rows = [MARKERS[i:i + 3] for i in range(0, len(MARKERS), 3)]
        h2 = 12 + 59 * 2 + 38 * (len(m_rows) - 1)
        pt.card(y, h2)
        sy = y + 10
        for ri, chunk in enumerate(m_rows):
            sy = pt.sblock(sy, "Jelölő típusa" if ri == 0 else "",
                           [("marker:" + k, lab, None) for k, lab in chunk],
                           "marker:" + cfg.get("marker", "paw"))
        sy = pt.sblock(sy, "Mikor látszódjon",
                       [("always:1", "Mindig", None), ("always:0", "Kattintáskor", None)],
                       "always:1" if cfg.get("marker_always") else "always:0")
        y += h2 + 8

        # 3. kártya: megjelenés (kiegyenlített sorok: 5 → 3+2, 8 → 4+4)
        pets = self.app.sprites.pets_info()
        if pets:
            n_rows = max(1, math.ceil(len(pets) / 4.0))
            per_row = math.ceil(len(pets) / float(n_rows))
            rows = [pets[i:i + per_row] for i in range(0, len(pets), per_row)]
        else:
            rows = [[]]
        h3 = 12 + 59 * 2 + 38 * (len(rows) - 1)
        pt.card(y, h3)
        sy = y + 10
        sy = pt.sblock(sy, "Méret",
                       [("size:%s" % s_, "{}%".format(int(round(s_ * 100))), None) for s_ in SIZES],
                       "size:%s" % cfg.get("size"))
        for ri, chunk in enumerate(rows):
            sy = pt.sblock(sy, "Kisállat" if ri == 0 else "",
                           [("pet:" + pid, lab.replace(" macska", ""), sw) for pid, lab, sw in chunk],
                           "pet:" + cfg.get("pet", ""))
        y += h3 + 8

        # 4. kártya: rendszer
        pt.card(y, 111)
        ty = y + 10
        ty = pt.trow(ty, "Indulás a Windows-zal", bool(autostart_enabled()), "autostart")
        ty = pt.sblock(ty, "Gyorsbillentyű",
                       [("hotkey:" + nm, nm, None) for nm, _m, _v in HOTKEYS],
                       "hotkey:" + cfg.get("hotkey", HOTKEYS[0][0]), pt.f_small)
        y += 111 + 8

        # lábléc: Kilépés + súgó
        pt.d.rounded_rectangle([p(22), p(y), p(22 + 92), p(y + 32)],
                               radius=p(9), fill=(229, 229, 225, 255))
        pt.d.text((p(22 + 46), p(y + 16)), "Kilépés",
                  font=pt.f_label, fill=(176, 44, 44, 255), anchor="mm")
        pt.regions.append(("quit", p(18), p(y - 2), p(22 + 96), p(y + 34)))
        pt.d.text((p(PANEL_W - 22), p(y + 16)), "github.com/farkasszte/macskattinto",
                  font=pt.f_small, fill=TXT2, anchor="rm")
        y += 32 + 8

        return pt.finish(y + 2)

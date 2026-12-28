# -*- coding: utf-8 -*-
"""Csomag-független lebegő effekt-részecskék (Zzz alváshoz, szív doromboláshoz, csillag szédüléshez)."""
import math
import os
from PIL import Image, ImageDraw, ImageFont

from .sprites import premul_bgra

_FX_FONTS = {}


def _fx_font(px):
    key = max(8, int(round(px)))
    f = _FX_FONTS.get(key)
    if f is None:
        try:
            f = ImageFont.truetype(
                os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "segoeuib.ttf"),
                key,
            )
        except Exception:
            f = ImageFont.load_default()
        _FX_FONTS[key] = f
    return f


def _draw_heart(d, cx, cy, r, fill):
    pts = []
    for i in range(20):
        a = 2.0 * math.pi * i / 20.0
        x = 16.0 * (math.sin(a) ** 3)
        y = -(13.0 * math.cos(a) - 5.0 * math.cos(2 * a) - 2.0 * math.cos(3 * a) - math.cos(4 * a))
        pts.append((cx + x * r / 16.0, cy + y * r / 16.0))
    d.polygon(pts, fill=fill)


def _draw_star(d, cx, cy, r_out, r_in, angle, fill):
    pts = []
    for i in range(10):
        r = r_out if i % 2 == 0 else r_in
        a = angle + i * math.pi / 5.0
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    d.polygon(pts, fill=fill)


def render_effect_frame(state, t, scale=1.0):
    """(w, h, premultiplied BGRA) a megadott állapothoz (`sleep`/`purr`/`spin`) és időhöz, vagy None."""
    if state not in ("sleep", "purr", "spin"):
        return None
    s = max(0.6, float(scale))
    w = max(32, int(round(92 * s)))
    h = max(32, int(round(72 * s)))
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    if state == "sleep":
        # 3 felfelé lebegő, elhalványuló „Z” betű
        for i in range(3):
            ph = (t * 0.55 + i / 3.0) % 1.0
            x = w * (0.28 + 0.42 * ph) + math.sin(ph * math.pi * 2.0) * 4.0 * s
            y = h * (0.82 - 0.68 * ph)
            alpha = int(255 * math.sin(ph * math.pi))
            if alpha < 12:
                continue
            fs = (12.0 + 10.0 * ph) * s
            fnt = _fx_font(fs)
            # puha sötét/fehér kontúr az olvashatóságért világos és sötét háttéren is
            d.text((x, y), "Z", font=fnt, fill=(255, 255, 255, alpha), anchor="mm",
                   stroke_width=max(1, int(round(2.0 * s))), stroke_fill=(54, 70, 110, alpha))
    elif state == "purr":
        # 3 lebegő rózsaszín szívecske
        for i in range(3):
            ph = (t * 0.85 + i / 3.0) % 1.0
            x = w * (0.25 + 0.25 * i) + math.sin(ph * math.pi * 2.0 + i) * 6.0 * s
            y = h * (0.82 - 0.64 * ph)
            alpha = int(255 * math.sin(ph * math.pi))
            if alpha < 12:
                continue
            r = (6.5 + 3.5 * ph) * s
            _draw_heart(d, x, y, r + 1.4 * s, (255, 255, 255, alpha))
            _draw_heart(d, x, y, r, (244, 102, 134, alpha))
    elif state == "spin":
        # 3 keringő arany csillag
        cx, cy = w * 0.5, h * 0.56
        rx, ry = 32.0 * s, 11.0 * s
        for i in range(3):
            a = t * 5.2 + i * (2.0 * math.pi / 3.0)
            x = cx + math.cos(a) * rx
            y = cy + math.sin(a) * ry
            r = (8.5 + 1.8 * math.sin(a)) * s
            _draw_star(d, x, y, r + 1.4 * s, r * 0.45 + 0.8 * s, a * 0.8, (255, 255, 255, 245))
            _draw_star(d, x, y, r, r * 0.45, a * 0.8, (250, 206, 52, 255))

    return w, h, premul_bgra(im)

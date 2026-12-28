# -*- coding: utf-8 -*-
"""Kisállat-csomagok (sprite csíkok, LRU cache) és kattintás-jelölők (Marker)."""
import json
import os
from collections import OrderedDict
from PIL import Image

from . import config
from .win32 import system_arrow

STRIP_CACHE = 8           # egyszerre megőrzött csík (irány, animáció) – 2,2 MB/db, hideg betöltés ~3 ms
FRAME_CACHE = 128         # egyszerre megőrzött kész frame (premultiplied BGRA)
MARKER_CACHE = 64         # jelölő-frame-ek (pop-animáció méretek/alfa)
MARKER_FALLBACK_SIZE = 24.0   # ha nincs megadva a jelölő mérete (logikai px)


def premul_bgra(im):
    """RGBa (premultiplied) PIL kép -> BGRA bájtok az UpdateLayeredWindow-hoz."""
    if im.mode != "RGBa":
        im = im.convert("RGBa")
    return im.tobytes("raw", "BGRa")


class Sprites:
    """Kisállat-csomagok (pets/<id>/pack.json + <irány>/<animáció>.webp, 1 sor, frames × 174×194 @2x).

    A pack.json: name, swatch, dirs, cell, pivot, hotspot, animations, paw (opcionális kép).
    Jelölők: dot.png (saját rajz), arrow (futásidőben a rendszer kurzorából), paw (a csomag paw.png-je)."""

    def __init__(self, assets_dir=None, pets_dir=None):
        assets_dir = assets_dir or config.ASSETS
        pets_dir = pets_dir or config.PETS
        self.assets_dir = assets_dir
        self.pets_dir = pets_dir
        self.markers = {}
        self.marker_meta = {}
        self._load_markers(assets_dir)

        self.pets = self._load_pets(pets_dir)
        self.pet_id = None
        self.frames_dir = ""
        self.dirs = []
        self.animations = {}
        self.cw, self.ch = 174, 194
        self.pivot = [87, 172]
        self.hotspots = {}
        self.paw_imgs = {}
        self._strips = OrderedDict()
        self._bytes = OrderedDict()
        self._marker_bytes = OrderedDict()
        self.k = None
        if self.pets:
            self.set_pet(self.pets[0]["id"])

    def _load_markers(self, assets_dir):
        for kind in ("paw", "dot"):
            pth = os.path.join(assets_dir, kind + ".png")
            if os.path.exists(pth):
                try:
                    with Image.open(pth) as im:
                        self.markers[kind] = im.convert("RGBa")
                except Exception:
                    pass
        arrow, arrow_hs = system_arrow()
        if arrow is not None:
            self.markers["arrow"] = arrow.convert("RGBa")
        else:
            pth = os.path.join(assets_dir, "arrow.png")
            if os.path.exists(pth):
                try:
                    with Image.open(pth) as im:
                        arrow = im.convert("RGBA")
                    self.markers["arrow"] = arrow.convert("RGBa")
                    arrow_hs = (0.0, 0.0)
                except Exception:
                    pass
        if "dot" not in self.markers:
            self.markers["dot"] = Image.new("RGBa", (1, 1), (0, 0, 0, 0))
        if "arrow" not in self.markers:
            fb_kind = "paw" if "paw" in self.markers else "dot"
            self.markers["arrow"] = self.markers[fb_kind]
            arrow_meta = {"size": 26.0 if fb_kind == "paw" else 12.0}
        else:
            # a nyíl fizikai pixelben (rendszerkurzor vagy assets/arrow.png) → ne szorozzuk a DPI-val
            arrow_meta = {"size": float(self.markers["arrow"].width),
                          "physical": True,
                          "hotspot": list(arrow_hs)}
        if "paw" not in self.markers:
            self.markers["paw"] = self.markers["dot"]
        self.marker_meta = {
            "paw": {"size": 26.0},
            "dot": {"size": 12.0},
            "arrow": arrow_meta,
        }

    @staticmethod
    def _load_pets(pets_dir):
        pets = []
        if os.path.isdir(pets_dir):
            for d in sorted(os.listdir(pets_dir)):
                pj = os.path.join(pets_dir, d, "pack.json")
                if os.path.isfile(pj):
                    try:
                        with open(pj, encoding="utf-8") as f:
                            meta = json.load(f)
                    except Exception:
                        continue
                    if "animations" in meta and "dirs" in meta and "cell" in meta:
                        meta["id"] = d
                        pets.append(meta)
            pets.sort(key=lambda m: (m.get("order", 999), m["id"]))
        return pets

    def pets_info(self):
        """[(id, név, swatch)] a panel/menü számára."""
        return [(p["id"], p.get("name", p["id"]), tuple(p.get("swatch") or (60, 60, 64)))
                for p in self.pets]

    def set_pet(self, pid):
        """Kisállat-csomag váltása: másik meta + csíkkészlet, a cache-ek ürülnek."""
        pm = next((p for p in self.pets if p["id"] == pid), None)
        if pm is None:
            pm = self.pets[0] if self.pets else None
        if pm is None or pm["id"] == self.pet_id:
            return
        self.pet_id = pm["id"]
        self.frames_dir = os.path.join(self.pets_dir, pm["id"])
        self.cw, self.ch = pm["cell"]
        self.pivot = pm.get("pivot", [self.cw // 2, self.ch - 14])
        self.hotspots = {k: tuple(v) for k, v in (pm.get("hotspot") or {}).items()}
        self.dirs = pm["dirs"]
        self.animations = pm["animations"]
        self._strips.clear()
        self._bytes.clear()
        self._marker_bytes.clear()          # a mancs a csomag színét követi
        self.paw_imgs = {}
        pw = os.path.join(self.frames_dir, pm.get("paw") or "paw.png")
        if os.path.isfile(pw):
            try:
                with Image.open(pw) as im:
                    self.paw_imgs[pm["id"]] = im.convert("RGBa")
            except Exception:
                pass

    def anim(self, name):
        return self.animations[name]

    def hotspot(self, d):
        """A horgony a cellában (2x): irányonként az első mancs talpa."""
        if isinstance(d, int):
            d = self.dirs[d]
        return self.hotspots.get(d, self.pivot)

    def set_scale(self, k):
        if k != self.k:
            self.k = k
            self._bytes.clear()
            self._marker_bytes.clear()

    def _strip(self, d, anim):
        key = (d, anim)
        im = self._strips.get(key)
        if im is None:
            pth = os.path.join(self.frames_dir, d, anim + ".webp")
            if not os.path.exists(pth):
                pth = os.path.join(self.frames_dir, d, anim + ".png")
            with Image.open(pth) as src:
                im = src.convert("RGBa")    # premultiplied: így a kivágás és az átméretezés is helyes
            self._strips[key] = im
            while len(self._strips) > STRIP_CACHE:
                self._strips.popitem(last=False)
        else:
            self._strips.move_to_end(key)
        return im

    def frame(self, d, anim, idx):
        """(w, h, premultiplied BGRA bytes) a megadott irányhoz és léptékhez."""
        if isinstance(d, int):
            d = self.dirs[d]
        key = (d, anim, idx)
        v = self._bytes.get(key)
        if v is None:
            strip = self._strip(d, anim)
            cw, ch = self.cw, self.ch
            w = max(1, int(round(cw * self.k / 2.0)))
            h = max(1, int(round(ch * self.k / 2.0)))
            im = strip.crop((idx * cw, 0, (idx + 1) * cw, ch)).resize((w, h), Image.LANCZOS)
            v = (w, h, premul_bgra(im))
            self._bytes[key] = v
            while len(self._bytes) > FRAME_CACHE:
                self._bytes.popitem(last=False)
        else:
            self._bytes.move_to_end(key)
        return v

    def marker_size(self, kind):
        """A jelölő alapmérete logikai (vagy physical=True esetén fizikai) px-ben."""
        mm = self.marker_meta.get(kind) or {}
        try:
            return float(mm["size"])
        except (KeyError, TypeError, ValueError):
            return float(self.markers[kind].width or MARKER_FALLBACK_SIZE)

    def marker_hotspot(self, kind):
        """A jelölő horgonya a képen belül, arányban (0..1). Paw/pont: középen; nyíl: a hegye."""
        mm = self.marker_meta.get(kind) or {}
        hs = mm.get("hotspot")
        if hs and len(hs) == 2:
            return float(hs[0]), float(hs[1])
        return 0.5, 0.5

    def marker_image(self, kind):
        """A jelölő képe: mancsnál a csomag sajátja (paw.png), különben paw/dot/arrow."""
        if kind == "paw" and self.pet_id in self.paw_imgs:
            return self.paw_imgs[self.pet_id]
        return self.markers[kind]

    def marker_px_size(self, kind, dpi, scale=1.0):
        """A jelölő képernyőn megjelenő mérete (w, h) pixelben.

        A mancs/pont mérete logikai px (a DPI-val szorozzuk); a rendszerkurzorból kimentett
        nyílkurzor már fizikai pixel (nem szorozzuk még egyszer), és megtartja a képarányát."""
        mm = self.marker_meta.get(kind) or {}
        iw, ih = self.marker_image(kind).size
        base = self.marker_size(kind)
        f = scale if mm.get("physical") else dpi * scale
        w = max(6, int(round(base * f)))
        h = max(6, int(round(w * ih / float(iw or 1))))
        return w, h

    def marker_frame(self, kind, size, alpha=1.0):
        """Jelölő (paw/dot/arrow) premultiplied BGRA-ban. A `size` pixel (int) vagy (w, h)."""
        a_q = max(0, min(16, int(round(alpha * 16))))
        if isinstance(size, (tuple, list)):
            mw, mh = max(1, int(size[0])), max(1, int(size[1]))
        else:
            mw = mh = max(1, int(size))
        key = (kind, self.pet_id if kind == "paw" else "", mw, mh, a_q)
        v = self._marker_bytes.get(key)
        if v is None:
            im = self.marker_image(kind).resize((mw, mh), Image.LANCZOS)
            if a_q < 16:
                f = a_q / 16.0
                lut = [int(p * f) for p in range(256)] * 4      # RGBa: sávonként 256 bejegyzés
                im = im.point(lut)
            v = (mw, mh, premul_bgra(im))
            self._marker_bytes[key] = v
            while len(self._marker_bytes) > MARKER_CACHE:
                self._marker_bytes.popitem(last=False)
        else:
            self._marker_bytes.move_to_end(key)
        return v


class Marker:
    """Kattintás-jelölő (pop-animáció és állandó rögzítés) időzítése."""

    def __init__(self, now):
        self.x = self.y = 0.0
        self.pop_t = -99.0

    def pop(self, now, x, y):
        self.x, self.y = float(x), float(y)
        self.pop_t = now

    def state(self, now, px, py, at_pointer):
        """(x, y, scale, alpha) vagy None, ha nem látszik."""
        if at_pointer:
            self.x, self.y = float(px), float(py)
            p = now - self.pop_t
            sc = 1.0 + (0.35 * (1.0 - min(1.0, p / 0.18)) if p < 0.18 else 0.0)
            return self.x, self.y, sc, 1.0
        p = now - self.pop_t
        if p < 0 or p > 0.5:
            return None
        sc = 0.7 + 0.45 * min(1.0, p / 0.14)
        a = 1.0 if p < 0.28 else 1.0 - (p - 0.28) / 0.22
        return self.x, self.y, sc, max(0.0, a)

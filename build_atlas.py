"""Kisállat-csomag (pet pack) építő: a kinyert 2x-es csíkokból (research/) csomagot csinál.

Bemenet:  research/dirs/<irány>/<animáció>.png        (fekete macska, 8 oszlop x 2 sor, 1356x380, 2x)
          research/dirs_orange/<irány>/<animáció>.png (vörös macska, ugyanaz a kiosztás)
          (a szürke a vörösből készül: szaturáció 0.12-re csökkentve)
Kimenet:  pets/<id>/pack.json            (név, swatch, cella, pivot, hotspot, animáció-metaadatok)
          pets/<id>/<irány>/<animáció>.webp (1 sor, frames x 174 x 194, 2x, veszteségmentes)
          pets/<id>/paw.png              (a csomag mancsjelölője a saját színében)
          assets/dot.png                 (pont jelölő – saját rajz)
          assets/arrow.png               (tartalék nyíl; az app futásidőben a rendszer kurzorából is kinyeri)
          assets/cat.ico                 (tálcaikon, az első csomagból)

Egy csomag (pet pack) bármi lehet, ami ezt a szerkezetet követi: pack.json + <irány>/<anim>.webp.
A `pets/` és a `research/dirs*` nincs a nyilvános repóban (nem terjeszthető készlet).

Iránysorrend (képernyő-irány, a mozgásvektor szöge szerint):
  0 right, 1 down_right, 2 down, 3 down_left, 4 left, 5 up_left, 6 up, 7 up_right
("down" = a néző felé, "up" = a nézőtől elfelé)
"""
import json
import os
from PIL import Image, ImageDraw, ImageEnhance

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "assets")          # jelölők, ikon
PETS = os.path.join(HERE, "pets")           # kisállat-csomagok

# (id, név, forrás-könyvtár a research/ alatt, swatch szín a panelhez, mancs színe)
PETS_DEF = [
    ("black",       "O Fekete macska", "dirs",        (28, 28, 30),    (24, 24, 26)),
    ("orig_orange", "O Vörös macska",  "dirs_orange", (238, 142, 53),  (238, 142, 53)),
    ("grey",        "O Szürke macska", "dirs_orange", (150, 150, 153), (150, 150, 153)),
]
GREY_SAT = 0.12                 # a szürke macska szaturációja (a vörösből)
DESAT = {"grey"}

DIRS = ["right", "down_right", "down", "down_left", "left", "up_left", "up", "up_right"]

# (fájlnév, frames, teljes időtartam ms, loop)
ANIMS = [
    ("loading",        16, 3200, False),
    ("idle",           16, 4000, True),
    ("walk",           16,  720, True),
    ("run",            12,  440, True),
    ("sit",            16, 4000, True),
    ("lie_down",       16, 2100, False),
    ("sleep",          16, 3600, True),
    ("wake_up",        16, 2800, False),
    ("left_paw",       16,  420, False),
    ("right_paw",      16,  420, False),
    ("both_paws",      16,  520, False),
    ("spin_and_fall",  16, 3600, False),
    ("purr_and_turn",  16, 2600, False),
    ("stretch",        16, 2800, False),
    ("meow",           16, 1800, False),
    ("roll",           16, 1200, False),
]

SRC_W, SRC_H = 1356, 380          # forrás csík (2x)
CELL_W, CELL_H = 170, 190         # forrás cella (169.5 -> 170)
PAD = 2                           # ráhagyás, hogy semmi ne vágódjon le
AST_W, AST_H = CELL_W + 2 * PAD, CELL_H + 2 * PAD   # 174 x 194 (2x)
PIVOT = [AST_W // 2, 172]         # álló talpvonal kicsit alatta (2x cellában)

# A horgony (hotspot) irányonként: az ELSŐ mancs talpa, nem a cella alsó közepe.
# A macska a fej/arc felőli mancsával éri el a mutatót, ezért a teste „hátrébb” áll.
FACING = {
    "right": (1.0, 0.0), "down_right": (0.7071, 0.7071), "down": (0.0, 1.0),
    "down_left": (-0.7071, 0.7071), "left": (-1.0, 0.0), "up_left": (-0.7071, -0.7071),
    "up": (0.0, -1.0), "up_right": (0.7071, -0.7071),
}


def idle_hotspots(pet_dir):
    """Irányonként az első mancs talpának közepe az idle csík első kockájából."""
    out = {}
    for d in DIRS:
        with Image.open(os.path.join(pet_dir, d, "idle.webp")) as im:
            cell = im.convert("RGBA").crop((0, 0, AST_W, AST_H))
        px = cell.getchannel("A").load()
        xs, ys = [], []
        for y in range(AST_H):
            for x in range(AST_W):
                if px[x, y] > 40:
                    xs.append(x)
                    ys.append(y)
        if not xs:
            out[d] = list(PIVOT)
            continue
        y0, y1 = min(ys), max(ys)
        band = max(6, int((y1 - y0) * 0.10))
        top = max(0, y1 - band)
        cols = [x for x in range(AST_W) if any(px[x, y] > 40 for y in range(top, y1 + 1))]
        clusters = []
        if cols:
            s = p = cols[0]
            for c in cols[1:]:
                if c - p > 3:
                    clusters.append((s, p))
                    s = c
                p = c
            clusters.append((s, p))
        if not clusters:
            out[d] = [int(round(PIVOT[0])), int(y1)]
            continue
        fx, fy = FACING[d]

        def _score(cl):
            # a klaszter saját (cx, cy) középpontja az alsó sávban — nem konstans y1
            x0, x1 = cl
            ys_c = [y for x in range(x0, x1 + 1) for y in range(top, y1 + 1) if px[x, y] > 40]
            cx = 0.5 * (x0 + x1)
            cy = (sum(ys_c) / float(len(ys_c))) if ys_c else float(y1)
            return cx * fx + cy * fy

        best = max(clusters, key=_score)
        out[d] = [int(round((best[0] + best[1]) / 2.0)), int(y1)]
    return out


def build_pet(pid, pname, srcname, swatch, paw_fill, order=0):
    """Egy kisállat-csomag felépítése a research/<srcname> csíkjából; visszaad: (pack, csíkszám)."""
    src_root = os.path.join(HERE, "research", srcname)
    pet_dir = os.path.join(PETS, pid)
    total = 0
    for d in DIRS:
        out_dir = os.path.join(pet_dir, d)
        os.makedirs(out_dir, exist_ok=True)
        for name, frames, dur, loop in ANIMS:
            with Image.open(os.path.join(src_root, d, name + ".png")) as im:
                src = im.convert("RGBA")
            assert src.size == (SRC_W, SRC_H), (pid, d, name, src.size)
            if pid in DESAT:
                src = ImageEnhance.Color(src).enhance(GREY_SAT)
            strip = Image.new("RGBA", (frames * AST_W, AST_H), (0, 0, 0, 0))
            for i in range(frames):
                sr, sc = divmod(i, 8)
                x0 = int(round(sc * 169.5)) - PAD
                y0 = sr * CELL_H - PAD
                strip.paste(src.crop((x0, y0, x0 + AST_W, y0 + AST_H)), (i * AST_W, 0))
            strip.save(os.path.join(out_dir, name + ".webp"), "WEBP", lossless=True, method=4)
            total += 1
    pack = {
        "name": pname,
        "order": order,
        "swatch": list(swatch),
        "dirs": DIRS,
        "cell": [AST_W, AST_H],
        "pivot": PIVOT,
        "hotspot": idle_hotspots(pet_dir),
        "animations": {name: {"frames": frames, "duration_ms": dur, "loop": loop}
                       for (name, frames, dur, loop) in ANIMS},
        "paw": "paw.png",
    }
    with open(os.path.join(pet_dir, "pack.json"), "w", encoding="utf-8") as f:
        json.dump(pack, f, indent=1, ensure_ascii=False)
    build_paw(os.path.join(pet_dir, "paw.png"), paw_fill)
    return pack, total


def build_paw(path, fill=(24, 24, 26)):
    """Mancslenyomat-jelölő: adott színű sziluett fehér matricás körvonallal (2x, 96x96)."""
    S = 96
    ss = 4
    big = Image.new("RGBA", (S * ss, S * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    cx, cy = S * ss / 2, S * ss / 2
    shapes = [
        (cx, cy + 16 * ss, 26 * ss, 20 * ss),
        (cx - 24 * ss, cy - 10 * ss, 10 * ss, 13 * ss),
        (cx - 8 * ss, cy - 24 * ss, 10 * ss, 14 * ss),
        (cx + 9 * ss, cy - 24 * ss, 10 * ss, 14 * ss),
        (cx + 25 * ss, cy - 9 * ss, 10 * ss, 13 * ss),
    ]
    outline = 7 * ss
    white = (255, 255, 255, 255)
    for (x, y, rx, ry) in shapes:       # a körvonal: a formák körülvastagítva, fehéren
        d.ellipse([x - rx - outline, y - ry - outline, x + rx + outline, y + ry + outline], fill=white)
    for (x, y, rx, ry) in shapes:       # a sziluett a tetejére
        d.ellipse([x - rx, y - ry, x + rx, y + ry], fill=tuple(fill) + (255,))
    big.resize((S, S), Image.LANCZOS).save(path)


def build_dot():
    """Pont-jelölő: fekete kör fehér gyűrűvel (2x, 32x32)."""
    S = 32
    ss = 8
    big = Image.new("RGBA", (S * ss, S * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    c = S * ss / 2.0
    r_out = c - 1 * ss
    d.ellipse([c - r_out, c - r_out, c + r_out, c + r_out], fill=(255, 255, 255, 255))
    r_in = r_out - 3.2 * ss
    d.ellipse([c - r_in, c - r_in, c + r_in, c + r_in], fill=(24, 24, 26, 255))
    big.resize((S, S), Image.LANCZOS).save(os.path.join(OUT, "dot.png"))


def _drawn_arrow(S=32):
    """Egyszerű rajzolt nyíl (végső tartalék, ha a rendszer kurzora nem kinyerhető)."""
    ss = 4
    pts = [(0, 0), (0, 22), (5.5, 17), (9.5, 26.5), (13, 25), (9, 15.5), (16, 15.5)]
    big = Image.new("RGBA", (S * ss, S * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    P = [(x * S / 32.0 * ss, y * S / 32.0 * ss) for x, y in pts]
    d.line(P + [P[0]], fill=(20, 20, 22, 255), width=int(1.6 * ss), joint="curve")
    d.polygon(P, fill=(255, 255, 255, 255))
    return big.resize((S, S), Image.LANCZOS)


def build_arrow():
    """Tartalék nyílkurzor-jelölő (assets/arrow.png): a rendszer nyila (app.system_arrow), vagy rajzolt nyíl.

    Az app futásidőben ugyanezt a rendszerkurzort kéri le; ez a fájl csak akkor kell, ha
    az nem sikerül (pl. a kurzor épp rejtett) — a kimentő kód ezért nincs kétszer leírva."""
    im = None
    try:
        import sys
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        import app
        im, _hs = app.system_arrow()
    except Exception:
        im = None
    if im is None:
        im = _drawn_arrow()
    im.save(os.path.join(OUT, "arrow.png"))


def build_icon(pet_id=None):
    """Tálcaikon: az idle (balra néző) első frame-jéből."""
    pid = pet_id or PETS_DEF[0][0]
    with Image.open(os.path.join(PETS, pid, "left", "idle.webp")) as im:
        strip = im.convert("RGBA")
    cell = strip.crop((0, 0, AST_W, AST_H))
    bbox = cell.getbbox()
    if bbox:
        cell = cell.crop(bbox)
    side = max(cell.size)
    sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    sq.paste(cell, ((side - cell.width) // 2, (side - cell.height) // 2))
    sq.resize((64, 64), Image.LANCZOS).save(os.path.join(OUT, "cat.ico"),
                                            sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])


def build_all():
    os.makedirs(OUT, exist_ok=True)
    total = 0
    for idx, (pid, pname, srcname, swatch, paw_fill) in enumerate(PETS_DEF):
        pack, n = build_pet(pid, pname, srcname, swatch, paw_fill, 10 + idx)
        total += n
        print("  pets/%s: %s (%d anim × %d irány)" % (pid, pname, len(pack["animations"]), len(pack["dirs"])))
    build_dot()
    build_arrow()
    build_icon(PETS_DEF[0][0])
    size = sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(PETS) for f in fs)
    print("csomagok:", [p[0] for p in PETS_DEF], "| csíkok:", total, "| pets/ összméret: %.1f MB" % (size / 1048576))


if __name__ == "__main__":
    build_all()

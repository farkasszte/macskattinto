# -*- coding: utf-8 -*-
"""Viselkedés-teszt: rest időzítés, görgetés (roll), húzás (stretch), hosszú nyomás, loading."""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

sp = app.Sprites(app.ASSETS)
sp.set_scale(1.5)
HZ = 60.0
DT = 1.0 / HZ


class H:
    def __init__(self, x=800.0, y=500.0):
        self.t = 0.0
        self.px, self.py = x, y
        self.events = []
        self.marker = app.Marker(0.0)
        self.b = app.Brain(sp, 0.0, x, y, x, y)
        self.b.s = 0.75
        self.frames = []
        self.states = []
        self.anims = []

    def tick(self, n=1, px=None, py=None):
        for _ in range(n):
            self.t += DT
            if px is not None:
                self.px, self.py = px, py
            evs, self.events = list(self.events), []
            self.b.tick(self.t, DT, self.px, self.py, evs, self.marker.pop)
            self.frames.append(self.b.anim_index(self.t))
            self.states.append(self.b.state)
            self.anims.append(self.b.anim)

    def ev(self, *e):
        self.events.append(e)


# ---- 1) rest időzítés
h = H()
h.tick(int(8 * HZ))
seq = []
for i, s in enumerate(h.states):
    if not seq or seq[-1][1] != s:
        seq.append((round(i * DT, 2), s))
print("rest sorrend:", seq[:6])
sit_t = next(t for t, s in seq if s == "sit")
lie_t = next(t for t, s in seq if s == "lie")
slp_t = next(t for t, s in seq if s == "sleep")
print(f"  sit {sit_t:.2f}s  lie {lie_t:.2f}s  sleep {slp_t:.2f}s")
assert abs(sit_t - 1.0) < 0.05 and abs(lie_t - 2.2) < 0.06 and abs(slp_t - 4.35) < 0.1

# ---- 2) görgetés: egy notka felfelé
for direction, delta in ((1, 120), (-1, -120)):
    h = H()
    h.tick(10)
    h.ev("wheel", delta)
    h.tick(2)
    assert h.b.state == "roll" and h.b.anim == "roll", (h.b.state, h.b.anim)
    fr = []
    while h.b.state == "roll" and h.t < 6.0:
        h.tick(1)
        fr.append(h.b.anim_index(h.t))
    dur = h.t - 10 * DT
    flips = h.b.roll_t
    print(f"wheel {delta:+d}: roll {dur:.2f}s, {flips:.2f} fordulat, kocka-sor: {fr[:10]}...")
    assert h.b.state == "idle" and (abs(flips - direction) < 1e-9 or abs(flips) > 0.9), flips
    assert len(set(fr)) > 8, "nem pörgött a kocka"

# ---- 2b) folyamatos görgetés: nem áll vissza a 0. kockára minden eseménynél
h = H()
h.tick(10)
seen = []
for i in range(60):
    if i % 3 == 0:
        h.ev("wheel", 120)
    h.tick(1)
    seen.append(h.b.anim_index(h.t))
print("folyamatos görgetés 1 s: állapot", h.b.state, "roll_t %.2f" % h.b.roll_t,
      "különböző kocka:", len(set(seen)))
assert h.b.state == "roll" and h.b.roll_t > 1.5
h.tick(int(2 * HZ))
print("  scroll után:", h.b.state, "roll_t %.2f" % h.b.roll_t)
assert h.b.state in ("idle", "sit")
assert abs(h.b.roll_t - round(h.b.roll_t)) < 0.1, h.b.roll_t

# ---- 3) húzás -> stretch (a macska a kurzorhoz ragad, nyújtózik), engedésre vissza
h = H()
h.tick(10)
h.ev("down", 1, h.px, h.py)
h.tick(3)
assert h.b.state == "idle" and h.b.anim == "idle", h.b.state     # lenyomva még nincs paw
h.tick(1, h.px + 40, h.py + 10)                                  # elmozdul > slop = húzás
h.tick(2)
print("húzás:", h.b.state, h.b.anim, "loop:", h.b.anim_loop, "ragad x==px:", abs(h.b.x - h.px) < 1e-6)
assert h.b.state == "stretch" and h.b.anim == "stretch" and h.b.anim_loop
assert abs(h.b.x - h.px) < 1e-6 and abs(h.b.y - h.py) < 1e-6
frames = set()
for i in range(120):                                             # 2 s húzás, a kurzor megy
    h.tick(1, h.px + 3, h.py + 1)
    frames.add(h.b.anim_index(h.t))
    assert h.b.state == "stretch" and abs(h.b.x - h.px) < 1e-6, (h.b.state, h.b.x, h.px)
print("  húzás 2 s: a macska a kurzorral megy (x=%.0f), különböző kocka: %d" % (h.b.x, len(frames)))
assert len(frames) >= 10, len(frames)
h.ev("up", 1)
h.tick(2)
print("engedés után:", h.b.state, h.b.anim)
assert h.b.state in ("idle", "walk")

# ---- 4) hosszú nyomás (mozgás nélkül) = pacsi a 0.48 s után
h = H()
h.tick(10)
h.ev("down", 1, h.px, h.py)
h.tick(int(0.5 * HZ))
print("hosszú nyomás 0.5 s-nál:", h.b.state, h.b.anim)
assert h.b.state == "swat" and h.b.anim == "left_paw"
h.tick(int(0.6 * HZ))
h.ev("up", 1)
h.tick(3)
assert h.b.anim == "left_paw" or h.b.state in ("swat", "idle"), h.b.state
print("  elengedés után:", h.b.state, h.b.anim)

# ---- 5) loading animáció
h = H()
h.b.start_loading(0.0)
h.tick(30)
print("loading 0.5 s-nál:", h.b.state, h.b.anim)
assert h.b.state == "loading" and h.b.anim == "loading"
h.tick(1, h.px + 5, h.py)      # egérmozdulat
h.tick(int(0.2 * HZ))
print("mozdulatra:", h.b.state)
assert h.b.state == "idle"
h = H()
h.b.start_loading(0.0)
h.tick(int(3.4 * HZ))
print("loading letelik (3.2 s) ->", h.b.state)
assert h.b.state in ("idle", "sit"), h.b.state

print("ALL OK")

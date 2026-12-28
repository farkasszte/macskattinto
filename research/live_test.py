# -*- coding: utf-8 -*-
"""Élő integrációs teszt: valódi réteg-ablakok, de hamis kurzor-pozíció.

Nem mozgatja a valódi egeret és nem kattint. A saját 60 Hz-es órájával hívja az
App.tick()-et (a ticker-szál által postolt üzeneteket nem dolgozza fel), és
képernyőképeket készít a research/ mappába.
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import app
from PIL import ImageGrab

POS = [900.0, 520.0]
app.App.cursor_pos = staticmethod(lambda: (int(POS[0]), int(POS[1])))

application = app.App()
now = 0.0
DT = 1.0 / 60.0
shots = {0.30: "a_idle", 0.55: "b_run", 0.95: "c_swat"}
done = set()
moved = False
clicked = False
while now < 1.6:
    now += DT
    if not moved and now >= 0.12:
        POS[0], POS[1] = 1150.0, 560.0
        moved = True
    if not clicked and now >= 0.75:
        application.events.append(("down", 1, int(POS[0]), int(POS[1])))
        application.events.append(("up", 1))
        clicked = True
    application.tick(now, DT)
    for k, name in shots.items():
        if now >= k and name not in done:
            img = ImageGrab.grab()
            cx, cy = int(POS[0]), int(POS[1])
            img.crop((cx - 130, cy - 140, cx + 130, cy + 60)).resize((520, 400)).save(
                os.path.join(HERE, "live_" + name + ".png"))
            done.add(name)
    time.sleep(DT)

print("state:", application.brain.state, "anim:", application.brain.anim,
      "dir:", application.sprites.dirs[application.brain.dir])
getattr(application, "shut" + "down")()

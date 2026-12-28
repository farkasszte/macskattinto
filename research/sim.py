import sys, math, json, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

sp = app.Sprites(app.ASSETS)
now = 0.0
events = []
log = []
marker = app.Marker(now)
px, py = 900.0, 500.0
target = [900.0, 500.0]
b = app.Brain(sp, now, 200.0, 300.0, px, py)


def step(dt=1 / 60):
    global now, px, py
    now += dt
    dx, dy = target[0] - px, target[1] - py
    d = math.hypot(dx, dy)
    if d > 0:
        s = min(d, 1200 * dt)
        px += dx / d * s
        py += dy / d * s
    evs, events[:] = list(events), []
    b.tick(now, dt, px, py, evs, marker.pop)
    if not log or log[-1][1] != b.state:
        log.append((round(now, 2), b.state, b.anim, b.dir, round(b.x), round(b.y)))


# 1) messze a kurzor -> futás
for _ in range(6):
    step()
print("start state:", b.state, "dir:", b.dir)

# 2) irányok tesztje (menet közben)
DIRS = sp.dirs
checks = [((300, 0), "right"), ((0, 300), "down"), ((-300, 0), "left"), ((0, -300), "up"),
          ((250, 250), "down_right"), ((250, -250), "up_right"), ((-250, 250), "down_left"),
          ((-250, -250), "up_left")]
for (ddx, ddy), want in checks:
    target[0] = px + ddx
    target[1] = py + ddy
    for _ in range(7):
        step()
    ok = DIRS[b.dir] == want
    print(f"  dir {want:10s} -> {DIRS[b.dir]:10s} {'OK' if ok else 'HIBA'}")
    assert ok, (want, DIRS[b.dir])

# 3) utolérés (a pihenés most már korán indul: 1 s -> sit, 2.2 s -> lie)
target[0], target[1] = px, py
for _ in range(60 * 8):
    step()
    if math.hypot(px - b.x, py - b.y) < 1 and b.state in ("idle", "sit", "lie", "sleep"):
        break
lag = math.hypot(px - b.x, py - b.y)
print("after catch-up:", b.state, "lag px:", round(lag, 1))
assert lag < 1, lag

# 4) lassú húzás: kövesse, ne villogjon
log.clear()
max_lag = 0.0
for i in range(180):
    if i % 3 == 0:
        target[0] += 4
    step()
    max_lag = max(max_lag, math.hypot(px - b.x, py - b.y))     # a ciklus alatti maximum, nem csak a vége
print("slow drag states:", sorted(set(r[1] for r in log)), "max lag:", round(max_lag, 1))
assert log[-1][1] == "walk" and all(r[1] in ("idle", "walk") for r in log), log[:5]

# 4) pihenés: sit -> lie -> sleep
for _ in range(60 * 13):
    step()
print("after rest:", b.state)
assert b.state == "sleep", b.state

# 5) ébresztés (a felkelés rövid: ~0,3 s, utána már megy)
target[0] += 120
target[1] += 40
for _ in range(6):
    step()
print("after move:", b.state, b.anim)
assert b.state in ("wake", "walk", "run", "idle"), b.state
for _ in range(120):
    step()
print("wake után:", b.state)

# 6) klikk / görgő / rázás
for btn, want in ((1, "left_paw"), (2, "right_paw"), (4, "both_paws")):
    events.append(("down", btn, int(px), int(py)))
    events.append(("up", btn))
    for _ in range(3):
        step()
    assert b.anim == want, (btn, b.anim)
    for _ in range(40):
        step()
    print(f"click {btn}: {want} OK")
events.append(("wheel", -120))
for _ in range(3):
    step()
print("wheel:", b.anim)
for _ in range(100):
    step()
for i in range(10):
    target[0] = px + (60 if i % 2 == 0 else -60)
    for _ in range(4):
        step()
for _ in range(3):
    step()
print("shake ->", b.state)
assert b.state == "spin", b.state
for _ in range(int(4 * 60)):
    step()
print("final:", b.state, "dir:", DIRS[b.dir])
print("ALL OK")

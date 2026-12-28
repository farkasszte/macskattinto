# -*- coding: utf-8 -*-
"""A macska viselkedés-állapotgépe (követés, kattintás, húzás, görgetés, rázás, pihenés)."""
import math
from collections import deque
from dataclasses import dataclass

# Követés: rugalmas (sebesség = távolság * gain, clamp), a macska gyorsan utoléri.
FOLLOW_GAIN = 24.0
SPEED_MIN = 460.0
SPEED_MAX = 2900.0
RUN_SPEED = 820.0         # e sebesség felett futó animáció
RUN_BACK = 490.0          # futásból vissza sétára (hiszterézis, ~0.6×RUN_SPEED)
# Lépés a 174×194-es 2x cella pixelében (a képernyőn 1 cell px = k/2 px):
WALK_STRIDE = 47.4        # cell px / ciklus (a walk-csík mellső talpának talppályájából)
RUN_STRIDE = 118.5        # cell px / ciklus (a demó stride-aránya: 100/40 × walk)
GAIT_FPS_CAP = 40.0       # a walk/run animáció legfeljebb ennyi képkocka/mp-vel gyorsulhat
SIT_AFTER = 1.0           # s: ennyi nyugalom után leül
LIE_AFTER = 2.2           # s: ennyi után lefekszik, majd alszik
WAKE_MOVE = 22.0
WAKE_TIME = 0.3           # s: ennyi ideig tartson a felkelés (a 2,8 s-es klip felgyorsítva)
CLICK_LONG = 0.48         # s: ennyi nyomvatartás után már kattintás
DRAG_SLOP = 10.0          # px: ennél nagyobb mozgás nyomva tartva = húzás (stretch)
STRETCH_SPEED = 2.5       # a 2,8 s-os stretch klip gyorsítva (~1,1 s/ciklus)
# Görgetés -> gurulás (roll): a fordulat sebességét a scroll tempója hajtja.
ROLL_QUIET = 0.16         # s: a görgetés után még ennyi ideig aktív
ROLL_RATE0, ROLL_RATE1 = 1.15, 3.0    # fordulat/s
ROLL_PX0, ROLL_PX1 = 250.0, 4500.0    # scroll px/s, amire a ráta rááll
ROLL_FINISH = 3.3         # fordulat/s: a záró fordulat max sebessége
ROLL_SUM_MIN = 0.6        # ennyi fordulat után áll meg az utolsó egész fordulatnál
WHEEL_CLAMP = 600.0       # egy wheel esemény max. ekkora delta
DIR_TURN_RAD = math.radians(30.0)   # ennyi eltérésnél vált irányt (hiszterézis)
SHAKE_FLIPS = 3
SHAKE_WINDOW = 0.55
SHAKE_MIN_TRAVEL = 130.0
SPIN_COOLDOWN = 4.0
SPIN_SPEED = 2.5          # a 3,6 s-os spin_and_fall gyorsítva (~1,44 s)
CIRCLE_WINDOW = 1.25      # s: körözés-ablak a macska körül
CIRCLE_MIN_ANGLE = 1.85 * 2.0 * math.pi   # majdnem 2 teljes kör → szédülés
CIRCLE_MIN_R = 22.0
CIRCLE_MAX_R = 260.0
PET_DIST = 58.0           # px: simogatás távolsága a macska középpontjától
PET_WINDOW = 0.75         # s: simogatás időablaka
PET_MIN_TRAVEL = 28.0
PET_MAX_TRAVEL = 190.0
PET_COOLDOWN = 6.0
SLEEP_MEOW_AFTER = 12.0   # s: ennyi alvás után ébredéskor nyávog egyet
MEOW_COOLDOWN = 20.0

SWAT_ANIMS = {1: "left_paw", 2: "right_paw", 4: "both_paws"}


def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


@dataclass
class Press:
    """Egy lenyomva tartott egérgomb állapota (kattintás vs. húzás megkülönböztetéséhez)."""
    btn: int
    x0: float
    y0: float
    t0: float
    dragged: bool = False
    swatted: bool = False


class Brain:
    def __init__(self, sprites, now, x, y, px, py):
        self.sprites = sprites
        self.s = 0.5            # képernyő-px / cell-px (= k/2; az App állítja)
        self.gait_phase = 0.0   # walk/run lépés-fázis (float képkocka-számláló, a megtett útból)
        self.x, self.y = float(x), float(y)
        self.dir = 4            # 0..7: right, down_right, down, down_left, left, up_left, up, up_right
        self.svx = -1.0         # simított mozgásirány (egységvektor)
        self.svy = 0.0
        self.state = "idle"
        self.anim = None
        self.anim_t0 = now
        self.anim_dur = 1.0
        self.anim_frames = 1
        self.anim_loop = True
        self.last_activity = now
        self.idle_ref = (px, py)
        self.last_px, self.last_py = px, py
        self.pdx, self.pdy = 0.0, 0.0
        self.ptr_until = now
        self.ptr_ref = (now, float(px), float(py))
        self.path = deque()
        self.circle_pts = deque()
        self.last_spin = -99.0
        self.last_purr = -99.0
        self.last_meow = -99.0
        self.sleep_t0 = None
        self._pending_wake_meow = False
        self.drag_mode = "stretch"   # "stretch" (nyújtózkodás) vagy "sit" (üljön és várjon)
        self.reduce_motion = False   # True: nincs spin/roll/purr (nyugodtabb munkamód)
        self.press_on_text = False   # True: szövegkurzorról indult húzás → maradjon ülve
        self.next_press_on_text = False
        self.press = None        # Press | None
        self.button_down = 0     # lenyomott gombok bitmask (1=bal, 2=jobb, 4=közép)
        self.scroll_d = 0.0      # az aktuális tick wheel-deltája
        self.scroll_rate = 0.0   # simított scroll tempó (px/s)
        self.roll_dir = 1        # +1/-1: a görgetés iránya = a fordulat iránya
        self.roll_until = -1.0   # eddig aktív a görgetés
        self.roll_t = 0.0        # fordulatokban (1.0 = egy teljes fordulat)
        self.roll_v = 0.0        # fordulat/s
        self.roll_sum = 0.0
        self.play("idle", now)

    def start_loading(self, now):
        """Induláskori „loading” (gyúrás) animáció; az első egérmozdulat megszakítja."""
        self.state = "loading"
        self.play("loading", now)
        self.last_activity = now

    # -- animáció
    def play(self, name, now, speed=1.0):
        a = self.sprites.anim(name)
        if name != "sleep":
            self.sleep_t0 = None
        self.anim = name
        self.anim_t0 = now
        self.anim_dur = (a["duration_ms"] / 1000.0) / speed
        self.anim_frames = a["frames"]
        self.anim_loop = a["loop"]

    def anim_index(self, now):
        if self.anim in ("walk", "run"):
            # lépés-ütem: a fázis a megtett útból jön (képkocka-számláló, ≤1/tick)
            return int(self.gait_phase) % max(1, self.anim_frames)
        if self.anim == "roll":
            # görgetés: a fordulat fázisa (negatívra is pozitív %)
            fr = max(1, self.anim_frames)
            return int((self.roll_t % 1.0) * fr + 1e-6) % fr
        p = (now - self.anim_t0) / self.anim_dur
        if self.anim_loop:
            p %= 1.0
        else:
            p = min(p, 0.999999)
        # +1e-6: a tick-határra eső képkockaváltás ne csússzon át a következő tickre
        return min(self.anim_frames - 1, max(0, int(p * self.anim_frames + 1e-6)))

    def anim_done(self, now):
        return (not self.anim_loop) and (now - self.anim_t0) >= self.anim_dur - 1e-9

    def _wake(self, now):
        """Felkelés alvásból/lefekvésből: a klip a WAKE_TIME alatt lejátszva (pár tized mp)."""
        if (self.sleep_t0 is not None and now - self.sleep_t0 >= SLEEP_MEOW_AFTER
                and now - self.last_meow >= MEOW_COOLDOWN and self._has_anim("meow")):
            self._pending_wake_meow = True
        self.sleep_t0 = None
        dur = self.sprites.anim("wake_up")["duration_ms"] / 1000.0
        self.state = "wake"
        self.play("wake_up", now, speed=max(1.0, dur / WAKE_TIME))

    def set_idle(self, now, px, py):
        self.state = "idle"
        self.sleep_t0 = None
        self.play("idle", now)
        self.last_activity = now
        self.idle_ref = (px, py)

    def _update_dir(self, ux, uy, dt):
        """Mozgásirányból 8 irányú nézet; simítás + hiszterézis, hogy ne villogjon."""
        a = 1.0 - math.exp(-dt / 0.045)
        self.svx += (ux - self.svx) * a
        self.svy += (uy - self.svy) * a
        if abs(self.svx) + abs(self.svy) < 1e-3:
            return
        ang = math.atan2(self.svy, self.svx)
        step = math.pi / 4.0
        diff = (ang - self.dir * step + math.pi) % (2 * math.pi) - math.pi
        if abs(diff) > DIR_TURN_RAD:
            self.dir = int(round(ang / step)) % 8

    # -- mozgásfigyelés / rázás
    def track_motion(self, now, px, py):
        ddx, ddy = px - self.last_px, py - self.last_py
        moved = math.hypot(ddx, ddy)
        self.last_px, self.last_py = px, py
        self.pdx, self.pdy = ddx, ddy
        if moved > 1.5:
            self.path.append((now, px, py))
        # ptr_active: 0,12 s-os ablakban nézzük a kurzor elmozdulását (1,2 px felett = mozog)
        rt, rx, ry = self.ptr_ref
        if now - rt >= 0.12:
            if math.hypot(px - rx, py - ry) > 1.2:
                self.ptr_until = now + 0.12
            self.ptr_ref = (now, px, py)
        while self.path and now - self.path[0][0] > SHAKE_WINDOW:
            self.path.popleft()
        if moved > 1.5:
            self.circle_pts.append((now, px, py))
        while self.circle_pts and now - self.circle_pts[0][0] > CIRCLE_WINDOW:
            self.circle_pts.popleft()
        return moved

    def _has_anim(self, name):
        return name in getattr(self.sprites, "animations", {})

    def trigger_meow(self, now):
        """Nyávogás animáció indítása (ha a csomag tartalmazza)."""
        if not self._has_anim("meow"):
            return False
        self.state = "meow"
        self.play("meow", now)
        self.last_meow = now
        self.last_activity = now
        return True

    def try_pet(self, now, px, py):
        """Lassú, gyengéd oda-vissza mozgatás a macskán → dorombolás (purr_and_turn)."""
        if self.reduce_motion:
            return False
        if self.state not in ("idle", "sit") or not self._has_anim("purr_and_turn"):
            return False
        if now - self.last_purr < PET_COOLDOWN:
            return False
        if math.hypot(px - self.x, py - self.y) > PET_DIST:
            return False
        pts = [(t, x, y) for (t, x, y) in self.circle_pts if now - t <= PET_WINDOW]
        if len(pts) < 4:
            return False
        flips = 0
        travel = 0.0
        sx = 0
        for i in range(1, len(pts)):
            dx = pts[i][1] - pts[i - 1][1]
            dy = pts[i][2] - pts[i - 1][2]
            travel += math.hypot(dx, dy)
            if abs(dx) >= 3.0:
                s = 1 if dx > 0 else -1
                if sx and s != sx:
                    flips += 1
                sx = s
        if flips >= 2 and PET_MIN_TRAVEL <= travel <= PET_MAX_TRAVEL:
            self.last_purr = now
            self.state = "purr"
            self.play("purr_and_turn", now)
            self.circle_pts.clear()
            self.last_activity = now
            return True
        return False

    def try_circle(self, now):
        """Közel 2 teljes kör a macska körül → megszédülés (spin_and_fall)."""
        if self.reduce_motion:
            return False
        if self.state not in ("idle", "walk", "run", "sit", "sleep"):
            return False
        if now - self.last_spin < SPIN_COOLDOWN:
            return False
        pts = self.circle_pts
        if len(pts) < 10:
            return False
        # A pálya súlypontja körül mérünk (nem a mozgó self.x/self.y körül), hogy követés
        # közben is felismerje a körözést — elég, ha a macska a kör közelében van.
        cx = sum(x for _t, x, _y in pts) / float(len(pts))
        cy = sum(y for _t, _x, y in pts) / float(len(pts))
        if math.hypot(self.x - cx, self.y - cy) > 140.0:
            return False
        ang_sum = 0.0
        prev = None
        for _t, x, y in pts:
            vx, vy = x - cx, y - cy
            r = math.hypot(vx, vy)
            if r < CIRCLE_MIN_R or r > CIRCLE_MAX_R:
                prev = None
                continue
            if prev is not None:
                px0, py0 = prev
                cross = px0 * vy - py0 * vx
                dot = px0 * vx + py0 * vy
                ang_sum += math.atan2(cross, dot)
            prev = (vx, vy)
        if abs(ang_sum) >= CIRCLE_MIN_ANGLE:
            self.last_spin = now
            self.sleep_t0 = None
            self.state = "spin"
            self.play("spin_and_fall", now, speed=SPIN_SPEED)
            self.path.clear()
            self.circle_pts.clear()
            return True
        return False

    def try_shake(self, now, px, py):
        if self.reduce_motion:
            return False
        if self.state not in ("idle", "walk", "run", "sit", "sleep"):
            return False
        if now - self.last_spin < SPIN_COOLDOWN:
            return False
        pts = self.path
        if len(pts) < 5:
            return False
        flips_x = flips_y = 0
        travel = tx = ty = 0.0
        sx = sy = 0
        for i in range(1, len(pts)):
            dx = pts[i][1] - pts[i - 1][1]
            dy = pts[i][2] - pts[i - 1][2]
            travel += abs(dx) + abs(dy)
            tx += abs(dx)
            ty += abs(dy)
            if abs(dx) >= 4.0:              # vízszintes irányváltások
                s = 1 if dx > 0 else -1
                if sx and s != sx:
                    flips_x += 1
                sx = s
            if abs(dy) >= 4.0:              # függőleges irányváltások (pl. föl-le rázás)
                s = 1 if dy > 0 else -1
                if sy and s != sy:
                    flips_y += 1
                sy = s
        # rázás = oda-vissza egy tengely mentén (a másikon legfeljebb feleannyi mozgás)
        shake = ((flips_x >= SHAKE_FLIPS and ty <= 0.5 * tx)
                 or (flips_y >= SHAKE_FLIPS and tx <= 0.5 * ty))
        if shake and travel >= SHAKE_MIN_TRAVEL:
            self.last_spin = now
            self.sleep_t0 = None
            self.state = "spin"
            self.play("spin_and_fall", now, speed=SPIN_SPEED)
            self.path.clear()
            return True
        return False

    # -- események
    def _swat(self, now, btn):
        self.state = "swat"
        self.play(SWAT_ANIMS.get(btn, "left_paw"), now)
        self.last_activity = now

    def handle_event(self, now, ev, marker_pop):
        kind = ev[0]
        if kind == "down":
            _, btn, ex, ey = ev
            marker_pop(now, ex, ey)
            self.last_activity = now
            self.button_down |= btn
            if self.press is None:          # egy nyomvatartás alatt a 2. gomb ne írja felül
                self.press = Press(btn, float(ex), float(ey), now)
                self.press_on_text = bool(self.next_press_on_text)
        elif kind == "up":
            _, btn = ev
            self.button_down &= ~btn
            p = self.press
            if p is not None and (p.btn & btn):
                self.press = None
                self.press_on_text = False
                # rövid kattintás (mozgás nélkül) = mancsütés; húzásnál nincs paw
                if (not p.dragged) and (not p.swatted) and (now - p.t0) < CLICK_LONG \
                        and self.state not in ("spin", "roll"):
                    self._swat(now, p.btn)
        elif kind == "wheel":
            if self.reduce_motion or self.state in ("spin", "stretch", "drag_sit"):
                return
            d = max(-WHEEL_CLAMP, min(WHEEL_CLAMP, float(ev[1])))
            if d:
                self.scroll_d += d
                self.roll_dir = 1 if d > 0 else -1
                self.roll_until = max(self.roll_until, now + ROLL_QUIET)
                self.last_activity = now

    # -- tick al-lépések
    def _update_press(self, now, px, py):
        p = self.press
        if p is None or p.dragged:
            return
        if math.hypot(px - p.x0, py - p.y0) > DRAG_SLOP:
            # húzás: a stretch-be lépést a _step_stretch intézi
            p.dragged = True
        elif (not p.swatted) and now - p.t0 >= CLICK_LONG:
            p.swatted = True
            if self.state not in ("spin", "roll", "stretch"):
                self._swat(now, p.btn)      # hosszú nyomás = pacsi, még elengedés előtt

    def _step_roll(self, now, dt, px, py):
        """Görgetés-állapot léptetése. Visszatér True-val, ha ez a tick lezárult."""
        if dt > 0:
            target = abs(self.scroll_d) / dt
            self.scroll_rate += (target - self.scroll_rate) * (1.0 - math.exp(-dt / 0.14))
        self.scroll_d = 0.0
        scrolling = now < self.roll_until
        if scrolling and self.state not in ("roll", "spin"):
            self.state = "roll"
            self.sleep_t0 = None
            want_d = "up" if self.roll_dir > 0 else "down"
            if want_d in self.sprites.dirs:
                self.dir = self.sprites.dirs.index(want_d)
            elif "down" in self.sprites.dirs:
                self.dir = self.sprites.dirs.index("down")
            self.play("roll", now)
            self.roll_t = 0.0
            self.roll_v = 0.0
            self.roll_sum = 0.0
        if self.state != "roll":
            return False
        if scrolling:
            want_d = "up" if self.roll_dir > 0 else "down"
            if want_d in self.sprites.dirs:
                self.dir = self.sprites.dirs.index(want_d)
        if (not scrolling) and abs(self.roll_v) < 1e-6:
            # a görgetés véget ért, mielőtt a fordulat elindult volna → ne ragadjon roll-ban
            self.set_idle(now, px, py)
            return True
        if (not scrolling) and self.press is not None and self.press.dragged:
            # húzás indult: a görgetés vége, a következő tickben jön a stretch
            self.roll_v = 0.0
            self.set_idle(now, px, py)
            return True
        if scrolling:
            k = smoothstep(ROLL_PX0, ROLL_PX1, self.scroll_rate)
            tv = self.roll_dir * (ROLL_RATE0 + (ROLL_RATE1 - ROLL_RATE0) * k)
        else:
            tv = (1.0 if self.roll_v >= 0 else -1.0) * min(abs(self.roll_v), ROLL_FINISH)
        self.roll_v += (tv - self.roll_v) * (1.0 - math.exp(-dt / 0.07))
        f0 = math.floor(self.roll_t)
        self.roll_t += self.roll_v * dt
        self.roll_sum += abs(self.roll_v) * dt
        # scroll után a következő egész fordulatnál (talpra állva) megáll
        if (not scrolling) and math.floor(self.roll_t) != f0 and self.roll_sum >= ROLL_SUM_MIN:
            self.roll_v = 0.0
            self.set_idle(now, px, py)
        return True

    def _step_stretch(self, now, dt, px, py):
        """Húzás-állapot: 'stretch' (kurzorhoz ragadva nyújtózik) vagy 'sit' (helyben ül és vár)."""
        p = self.press
        if (p is not None and p.dragged and self.button_down != 0
                and self.state not in ("spin", "roll", "stretch", "drag_sit")):
            self.sleep_t0 = None
            if self.drag_mode == "sit" or self.press_on_text:
                self.state = "drag_sit"
                self.play("sit", now)
            else:
                self.state = "stretch"
                self.play("stretch", now, speed=STRETCH_SPEED)
                self.anim_loop = True
                self.x, self.y = float(px), float(py)
            self.last_activity = now
        if self.state == "drag_sit":
            if self.button_down != 0 and p is not None and p.dragged:
                dx, dy = px - self.x, py - self.y
                d = math.hypot(dx, dy)
                if d > 8.0:
                    self._update_dir(dx / d, dy / d, dt)
                self.last_activity = now
                self.idle_ref = (px, py)
                return True
            self.set_idle(now, px, py)
            return False
        if self.state != "stretch":
            return False
        if self.button_down != 0 and p is not None and p.dragged:
            self.x, self.y = float(px), float(py)
            pm = math.hypot(self.pdx, self.pdy)
            if pm > 0.4:
                self._update_dir(self.pdx / pm, self.pdy / pm, dt)
            self.last_activity = now
            self.idle_ref = (px, py)
            return True
        self.set_idle(now, px, py)           # elengedés: mehet tovább a követés
        return False

    def _advance_gait(self, step, dt, want, run, now):
        s = self.s if self.s > 0 else 0.5
        stride = RUN_STRIDE if run else WALK_STRIDE
        frames = self.sprites.anim(want)["frames"]
        adv = (step / s) / stride * frames
        self.gait_phase += min(adv, GAIT_FPS_CAP * dt)
        if self.anim != want:
            old_fr = max(1, self.anim_frames)
            new_fr = max(1, int(frames))
            if old_fr != new_fr:             # 16 ↔ 12 kocka: a fázis ne ugorjon
                self.gait_phase = (self.gait_phase % old_fr) * (new_fr / float(old_fr))
            self.state = want
            self.play(want, now)

    def _step_follow(self, now, dt, px, py, dist):
        moving = self.anim in ("walk", "run")
        ptr_active = now < self.ptr_until
        go = (dist > 5.0 or ptr_active) if moving else (dist > 14.0)
        if go:
            speed = min(SPEED_MAX, max(SPEED_MIN, dist * FOLLOW_GAIN))
            # hiszterézis: futás 820 px/s felett, vissza csak 490 alatt
            run = speed > RUN_SPEED or (self.state == "run" and speed > RUN_BACK)
            want = "run" if run else "walk"
            step = 0.0
            if dist > 0.001:
                mx, my = (px - self.x) / dist, (py - self.y) / dist
                ux, uy = mx, my
                pm = math.hypot(self.pdx, self.pdy)
                if pm > 0.6:                 # ha maga a kurzor mozog, az adja a nézet irányát
                    ux, uy = self.pdx / pm, self.pdy / pm
                step = min(dist, speed * dt)
                self.x += mx * step
                self.y += my * step
                self._update_dir(ux, uy, dt)
            self._advance_gait(step, dt, want, run, now)
            self.last_activity = now
            self.idle_ref = (px, py)
        elif moving:
            self.x, self.y = float(px), float(py)
            self.set_idle(now, px, py)
        else:
            self._step_idle_rest(now, px, py)

    def _step_idle_rest(self, now, px, py):
        if self.idle_ref and math.hypot(px - self.idle_ref[0], py - self.idle_ref[1]) > 10:
            self.last_activity = now
            self.idle_ref = (px, py)
        idle_t = now - self.last_activity
        if idle_t > LIE_AFTER:
            self.state = "lie"
            self.play("lie_down", now)
        elif idle_t > SIT_AFTER:
            self.state = "sit"
            self.play("sit", now)

    def tick(self, now, dt, px, py, events, marker_pop, real_px=None, real_py=None):
        # rest_corner módban (px, py) a sarok-horgony, míg (rpx, rpy) a valódi egérpozíció
        rpx = px if real_px is None else real_px
        rpy = py if real_py is None else real_py
        for ev in events:
            self.handle_event(now, ev, marker_pop)
        self.track_motion(now, rpx, rpy)

        if self.state == "spin":
            if self.anim_done(now):
                self.set_idle(now, px, py)
            return

        if self.try_shake(now, rpx, rpy):
            return
        if self.try_circle(now):
            return

        self._update_press(now, rpx, rpy)
        if self._step_roll(now, dt, px, py):
            return
        if self._step_stretch(now, dt, px, py):
            return

        if self.state == "loading":
            if now < self.ptr_until or self.button_down or self.anim_done(now):
                self.set_idle(now, px, py)
            return

        if self.state in ("swat", "wake", "purr", "meow"):
            if not self.anim_done(now):
                return
            was_wake = self.state == "wake"
            self.set_idle(now, px, py)
            if was_wake and self._pending_wake_meow:
                self._pending_wake_meow = False
                if math.hypot(rpx - self.x, rpy - self.y) < 120.0:
                    self.trigger_meow(now)
                    return
        elif self.state == "lie":
            if self.idle_ref and math.hypot(px - self.idle_ref[0], py - self.idle_ref[1]) > WAKE_MOVE:
                self._wake(now)
            elif self.anim_done(now):
                self.state = "sleep"
                self.sleep_t0 = now
                self.play("sleep", now)
            return

        if self.try_pet(now, rpx, rpy):
            return

        dist = math.hypot(px - self.x, py - self.y)

        if self.state in ("idle", "walk", "run"):
            self._step_follow(now, dt, px, py, dist)
            return

        if self.state == "sit":
            if dist > 16 or (self.idle_ref and math.hypot(px - self.idle_ref[0], py - self.idle_ref[1]) > 18):
                self.set_idle(now, px, py)
            elif now - self.last_activity > LIE_AFTER:
                self.state = "lie"
                self.play("lie_down", now)
            return

        if self.state == "sleep":
            if self.idle_ref and math.hypot(px - self.idle_ref[0], py - self.idle_ref[1]) > WAKE_MOVE:
                self._wake(now)

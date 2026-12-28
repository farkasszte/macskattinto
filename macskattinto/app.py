# -*- coding: utf-8 -*-
"""Fő alkalmazásosztály (App), ticker-ciklus, tálcaikon, hook és belépési pont."""
import atexit
import ctypes
import math
import os
import threading
import time
import webbrowser
from collections import deque
from ctypes import wintypes

from . import config, updater
from .brain import Brain
from .effects import render_effect_frame
from .panel import Panel
from .sprites import Marker, Sprites
from .win32 import (
    HINST,
    HOOKPROC,
    HWND_TOPMOST,
    IMAGE_ICON,
    LR_LOADFROMFILE,
    MF_CHECKED,
    MF_SEPARATOR,
    MF_STRING,
    MF_UNCHECKED,
    MOD_NOREPEAT,
    MSG,
    MSLLHOOKSTRUCT,
    NIF_ICON,
    NIF_MESSAGE,
    NIF_TIP,
    NIM_ADD,
    NIM_DELETE,
    NOTIFYICONDATAW,
    OCR_NORMAL,
    POINT,
    SM_CXSMICON,
    SM_CYSMICON,
    SM_SWAPBUTTON,
    SWP_NOACTIVATE,
    SWP_NOMOVE,
    SWP_NOOWNERZORDER,
    SWP_NOSENDCHANGING,
    SWP_NOSIZE,
    TICK_HZ,
    TPM_NONOTIFY,
    TPM_RETURNCMD,
    TPM_RIGHTBUTTON,
    VK_LBUTTON,
    VK_MBUTTON,
    VK_RBUTTON,
    WH_MOUSE_LL,
    WM_APP_TICK,
    WM_CONTEXTMENU,
    WM_DESTROY,
    WM_ENDSESSION,
    WM_HOTKEY,
    WM_LBUTTONDBLCLK,
    WM_LBUTTONDOWN,
    WM_LBUTTONUP,
    WM_MBUTTONDOWN,
    WM_MBUTTONUP,
    WM_MOUSEWHEEL,
    WM_NULL,
    WM_RBUTTONDOWN,
    WM_RBUTTONUP,
    WM_SETCURSOR,
    WM_TRAY,
    WNDCLASSEXW,
    WNDPROC,
    LayeredWindow,
    cursor_kind,
    cursor_pos as _win_cursor_pos,
    enable_dpi_awareness,
    hide_system_cursor,
    is_shell_overlay_active,
    monitor_dpi_scale,
    monitor_handle,
    monitor_refresh,
    monitor_work_area,
    restore_cursors,
    shell32,
    single_instance,
    system_dpi_scale,
    user32,
)

HIDDEN_HZ = 12.0          # rejtett macskánál (visible=False) ennyi tick elég másodpercenként
DT_MAX = 0.05             # s: a tickek közti valódi idő felső korlátja (nagy szünet után ne ugorjon)
GUARD_HOLD = 0.45         # s: szöveg/átméretezés elhagyása után ennyi ideig marad félreállva/rejtve (sorköz ellen)


class App:
    def __init__(self):
        self.cfg = config.load_config()
        self.sprites = Sprites(config.ASSETS, config.PETS)
        if not self.sprites.pets:
            raise RuntimeError("Nincs kisállat-csomag a pets mappában. Tegyél ide egy csomagot "
                               "(lásd README – kisállat-csomag): " + config.PETS)
        self.sprites.set_pet(self.cfg.get("pet", ""))
        self.cfg["pet"] = self.sprites.pet_id     # érvénytelen/hiányzó id → az első csomag (a panelen is ez aktív)
        self.dpi = system_dpi_scale()
        self.running = True
        self.events = deque()

        self.wndproc_cb = WNDPROC(self._wndproc)
        self.hook_cb = HOOKPROC(self._hook)

        self._register_classes()
        # rejtett vezérlő ablak (tálca + hotkey)
        self.ctl_hwnd = user32.CreateWindowExW(0, "CatCursorCtl", "CatCursorCtl", 0,
                                               0, 0, 0, 0, None, None, HINST, None)
        # réteg-ablakok: macska, effekt-részecskék (Zzz/szív/csillag), jelölő
        self.cat_win = LayeredWindow("CatCursorCat", 120, 130, 0, 0)
        self.cat_win.hide()
        self.fx_win = LayeredWindow("CatCursorFx", 92, 72, 0, 0)
        self.fx_win.hide()
        self.marker_win = LayeredWindow("CatCursorMark", 64, 64, 0, 0)
        self.marker_win.hide()

        self._t = 0.0             # játékóra (a tickek közti valódi eltelt időből, lásd _now)
        self._tick_last = None    # a legutóbbi WM_APP_TICK valódi időbélyege (perf_counter)
        self._last_raise = -1.0
        self._panel_hide_t = None
        self._shell_overlay = False
        self._overlay_next = 0.0
        self._overlay_hold_until = 0.0
        self._cursor_suppressed = False
        self._picking_spot = False
        self._update_checking = False
        self._trail_ux, self._trail_uy = 0.78, 0.62
        self._trail_last = None
        self._dodge_sx = 1
        self._dodge_sy = 1
        self._guard_until = 0.0
        self._guard_active = False
        now = self._now()
        px, py = self.cursor_pos()
        self._mon = monitor_handle(px, py)
        self.hz = monitor_refresh(px, py)   # ütem = a kurzor alatti monitor frissítése (240 Hz is)
        self._hz_next = 0.0
        self._cat_moving = False
        self.k = self.cfg["size"] * self.dpi
        self.sprites.set_scale(self.k)

        self.brain = Brain(self.sprites, now, px, py, px, py)
        self.brain.s = self.k / 2.0
        self.brain.drag_mode = self.cfg.get("drag_mode", "stretch")
        self.brain.reduce_motion = bool(self.cfg.get("reduce_motion", False))
        self.marker = Marker(now)
        self.marker.pop(now - 5, px, py)   # alapból ne villogjon
        self.marker_pinned = (bool(self.cfg.get("hide_pointer"))
                              and bool(self.cfg.get("marker_always"))
                              and bool(self.cfg.get("visible"))
                              and not bool(self.cfg.get("rest_corner")))
        self.panel = Panel(self)
        self.apply_capture()

        self.last_frame_key = None
        self.last_marker_key = None
        self.last_fx_key = None

        self.hook = user32.SetWindowsHookExW(WH_MOUSE_LL, self.hook_cb, HINST, 0)
        self._apply_hotkey()
        self._tray_add()

        # ütem: a monitor frissítéséhez igazítva (60–240+ Hz) egy ticker-szál
        # PostMessage(WM_APP_TICK)-et küld, a főszál GetMessage-ciklusa dispatch-el.
        self._tick_lock = threading.Lock()
        self._tick_pending = False
        self._ticker_thread = threading.Thread(target=self._ticker, daemon=True)
        self._ticker_thread.start()

        # a mentett láthatóság számít (ha rejtve zárták be, rejtve is indul)
        vis = bool(self.cfg.get("visible", True))
        self.set_visible(vis)
        if vis:
            self.brain.start_loading(self._now())     # induláskori „loading” animáció

    def _now(self):
        """Játékóra: a tickekből számolt eltelt idő (nem a rendszeróra jitterével)."""
        return self._t

    def _ticker(self):
        """A monitor frissítéséhez igazított ütem: PostMessage(WM_APP_TICK), max. 1 sorban.
        Mozgás közben az utolsó 0,3 ms-t pörögve várjuk; állva elég a sima sleep."""
        nxt = time.perf_counter()
        while self.running:
            hz = self.hz if self.hz > 0 else float(TICK_HZ)
            if not self.cfg.get("visible", True):
                hz = min(hz, HIDDEN_HZ)          # rejtett macska: nem kell 240 Hz-es tick
            nxt += 1.0 / hz
            d = nxt - time.perf_counter()
            if d > 0:
                spin = 0.0003 if self._cat_moving else 0.0
                if d > spin + 0.0002:
                    time.sleep(d - spin)
                while self._cat_moving and time.perf_counter() < nxt:
                    pass
            else:
                nxt = time.perf_counter()
            should_post = False
            with self._tick_lock:
                if not self._tick_pending:
                    self._tick_pending = True
                    should_post = True
            if should_post:
                # a zászlót PostMessage előtt kell True-ra állítani (különben a főszál hamarabb
                # törölheti False-ra, mint ahogy a PostMessage visszatér → örökös fagyás);
                # hiba esetén (0) visszaállítjuk False-ra, hogy ne ragadjon be
                if not user32.PostMessageW(self.ctl_hwnd, WM_APP_TICK, 0, 0):
                    with self._tick_lock:
                        self._tick_pending = False

    # -------------------------------------------------------- ablak osztályok
    def _register_classes(self):
        for name in ("CatCursorCtl", "CatCursorCat", "CatCursorFx",
                     "CatCursorMark", "CatCursorPanel"):
            wc = WNDCLASSEXW()
            wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
            wc.style = 0
            wc.lpfnWndProc = self.wndproc_cb
            wc.hInstance = HINST
            wc.lpszClassName = name
            user32.RegisterClassExW(ctypes.byref(wc))

    def _wndproc(self, hwnd, msg, wparam, lparam):
        if msg == WM_APP_TICK:
            with self._tick_lock:
                self._tick_pending = False
            # valódi eltelt idő (nem fix 1/hz), DT_MAX korláttal altatás utáni ugrás ellen
            t_real = time.perf_counter()
            if self._tick_last is None:
                dt = 1.0 / (self.hz if self.hz > 0 else float(TICK_HZ))
            else:
                dt = max(0.0, min(DT_MAX, t_real - self._tick_last))
            self._tick_last = t_real
            self._t += dt
            self.tick(self._t, dt)
            return 0
        pn = getattr(self, "panel", None)
        if pn is not None and pn.win is not None and hwnd == pn.win.hwnd:
            if msg == WM_LBUTTONDOWN:
                lx = ctypes.c_short(lparam & 0xFFFF).value
                ly = ctypes.c_short((lparam >> 16) & 0xFFFF).value
                pn.click(lx, ly)
                return 0
            if msg == WM_SETCURSOR:
                # Rejtett rendszerkurzornál a saját panelen se ugorjon vissza a standard nyíl
                if (self.cfg.get("hide_pointer") and self.cfg.get("visible")
                        and not self.cfg.get("rest_corner") and not self._shell_overlay):
                    user32.SetCursor(None)
                else:
                    user32.SetCursor(user32.LoadCursorW(None, ctypes.c_void_p(OCR_NORMAL)))
                return 1
        if msg == WM_TRAY:
            if lparam in (WM_RBUTTONUP, WM_CONTEXTMENU):
                self.show_menu()
            elif lparam == WM_LBUTTONUP:
                # ha a panel épp most záródott be kívülre kattintás miatt (a tálcaikonéra),
                # ez a gomb-felengedés ne nyissa újra azonnal
                if self._panel_hide_t is None or time.perf_counter() - self._panel_hide_t >= 0.35:
                    self.panel.toggle()
            elif lparam == WM_LBUTTONDBLCLK:
                self.toggle_visible()
            return 0
        if msg == WM_HOTKEY:
            self.toggle_visible()
            return 0
        if msg == WM_ENDSESSION:
            if wparam:
                restore_cursors()
                self.running = False
            return 0
        if msg == WM_DESTROY:
            self.running = False
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    # -------------------------------------------------------- egér hook
    def _hook(self, ncode, wparam, lparam):
        if ncode >= 0:
            swap = bool(user32.GetSystemMetrics(SM_SWAPBUTTON))
            if wparam in (WM_LBUTTONDOWN, WM_RBUTTONDOWN, WM_MBUTTONDOWN):
                info = ctypes.cast(lparam, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
                btn = {WM_LBUTTONDOWN: 2 if swap else 1,
                       WM_RBUTTONDOWN: 1 if swap else 2,
                       WM_MBUTTONDOWN: 4}[wparam]
                self.events.append(("down", btn, info.pt.x, info.pt.y))
            elif wparam in (WM_LBUTTONUP, WM_RBUTTONUP, WM_MBUTTONUP):
                btn = {WM_LBUTTONUP: 2 if swap else 1,
                       WM_RBUTTONUP: 1 if swap else 2,
                       WM_MBUTTONUP: 4}[wparam]
                self.events.append(("up", btn))
            elif wparam == WM_MOUSEWHEEL:
                info = ctypes.cast(lparam, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
                delta = ctypes.c_short((info.mouseData >> 16) & 0xFFFF).value
                self.events.append(("wheel", delta))
        return user32.CallNextHookEx(None, ncode, wparam, lparam)

    # -------------------------------------------------------- tálca
    def _tray_data(self, flags):
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self.ctl_hwnd
        nid.uID = 1
        nid.uFlags = flags
        nid.uCallbackMessage = WM_TRAY
        nid.hIcon = getattr(self, "hicon", None) or 0
        nid.szTip = "Macskattintó – macska a kurzoron"
        return nid

    def _tray_add(self):
        ico_path = os.path.join(config.ASSETS, "cat.ico")
        if not os.path.isfile(ico_path):
            # Friss repó-klónnál / exe-nél nincs assets/cat.ico: az alap Vörös (vagy aktív) cicából generáljuk
            try:
                import tempfile
                from PIL import Image
                src = os.path.join(config.PETS, "orange", "left", "idle.webp")
                if not os.path.isfile(src):
                    src = os.path.join(self.sprites.frames_dir, "left", "idle.webp")
                if os.path.isfile(src):
                    with Image.open(src) as strip:
                        cell = strip.convert("RGBA").crop((0, 0, self.sprites.cw, self.sprites.ch))
                    bb = cell.getbbox()
                    if bb:
                        cell = cell.crop(bb)
                    side = max(cell.size)
                    sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
                    sq.paste(cell, ((side - cell.width) // 2, (side - cell.height) // 2))
                    ico_path = os.path.join(tempfile.gettempdir(), "macskattinto_tray.ico")
                    sq.resize((64, 64), Image.LANCZOS).save(
                        ico_path, sizes=[(16, 16), (32, 32), (48, 48), (64, 64)]
                    )
            except Exception:
                pass
        self.hicon = user32.LoadImageW(None, ico_path, IMAGE_ICON,
                                       user32.GetSystemMetrics(SM_CXSMICON),
                                       user32.GetSystemMetrics(SM_CYSMICON), LR_LOADFROMFILE)
        nid = self._tray_data(NIF_MESSAGE | NIF_ICON | NIF_TIP)
        shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid))

    def _tray_remove(self):
        nid = self._tray_data(0)
        shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))
        if getattr(self, "hicon", None):
            user32.DestroyIcon(self.hicon)

    def _apply_hotkey(self):
        """A beállított gyorsbillentyű regisztrálása (a régit előbb törli). „Nincs” → csak törlés."""
        try:
            user32.UnregisterHotKey(self.ctl_hwnd, 1)
        except Exception:
            pass
        self._hotkey_ok = False
        name = self.cfg.get("hotkey", config.HOTKEYS[0][0])
        for nm, mods, vk in config.HOTKEYS:
            if nm == name and vk:
                self._hotkey_ok = bool(user32.RegisterHotKey(self.ctl_hwnd, 1, mods | MOD_NOREPEAT, vk))
                return

    # -------------------------------------------------------- menü / panel
    def show_menu(self):
        """Tálca jobb klikk: rövid menü — a beállítások a grafikus panelen vannak."""
        menu = user32.CreatePopupMenu()
        user32.AppendMenuW(menu, MF_STRING, 5, "Beállítások…")
        chk = MF_CHECKED if self.cfg["visible"] else MF_UNCHECKED
        user32.AppendMenuW(menu, MF_STRING | chk, 1, "Macska megjelenítése")
        user32.AppendMenuW(menu, MF_STRING, 6, "Frissítés keresése…")
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(menu, MF_STRING, 99, "Kilépés")
        pt = POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        user32.SetForegroundWindow(self.ctl_hwnd)
        cmd = user32.TrackPopupMenu(menu, TPM_RETURNCMD | TPM_RIGHTBUTTON | TPM_NONOTIFY,
                                    pt.x, pt.y, 0, self.ctl_hwnd, None)
        user32.PostMessageW(self.ctl_hwnd, WM_NULL, 0, 0)
        user32.DestroyMenu(menu)
        if cmd == 5:
            self.panel.open()
        elif cmd == 1:
            self.toggle_visible()
        elif cmd == 6:
            self.check_for_updates()
        elif cmd == 99:
            self.quit()

    def check_for_updates(self):
        """Háttérszálon ellenőrzi a legújabb GitHub Release verziót."""
        if self._update_checking:
            return
        self._update_checking = True

        def _worker():
            try:
                res = updater.check_latest_release()
                if res["status"] == "update":
                    ans = user32.MessageBoxW(
                        None,
                        f"Elérhető új verzió: {res['latest']} (jelenlegi: v{config.APP_VERSION}).\n\nMegnyissuk a letöltési oldalt?",
                        "Macskattintó – frissítés",
                        0x40 | 0x04,  # MB_ICONINFORMATION | MB_YESNO
                    )
                    if ans == 6 and res.get("url"):  # IDYES
                        webbrowser.open(res["url"])
                elif res["status"] == "up_to_date":
                    user32.MessageBoxW(
                        None,
                        f"A legfrissebb verziót használod (v{config.APP_VERSION}).",
                        "Macskattintó – frissítés",
                        0x40,
                    )
                else:
                    user32.MessageBoxW(
                        None,
                        f"Nem sikerült ellenőrizni a frissítéseket:\n{res['error']}",
                        "Macskattintó – frissítés",
                        0x30,  # MB_ICONWARNING
                    )
            finally:
                self._update_checking = False

        threading.Thread(target=_worker, daemon=True).start()

    # -- beállítások (a panel és a menü is ezeket hívja)
    def set_hide_pointer(self, on):
        self.cfg["hide_pointer"] = bool(on)
        self.apply_pointer()
        config.save_config(self.cfg)

    def set_marker(self, kind):
        self.cfg["marker"] = kind
        self.last_marker_key = None
        config.save_config(self.cfg)

    def set_marker_always(self, on):
        self.cfg["marker_always"] = bool(on)
        self.apply_pointer()
        config.save_config(self.cfg)

    def _apply_scale(self):
        """A méret (és a DPI) érvényesítése a sprite-okon és az agyon; képkocka és jelölő újrarajzolva."""
        self.k = self.cfg["size"] * self.dpi
        self.sprites.set_scale(self.k)
        self.brain.s = self.k / 2.0
        self.last_frame_key = None
        self.last_marker_key = None
        self.last_fx_key = None

    def set_size(self, s):
        self.cfg["size"] = s
        self._apply_scale()
        config.save_config(self.cfg)

    def set_pet(self, key):
        self.cfg["pet"] = key
        self.sprites.set_pet(key)
        self.cfg["pet"] = self.sprites.pet_id       # ismeretlen id esetén az első csomag lesz a kijelölt
        self.last_frame_key = None
        self.last_marker_key = None
        self.last_fx_key = None                 # a mancs-jelölő színe is azonnal váltson
        config.save_config(self.cfg)

    def toggle_autostart(self):
        try:
            config.set_autostart(not config.autostart_enabled())
        except OSError:
            pass

    def apply_capture(self):
        """Képernyőkép / képernyőmegosztás elől elrejtés alkalmazása minden ablakra."""
        hide = bool(self.cfg.get("hide_capture"))
        for w in (self.cat_win, self.fx_win, self.marker_win, getattr(self.panel, "win", None)):
            if w is not None:
                w.set_exclude_capture(hide)

    def set_hide_capture(self, on):
        self.cfg["hide_capture"] = bool(on)
        self.apply_capture()
        config.save_config(self.cfg)

    def set_rest_corner(self, on):
        self.cfg["rest_corner"] = bool(on)
        self.apply_pointer()
        config.save_config(self.cfg)

    def set_rest_pos(self, pos):
        if pos not in ("tl", "tr", "bl", "br", "custom"):
            pos = "br"
        self.cfg["rest_pos"] = pos
        if pos == "custom" and not self.cfg.get("rest_custom"):
            self._picking_spot = True
        else:
            self._picking_spot = False
        config.save_config(self.cfg)

    def start_pick_spot(self):
        self.cfg["rest_pos"] = "custom"
        self.cfg["rest_corner"] = True
        self._picking_spot = True
        self.apply_pointer()
        config.save_config(self.cfg)

    def set_guard_mode(self, mode):
        if mode not in ("stay", "dodge", "hide"):
            mode = "stay"
        self.cfg["guard_mode"] = mode
        self.last_frame_key = None
        config.save_config(self.cfg)

    def set_follow_dist(self, dist):
        if dist not in ("near", "mid", "far"):
            dist = "near"
        self.cfg["follow_dist"] = dist
        config.save_config(self.cfg)

    def set_reduce_motion(self, on):
        self.cfg["reduce_motion"] = bool(on)
        self.brain.reduce_motion = self.cfg["reduce_motion"]
        if self.cfg["reduce_motion"] and self.fx_win.visible:
            self.fx_win.hide()
        self.last_fx_key = None
        config.save_config(self.cfg)

    def set_drag_mode(self, mode):
        if mode not in ("stretch", "sit"):
            mode = "stretch"
        self.cfg["drag_mode"] = mode
        self.brain.drag_mode = mode
        config.save_config(self.cfg)

    def _corner_anchor(self, px, py):
        """Sarokban pihenés célpontja a választott sarok (`tl`/`tr`/`bl`/`br`/`custom`) szerint."""
        left, top, right, bottom = monitor_work_area(px, py)
        pad_x = max(56.0, 62.0 * self.k)
        pad_bot = max(24.0, 26.0 * self.k)
        pad_top = max(78.0, 86.0 * self.k)
        pos = self.cfg.get("rest_pos", "br")
        rc = self.cfg.get("rest_custom")
        if pos == "custom" and isinstance(rc, (list, tuple)) and len(rc) == 2:
            cl, ct, cr, cb = monitor_work_area(rc[0], rc[1])
            ax = max(cl + pad_x * 0.5, min(float(rc[0]), cr - pad_x * 0.5))
            ay = max(ct + pad_top * 0.6, min(float(rc[1]), cb - pad_bot * 0.5))
            return float(ax), float(ay)
        ax = (left + pad_x) if "l" in pos else (right - pad_x)
        ay = (top + pad_top) if "t" in pos else (bottom - pad_bot)
        return float(ax), float(ay)

    def _update_trail(self, px, py, dt):
        """A valódi kurzor utolsó mozgási iránya (sosem a macskáé — 12 px holtsávval rezgés ellen)."""
        last = getattr(self, "_trail_last", None)
        if last is None:
            self._trail_last = (px, py)
            return
        dx, dy = px - last[0], py - last[1]
        m = math.hypot(dx, dy)
        if m < 12.0:
            return
        self._trail_last = (px, py)
        ux, uy = -dx / m, -dy / m
        a = 1.0 - math.exp(-max(0.0, dt) / 0.08)
        tux = self._trail_ux + (ux - self._trail_ux) * a
        tuy = self._trail_uy + (uy - self._trail_uy) * a
        tm = math.hypot(tux, tuy)
        if tm > 1e-3:
            self._trail_ux, self._trail_uy = tux / tm, tuy / tm

    def _update_guard(self, now, px, py, ck):
        """Sorköz-hiszterézis: szöveg/átméretezés elhagyása után GUARD_HOLD mp-ig aktív marad."""
        if (self.cfg.get("rest_corner") or self._shell_overlay
                or self._over_panel(px, py) or self.cfg.get("guard_mode", "stay") == "stay"):
            self._guard_until = 0.0
            self._guard_active = False
            return False
        if ck in ("ibeam", "system"):
            self._guard_until = now + GUARD_HOLD
            self._guard_active = True
            return True
        self._guard_active = now < self._guard_until
        return self._guard_active

    def _follow_target(self, px, py, ck, guard_active=None):
        """A macska követési célpontja (figyelembe veszi a sarkot, félreállást és követési távolságot)."""
        if self.cfg.get("rest_corner"):
            return self._corner_anchor(px, py)
        guard = self.cfg.get("guard_mode", "stay")
        g_on = (ck in ("ibeam", "system")) if guard_active is None else bool(guard_active)
        if g_on and guard == "dodge":
            left, top, right, bottom = monitor_work_area(px, py)
            dx = 62.0 * self.k
            dy = 36.0 * self.k
            if self._dodge_sx > 0 and px + dx > right - 36.0 * self.k:
                self._dodge_sx = -1
            elif self._dodge_sx < 0 and px - dx < left + 36.0 * self.k:
                self._dodge_sx = 1
            if self._dodge_sy > 0 and py + dy > bottom - 20.0 * self.k:
                self._dodge_sy = -1
            elif self._dodge_sy < 0 and py - dy < top + 40.0 * self.k:
                self._dodge_sy = 1
            tx = px + self._dodge_sx * dx
            ty = py + self._dodge_sy * dy
            return float(max(left + 20.0, min(tx, right - 20.0))), float(max(top + 40.0, min(ty, bottom - 12.0)))
        dist_mode = self.cfg.get("follow_dist", "near")
        if dist_mode != "near":
            off = (42.0 if dist_mode == "mid" else 84.0) * self.dpi
            left, top, right, bottom = monitor_work_area(px, py)
            tx = px + self._trail_ux * off
            ty = py + self._trail_uy * off
            return float(max(left + 20.0, min(tx, right - 20.0))), float(max(top + 40.0, min(ty, bottom - 12.0)))
        return float(px), float(py)

    def set_hotkey(self, name):
        self.cfg["hotkey"] = name
        self._apply_hotkey()
        config.save_config(self.cfg)

    def panel_action(self, act):
        """Panel-kattintás: „művelet[:argumentum]”."""
        kind, _, arg = act.partition(":")
        if kind == "close":
            self.panel.hide()
            return
        if kind == "quit":
            self.quit()
            return
        if kind == "github":
            webbrowser.open(f"https://github.com/{config.GITHUB_REPO}")
            return
        if kind == "visible":
            self.toggle_visible()
        elif kind == "hide_pointer":
            self.set_hide_pointer(not self.cfg.get("hide_pointer"))
        elif kind == "hide_capture":
            self.set_hide_capture(not self.cfg.get("hide_capture"))
        elif kind == "rest_corner":
            self.set_rest_corner(not self.cfg.get("rest_corner"))
        elif kind == "rest_pos":
            self.set_rest_pos(arg)
        elif kind == "pick_spot":
            self.start_pick_spot()
        elif kind == "guard_mode":
            self.set_guard_mode(arg)
        elif kind == "follow_dist":
            self.set_follow_dist(arg)
        elif kind == "reduce_motion":
            self.set_reduce_motion(not self.cfg.get("reduce_motion"))
        elif kind == "drag_mode":
            self.set_drag_mode(arg)
        elif kind == "marker":
            self.set_marker(arg)
        elif kind == "always":
            self.set_marker_always(arg == "1")
        elif kind == "size":
            self.set_size(float(arg))
        elif kind == "pet":
            self.set_pet(arg)
        elif kind == "autostart":
            self.toggle_autostart()
        elif kind == "hotkey":
            self.set_hotkey(arg)
        self.panel.refresh()

    def _raise(self):
        """Ablakok a legfelső z-sáv tetejére: panel legalul, macska fölötte, jelölő legfelül."""
        wins = []
        if self.panel.win is not None:
            wins.append(self.panel.win)
        wins += [self.cat_win, self.fx_win, self.marker_win]
        for w in wins:
            if w.visible:
                user32.SetWindowPos(w.hwnd, wintypes.HWND(HWND_TOPMOST), 0, 0, 0, 0,
                                    SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
                                    | SWP_NOOWNERZORDER | SWP_NOSENDCHANGING)

    def toggle_visible(self):
        self.set_visible(not self.cfg["visible"])

    def apply_pointer(self):
        """A rendszerkurzor rejtése és a mancslenyomat-állandósítás beállítása."""
        hide = (bool(self.cfg.get("hide_pointer"))
                and bool(self.cfg.get("visible"))
                and not bool(self.cfg.get("rest_corner"))
                and not self._shell_overlay)
        self.marker_pinned = hide and bool(self.cfg.get("marker_always"))
        hide_system_cursor(hide)

    def _set_hook(self, enabled):
        """A WH_MOUSE_LL egérhook ki-/bekapcsolása (rendszerfelület / képmetsző közben elengedve)."""
        if enabled:
            if not self.hook:
                self.hook = user32.SetWindowsHookExW(WH_MOUSE_LL, self.hook_cb, HINST, 0)
        else:
            if self.hook:
                try:
                    user32.UnhookWindowsHookEx(self.hook)
                except Exception:
                    pass
                self.hook = None
            self.events.clear()

    def _sync_shell_overlay(self, now, px=None, py=None):
        """Win+Tab / Alt+Tab / Start / Keresés / Win+Shift+S közben megállítja a macskás kurzort
        és teljesen átadja az irányítást (kurzor + egérhook) a Windowsnak."""
        if now < self._overlay_next:
            return
        self._overlay_next = now + 0.05
        over_panel = (px is not None and py is not None and self._over_panel(px, py))
        can_check = bool(self.cfg.get("visible")) and not bool(self.cfg.get("rest_corner"))
        detected = can_check and is_shell_overlay_active(ignore_tray_overflow=over_panel)
        if detected:
            # Rövid grace (0,6 s), hogy a Win+Shift+S lenyomása és a capture-ablak megjelenése közt se villanjon vissza
            self._overlay_hold_until = now + 0.6
        active = can_check and (detected or now < self._overlay_hold_until)
        if active != self._shell_overlay:
            self._shell_overlay = active
            if active:
                # Teljes átadás a Windowsnak: natív kurzor vissza, hook le, ablakok elrejtve
                hide_system_cursor(False)
                self.marker_pinned = False
                self._set_hook(False)
                self.cat_win.hide()
                self.fx_win.hide()
                self.marker_win.hide()
                self._cursor_suppressed = True
            else:
                # Irányítás visszavétele: hook vissza, pozíciók szinkronizálva, kurzor újra rejtve
                self._set_hook(True)
                self._tick_last = None
                if px is not None and py is not None:
                    self.brain.last_px, self.brain.last_py = px, py
                    self._trail_last = (px, py)
                self.last_frame_key = None
                self.last_marker_key = None
                self.last_fx_key = None
                self._cursor_suppressed = False
                self.apply_pointer()

    def set_visible(self, vis):
        self.cfg["visible"] = bool(vis)
        config.save_config(self.cfg)
        if vis:
            now = self._now()
            px, py = self.cursor_pos()
            tx, ty = self._corner_anchor(px, py) if self.cfg.get("rest_corner") else (px, py)
            self.brain.x, self.brain.y = float(tx), float(ty)
            self.brain.set_idle(now, tx, ty)
            self.brain.last_px, self.brain.last_py = px, py
            self.last_frame_key = None
            self.last_fx_key = None
            self._render_cat(now)            # előbb blit, utána show (nincs régi képkocka-villanás)
            self.apply_pointer()
        else:
            self.cat_win.hide()
            self.fx_win.hide()
            self.marker_win.hide()
            self.marker_pinned = False
            hide_system_cursor(False)
        if getattr(self, "panel", None) is not None:
            self.panel.refresh()

    def quit(self):
        self.running = False
        user32.PostQuitMessage(0)

    # -------------------------------------------------------- pozíció
    @staticmethod
    def cursor_pos():
        return _win_cursor_pos()

    # -------------------------------------------------------- képkocka al-lépések
    def _close_panel_if_outside(self, events):
        if not self.panel.is_open:
            return
        for ev in events:
            if ev[0] == "down":
                ex, ey = ev[2], ev[3]
                if not (self.panel._x <= ex < self.panel._x + self.panel.w
                        and self.panel._y <= ey < self.panel._y + self.panel.h):
                    self.panel.hide()
                    self._panel_hide_t = time.perf_counter()
                    break

    def _sync_button_state(self, now):
        """Biztonsági háló: elveszett „up” esemény pótlása az OS gombállapotából."""
        if not self.brain.button_down:
            return
        p = self.brain.press
        if p is not None and now - p.t0 <= 0.2:
            return
        held = 0
        swap = bool(user32.GetSystemMetrics(SM_SWAPBUTTON))
        lbtn, rbtn = (VK_RBUTTON, VK_LBUTTON) if swap else (VK_LBUTTON, VK_RBUTTON)
        if user32.GetAsyncKeyState(lbtn) & 0x8000:
            held |= 1
        if user32.GetAsyncKeyState(rbtn) & 0x8000:
            held |= 2
        if user32.GetAsyncKeyState(VK_MBUTTON) & 0x8000:
            held |= 4
        if held != self.brain.button_down:
            self.brain.button_down = held
            if p is not None and not (p.btn & held):
                self.brain.press = None

    def _sync_monitor(self, now, px, py):
        if now < self._hz_next:
            return
        self._hz_next = now + 1.0
        hz = monitor_refresh(px, py)
        if hz != self.hz:
            self.hz = hz
        mon = monitor_handle(px, py)
        if mon is not None and mon != self._mon:
            self._mon = mon
            dpi = monitor_dpi_scale(px, py)
            if abs(dpi - self.dpi) > 0.01:
                self.dpi = dpi
                self._apply_scale()
                if self.panel.is_open:
                    self.panel.refresh()

    def _render_fx(self, now, wx, wy, cw):
        b = self.brain
        st = b.state
        if self.cfg.get("reduce_motion") or st not in ("sleep", "purr", "spin"):
            if self.fx_win.visible:
                self.fx_win.hide()
            return
        t_q = int((now - b.anim_t0) * 10.0)
        key = (st, t_q, wx, wy)
        if key == self.last_fx_key and self.fx_win.visible:
            return
        rendered = render_effect_frame(st, t_q / 10.0, scale=self.k)
        if rendered is None:
            return
        fw, fh, fdata = rendered
        fx = int(round(wx + (cw - fw) * 0.5))
        fy = int(round(wy - fh * 0.45))
        self.fx_win.blit(fw, fh, fdata, fx, fy)
        self.fx_win.show()
        self.last_fx_key = key

    def _render_cat(self, now):
        sp = self.sprites
        b = self.brain
        idx = b.anim_index(now)
        w, h, data = sp.frame(b.dir, b.anim, idx)
        # horgony: az első mancs talpa (irányonként)
        pk = sp.k
        hx, hy = sp.hotspot(b.dir)
        wx = int(round(b.x - hx * pk / 2.0))
        wy = int(round(b.y - hy * pk / 2.0))
        key = (b.dir, b.anim, idx, wx, wy)
        if key != self.last_frame_key or not self.cat_win.visible:
            self.cat_win.blit(w, h, data, wx, wy)
            self.cat_win.show()
            self.last_frame_key = key
        self._render_fx(now, wx, wy, w)

    def _over_panel(self, px, py):
        pn = getattr(self, "panel", None)
        return (pn is not None and pn.is_open
                and pn._x <= px < pn._x + pn.w
                and pn._y <= py < pn._y + pn.h)

    def _render_marker(self, now, px, py, ck="arrow"):
        sp = self.sprites
        # Rejtett rendszerkurzornál a mutató kéz / írási (I-beam) kurzort saját jelölőként rajzoljuk,
        # így nem villog össze a macskával / mancs-jelölővel és a kattintható/írható hely is látszik.
        use_ctx = (self.cfg.get("hide_pointer") and self.cfg.get("visible")
                   and not self.cfg.get("rest_corner") and not self._shell_overlay)
        ctx_kind = ck if (use_ctx and ck in ("hand", "ibeam") and ck in sp.markers) else None

        if ctx_kind is not None:
            kind = ctx_kind
            mx, my, alpha = float(px), float(py), 1.0
            p = now - self.marker.pop_t
            sc = 1.0 + (0.22 * (1.0 - min(1.0, p / 0.14)) if kind == "hand" and 0.0 <= p < 0.14 else 0.0)
        else:
            pinned = self.marker_pinned and not (use_ctx and ck == "system")
            st = self.marker.state(now, px, py, pinned)
            if st is None:
                if self.marker_win.visible:
                    self.marker_win.hide()
                return
            mx, my, sc, alpha = st
            kind = self.cfg.get("marker", "paw")
            if kind not in sp.markers:
                kind = "paw"
            if kind == "arrow":
                sc = 1.0          # a nyílkurzor ne pattogjon
        msz = sp.marker_px_size(kind, self.dpi, sc)
        pw, ph, pdata = sp.marker_frame(kind, msz, alpha)
        hx, hy = sp.marker_hotspot(kind)
        dx = int(round(mx - hx * pw))
        dy = int(round(my - hy * ph))
        mk = (kind, pw, ph, int(round(alpha * 16)), dx, dy)
        if mk != self.last_marker_key or not self.marker_win.visible:
            self.marker_win.blit(pw, ph, pdata, dx, dy)
            self.marker_win.show()
            self.last_marker_key = mk

    # -------------------------------------------------------- képkocka
    def tick(self, now, dt):
        px, py = self.cursor_pos()
        self._sync_shell_overlay(now, px, py)
        if self._shell_overlay:
            # Teljesen átadva a Windowsnak (képmetsző / Win+Tab / Start): macska áll, hook lent
            self.events.clear()
            self._cat_moving = False
            return
        events = list(self.events)
        self.events.clear()
        if self._picking_spot:
            picked = False
            for ev in events:
                if ev[0] == "down" and ev[1] == 1 and not self._over_panel(ev[2], ev[3]):
                    self.cfg["rest_custom"] = [int(ev[2]), int(ev[3])]
                    self.cfg["rest_pos"] = "custom"
                    self.cfg["rest_corner"] = True
                    self._picking_spot = False
                    config.save_config(self.cfg)
                    if self.panel.is_open:
                        self.panel.refresh()
                    picked = True
                    break
            if picked:
                events = []
        else:
            self._close_panel_if_outside(events)
        ck = (cursor_kind()
              if (not self.cfg.get("rest_corner") and not self._over_panel(px, py))
              else "arrow")
        self.brain.next_press_on_text = (ck == "ibeam")
        guard_active = self._update_guard(now, px, py, ck)
        self._update_trail(px, py, dt)
        tx, ty = self._follow_target(px, py, ck, guard_active=guard_active)
        self.brain.tick(now, dt, tx, ty, events, self.marker.pop, real_px=px, real_py=py)
        self._sync_button_state(now)
        self._cat_moving = bool(self.cfg["visible"]) and self.brain.anim in ("walk", "run")
        self._sync_monitor(now, px, py)

        if not self.cfg["visible"]:
            return
        suppressed = self._shell_overlay or (ck in ("custom", "hidden") and not self.panel.is_open)
        if suppressed:
            if not self._cursor_suppressed:
                self._cursor_suppressed = True
                self.cat_win.hide()
                self.fx_win.hide()
                self.marker_win.hide()
            return
        if self._cursor_suppressed:
            self._cursor_suppressed = False
            self.last_frame_key = None
            self.last_marker_key = None
            self.last_fx_key = None
        if now - self._last_raise >= 0.1:
            self._raise()
            self._last_raise = now
        guard_hide = guard_active and self.cfg.get("guard_mode", "stay") == "hide"
        if guard_hide:
            if self.cat_win.visible:
                self.cat_win.hide()
            if self.fx_win.visible:
                self.fx_win.hide()
        else:
            self._render_cat(now)
        self._render_marker(now, px, py, ck)

    # -------------------------------------------------------- ciklus
    def run(self):
        msg = MSG()
        while self.running:
            if user32.GetMessageW(ctypes.byref(msg), None, 0, 0) <= 0:
                break
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

    def shutdown(self):
        self.running = False
        hide_system_cursor(False)
        try:
            self._tray_remove()
        except Exception:
            pass
        th = getattr(self, "_ticker_thread", None)
        if th is not None and th is not threading.current_thread():
            try:
                th.join(timeout=0.5)
            except Exception:
                pass
        try:
            if self.hook:
                user32.UnhookWindowsHookEx(self.hook)
            user32.UnregisterHotKey(self.ctl_hwnd, 1)
        except Exception:
            pass
        for w in (getattr(self, "cat_win", None), getattr(self, "fx_win", None),
                  getattr(self, "marker_win", None),
                  getattr(getattr(self, "panel", None), "win", None)):
            if w is not None:
                try:
                    w.destroy()
                except Exception:
                    pass
        try:
            if getattr(self, "ctl_hwnd", None):
                user32.DestroyWindow(self.ctl_hwnd)
                self.ctl_hwnd = None
        except Exception:
            pass


def main():
    enable_dpi_awareness()
    atexit.register(restore_cursors)
    if not single_instance():
        return                                  # már fut egy példány
    try:
        app = None
        try:
            app = App()
            app.run()
        finally:
            if app is not None:
                app.shutdown()
            restore_cursors()
    except Exception as exc:  # induláskori hiba: üzenődoboz
        try:
            user32.MessageBoxW(None, "Macskattintó hiba:\n{}".format(exc),
                               "Macskattintó", 0x10)
        except Exception:
            pass
        raise

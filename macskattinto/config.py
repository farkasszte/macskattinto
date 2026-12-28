# -*- coding: utf-8 -*-
"""Útvonalak, alapértelmezett konfiguráció, atomikus mentés és Windows autostart."""
import json
import os
import sys
import winreg

_FROZEN = bool(getattr(sys, "frozen", False))
HERE = os.path.dirname(os.path.abspath(sys.executable)) if _FROZEN else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_BUNDLE = getattr(sys, "_MEIPASS", HERE)
APP_ENTRY = os.path.join(HERE, "app.py")
ASSETS = os.path.join(_BUNDLE, "assets")
PETS = os.path.join(HERE, "pets")          # kisállat-csomagok (pack.json + <irány>/<anim>.webp)

APP_VERSION = "1.2.2"
GITHUB_REPO = "farkasszte/macskattinto"

DEFAULT_CONFIG = {
    "size": 1.0,            # macska mérete (0.75 / 1.0 / 1.25 / 1.5)
    "visible": True,        # megjelenjen-e
    "hide_pointer": True,   # a rendszer nyílkurzorja rejtve (a macska van helyette)
    "marker": "paw",        # jelölő: "paw" (mancs), "dot" (pont), "arrow" (nyílkurzor)
    "marker_always": False, # jelölő állandóan a kurzornál (csak rejtett nyílnál)
    "pet": "orange",        # a kisállat-csomag id-ja (pets/<id>/)
    "hotkey": "Ctrl+Alt+C", # megjelenít/elrejt gyorsbillentyű (HOTKEYS lista)
    "hide_capture": False,  # elrejtés képernyőkép / képernyőmegosztás elől (WDA_EXCLUDEFROMCAPTURE)
    "drag_mode": "stretch", # húzáskor: "stretch" (nyújtózkodás) vagy "sit" (üljön és várjon)
    "rest_corner": False,   # sarokban pihenés mód (követés helyett a sarokban marad)
    "rest_pos": "br",       # melyik sarok: "tl", "tr", "bl", "br", "custom"
    "rest_custom": None,    # egyedi pozíció [x, y], ha rest_pos == "custom"
    "guard_mode": "stay",   # szöveg/átméretezés fölött: "stay" | "dodge" | "hide"
    "follow_dist": "near",  # követési távolság: "near" | "mid" | "far"
    "reduce_motion": False, # csökkentett mozgás (nincs spin/roll/purr és lebegő effekt)
}

SIZES = [0.75, 1.0, 1.25, 1.5]
MARKERS = [
    ("paw", "Mancs"),
    ("dot", "Pont"),
    ("arrow", "Nyíl"),
    ("laser", "Lézer"),
    ("yarn", "Gombolyag"),
    ("fish", "Halacska"),
]
DRAG_MODES = [("stretch", "Nyújtózkodás"), ("sit", "Üljön és várjon")]
REST_CORNERS = [("tl", "Bal f."), ("tr", "Jobb f."), ("bl", "Bal l."), ("br", "Jobb l."), ("custom", "Egyedi")]
GUARD_MODES = [("stay", "Marad"), ("dodge", "Félreáll"), ("hide", "Elbújik")]
FOLLOW_DISTS = [("near", "Közel"), ("mid", "Közepes"), ("far", "Távol")]
HOTKEYS = [("Ctrl+Alt+C", 0x0002 | 0x0001, ord("C")),
           ("Alt+Shift+C", 0x0001 | 0x0004, ord("C")),
           ("Ctrl+Alt+Shift+C", 0x0002 | 0x0001 | 0x0004, ord("C")),
           ("Nincs", 0, 0)]
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "Macskattintó"
LEGACY_RUN_NAME = "CatCursor"      # a régi név (váltáskor töröljük)


def _config_paths():
    """(local, appdata) config-útvonalak."""
    local = os.path.join(HERE, "config.json")
    base = os.environ.get("APPDATA")
    appdata = os.path.join(base, "Macskattinto", "config.json") if base else None
    return local, appdata


def _config_path(write=False):
    """A config helye: olvasásnál az APPDATA nyer, ha létezik és nem régebbi a helyinél
    (így írásvédett/Program Files helyi fájl melletti APPDATA-mentés is visszatöltődik)."""
    local, appdata = _config_paths()
    has_local = os.path.exists(local)
    has_app = bool(appdata and os.path.exists(appdata))
    if write:
        if has_local:
            return local
        if appdata:
            return appdata
        return local
    if has_app:
        if not has_local:
            return appdata
        try:
            if os.path.getmtime(appdata) >= os.path.getmtime(local):
                return appdata
        except OSError:
            pass
    return local


def _write_json_atomic(path, data):
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1, ensure_ascii=False)
        os.replace(tmp, path)
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def _sanitize_config(cfg):
    """A betöltött config mezők típus- és tartomány-ellenőrzése (sérült JSON ne döntse le az appot)."""
    out = dict(DEFAULT_CONFIG)
    if not isinstance(cfg, dict):
        return out
    raw_sz = cfg.get("size", out["size"])
    if not isinstance(raw_sz, bool):
        try:
            sz = float(raw_sz)
            if 0 < sz <= 4.0:
                out["size"] = sz
        except (TypeError, ValueError):
            pass
    for bk in ("visible", "hide_pointer", "marker_always", "hide_capture", "rest_corner", "reduce_motion"):
        if bk in cfg:
            out[bk] = bool(cfg[bk])
    valid_markers = {k for k, _ in MARKERS}
    if isinstance(cfg.get("marker"), str) and cfg["marker"] in valid_markers:
        out["marker"] = cfg["marker"]
    valid_drag = {k for k, _ in DRAG_MODES}
    if isinstance(cfg.get("drag_mode"), str) and cfg["drag_mode"] in valid_drag:
        out["drag_mode"] = cfg["drag_mode"]
    valid_corners = {k for k, _ in REST_CORNERS}
    if isinstance(cfg.get("rest_pos"), str) and cfg["rest_pos"] in valid_corners:
        out["rest_pos"] = cfg["rest_pos"]
    rc = cfg.get("rest_custom")
    if (isinstance(rc, (list, tuple)) and len(rc) == 2
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in rc)):
        out["rest_custom"] = [int(round(rc[0])), int(round(rc[1]))]
    valid_guards = {k for k, _ in GUARD_MODES}
    if isinstance(cfg.get("guard_mode"), str) and cfg["guard_mode"] in valid_guards:
        out["guard_mode"] = cfg["guard_mode"]
    valid_dists = {k for k, _ in FOLLOW_DISTS}
    if isinstance(cfg.get("follow_dist"), str) and cfg["follow_dist"] in valid_dists:
        out["follow_dist"] = cfg["follow_dist"]
    valid_hotkeys = {nm for nm, _m, _v in HOTKEYS}
    if isinstance(cfg.get("hotkey"), str) and cfg["hotkey"] in valid_hotkeys:
        out["hotkey"] = cfg["hotkey"]
    pet = cfg.get("pet")
    if isinstance(pet, str) and pet:
        out["pet"] = "orange" if pet == "blender" else pet
    elif isinstance(cfg.get("coat"), str) and cfg["coat"]:
        coat = cfg["coat"]
        out["pet"] = "orange" if coat == "blender" else coat
    return out


def load_config():
    try:
        with open(_config_path(), encoding="utf-8") as f:
            data = json.load(f)
        return _sanitize_config(data)
    except Exception:
        return dict(DEFAULT_CONFIG)


def save_config(cfg):
    """Atomikus mentés: előbb a helyi config.json (ha létezik), NTFS/read-only hiba
    esetén pedig APPDATA-ba (os.access helyett valódi íráskísérlettel)."""
    local, appdata = _config_paths()
    targets = []
    if os.path.exists(local):
        targets.append(local)
    if appdata and appdata not in targets:
        targets.append(appdata)
    if not targets:
        targets.append(local)
    for path in targets:
        try:
            _write_json_atomic(path, cfg)
            return
        except OSError:
            continue


def autostart_command():
    """„Indulás a Windows-zal”: fagyasztott exe esetén csak maga az exe, különben pythonw + app.py."""
    if _FROZEN:
        return '"{}"'.format(os.path.abspath(sys.executable))
    exe = sys.executable
    if os.path.basename(exe).lower() == "python.exe":
        pw = os.path.join(os.path.dirname(exe), "pythonw.exe")
        if os.path.exists(pw):
            exe = pw
    return '"{}" "{}"'.format(exe, APP_ENTRY)


def autostart_enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            for name in (RUN_NAME, LEGACY_RUN_NAME):
                try:
                    winreg.QueryValueEx(k, name)
                    return True
                except FileNotFoundError:
                    pass
        return False
    except OSError:
        return False


def system_dark_theme():
    """True, ha a Windows alkalmazás-témája sötét mód (AppsUseLightTheme == 0)."""
    try:
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as k:
            val, _t = winreg.QueryValueEx(k, "AppsUseLightTheme")
            return val == 0
    except OSError:
        return False


def set_autostart(on):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
        try:
            winreg.DeleteValue(k, LEGACY_RUN_NAME)      # a régi nevű bejegyzés törlése
        except FileNotFoundError:
            pass
        if on:
            winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, autostart_command())
        else:
            try:
                winreg.DeleteValue(k, RUN_NAME)
            except FileNotFoundError:
                pass

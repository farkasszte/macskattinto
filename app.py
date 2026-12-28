# -*- coding: utf-8 -*-
"""Macskattintó – asztali macska-kurzor (Windows, csak ctypes + Pillow).

Vékony belépési pont és kompatibilitási re-export a `macskattinto` csomaghoz.
Indítás:  pythonw app.py    (vagy a run.bat)
Kilépés:  tálcaikon jobb klikk -> Kilépés, vagy Ctrl+Alt+C (megjelenít/elrejt)
"""
from macskattinto import (
    ASSETS,
    DEFAULT_CONFIG,
    HOTKEYS,
    MARKERS,
    PETS,
    SIZES,
    App,
    Brain,
    LayeredWindow,
    Marker,
    Panel,
    Press,
    Sprites,
    main,
    premul_bgra,
    system_arrow,
)
from macskattinto.config import (
    HERE,
    _config_path,
    autostart_command,
    autostart_enabled,
    load_config,
    save_config,
    set_autostart,
)
from macskattinto.win32 import (
    MSG,
    WNDPROC,
    gdi32,
    hide_system_cursor,
    monitor_dpi_scale,
    monitor_handle,
    monitor_refresh,
    restore_cursors,
    single_instance,
    system_dpi_scale,
    user32,
)

__all__ = [
    "ASSETS",
    "DEFAULT_CONFIG",
    "HERE",
    "HOTKEYS",
    "MARKERS",
    "MSG",
    "PETS",
    "SIZES",
    "WNDPROC",
    "App",
    "Brain",
    "LayeredWindow",
    "Marker",
    "Panel",
    "Press",
    "Sprites",
    "_config_path",
    "autostart_command",
    "autostart_enabled",
    "gdi32",
    "hide_system_cursor",
    "load_config",
    "main",
    "monitor_dpi_scale",
    "monitor_handle",
    "monitor_refresh",
    "premul_bgra",
    "restore_cursors",
    "save_config",
    "set_autostart",
    "single_instance",
    "system_arrow",
    "system_dpi_scale",
    "user32",
]

if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""Win32 ctypes-kötések, monitor/DPI lekérdezés, kurzor-kezelés és LayeredWindow."""
import ctypes
import os
from collections import OrderedDict
from ctypes import wintypes
from PIL import Image

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WPARAM = ctypes.c_size_t
LPARAM = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, WPARAM, LPARAM)
HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, WPARAM, LPARAM)
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, LPARAM)

WM_DESTROY = 0x0002
WM_CLOSE = 0x0010         # a window zárása (a futó példány leállításához külső PostMessage-val is)
WM_ENDSESSION = 0x0016    # Windows kijelentkezés / leállítás: kurzor visszaállítása
WM_SETCURSOR = 0x0020     # a beállítás-panelen a kurzor pontos vezérlése
WM_NULL = 0x0000
WM_HOTKEY = 0x0312
WM_APP = 0x8000
WM_TRAY = WM_APP + 1
WM_APP_TICK = WM_APP + 2
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_RBUTTONDOWN = 0x0204
WM_RBUTTONUP = 0x0205
WM_MBUTTONDOWN = 0x0207
WM_MBUTTONUP = 0x0208
WM_MOUSEWHEEL = 0x020A
WM_LBUTTONDBLCLK = 0x0203
WM_CONTEXTMENU = 0x007B

TICK_HZ = 60              # alap ütem; a valódi a monitor frissítése (pl. 240)
DIB_CACHE = 6             # LayeredWindow: ennyi (w, h)-hoz tartozó DIB maradjon meg

WH_MOUSE_LL = 14
WS_POPUP = 0x80000000
WS_CAPTION = 0x00C00000
GWL_STYLE = -16
GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000
SW_SHOWNOACTIVATE = 4
SW_HIDE = 0
HWND_TOPMOST = -1
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_NOOWNERZORDER = 0x0200
SWP_NOSENDCHANGING = 0x0400
ULW_ALPHA = 2
AC_SRC_OVER = 0
AC_SRC_ALPHA = 1
BI_RGB = 0
MOD_NOREPEAT = 0x4000

NIM_ADD = 0
NIM_DELETE = 2
NIF_MESSAGE = 0x01
NIF_ICON = 0x02
NIF_TIP = 0x04
IMAGE_ICON = 1
LR_LOADFROMFILE = 0x0010
SM_CXSMICON = 49
SM_CYSMICON = 50
SM_SWAPBUTTON = 23
MF_STRING = 0x0000
MF_CHECKED = 0x0008
MF_UNCHECKED = 0x0000
MF_SEPARATOR = 0x0800
TPM_RETURNCMD = 0x0100
TPM_RIGHTBUTTON = 0x0002
TPM_NONOTIFY = 0x0080
SPI_SETCURSORS = 0x0057
OCR_NORMAL = 32512
OCR_IBEAM = 32513
OCR_HAND = 32649
OCR_WAIT = 32514
OCR_CROSS = 32515
OCR_UP = 32516
OCR_SIZENWSE = 32642
OCR_SIZENESW = 32643
OCR_SIZEWE = 32644
OCR_SIZENS = 32645
OCR_SIZEALL = 32646
OCR_NO = 32648
OCR_APPSTARTING = 32650
OCR_HELP = 32651
_SYSTEM_CURSOR_IDS = (
    OCR_WAIT, OCR_CROSS, OCR_UP, OCR_SIZENWSE, OCR_SIZENESW,
    OCR_SIZEWE, OCR_SIZENS, OCR_SIZEALL, OCR_NO, OCR_APPSTARTING, OCR_HELP,
)
CURSOR_SHOWING = 0x00000001
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_HIDDEN_CURSOR_IDS = (OCR_NORMAL, OCR_IBEAM, OCR_HAND)
_SHELL_OVERLAY_CLASSES = frozenset((
    "MultitaskingViewFrame",                # Win10/11 Task View (Win+Tab) / Alt+Tab
    "XamlExplorerHostIslandWindow",         # Win11 Task View / Alt+Tab / Snap / Shell islands
    "TaskSwitcherWnd",                      # Klasszikus Alt+Tab
    "ForegroundStaging",                    # Win10/11 Task View átmeneti ablak
    "TopLevelWindowForOverflowXamlIsland",  # Win11 tálca túlcsordulás
    "NotifyIconOverflowWindow",             # Tálca ikon-túlcsordulás
    "ControlCenterWindow",                  # Win11 Gyorsbeállítások / Értesítési központ
    "Microsoft-Windows-SnipperToolbar",     # Win10/11 Képmetsző eszköztár
    "Microsoft-Windows-SnipperCaptureForm", # Win10/11 Képmetsző kijelölő-felület
))
_SHELL_OVERLAY_PROCS = frozenset((
    "startmenuexperiencehost.exe",
    "searchhost.exe",
    "searchapp.exe",
    "shellexperiencehost.exe",
    "shellhost.exe",                        # Win11 24H2/25H2 Értesítések / Naptár / Gyorsbeállítások
    "textinputhost.exe",                    # Win+V vágólap, Win+. emoji panel
    "screenclippinghost.exe",               # Win+Shift+S / PrtSc képernyőmetsző overlay
))
WDA_NONE = 0x00000000
WDA_EXCLUDEFROMCAPTURE = 0x00000011
VK_LBUTTON = 0x01
VK_RBUTTON = 0x02
VK_MBUTTON = 0x04
VK_SHIFT = 0x10
VK_SNAPSHOT = 0x2C
VK_LWIN = 0x5B
VK_RWIN = 0x5C
DWMWA_CLOAKED = 14
_CAPTURE_PROCS = frozenset(("screenclippinghost.exe", "snippingtool.exe"))


class POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


class CURSORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("hCursor", wintypes.HANDLE), ("ptScreenPos", POINT)]


class SIZE(ctypes.Structure):
    _fields_ = [("cx", wintypes.LONG), ("cy", wintypes.LONG)]


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD), ("szDevice", wintypes.WCHAR * 32)]


class DEVMODEW(ctypes.Structure):
    _fields_ = [("dmDeviceName", wintypes.WCHAR * 32),
                ("dmSpecVersion", wintypes.WORD), ("dmDriverVersion", wintypes.WORD),
                ("dmSize", wintypes.WORD), ("dmDriverExtra", wintypes.WORD),
                ("dmFields", wintypes.DWORD),
                ("dmPositionX", ctypes.c_long), ("dmPositionY", ctypes.c_long),
                ("dmDisplayOrientation", wintypes.DWORD), ("dmDisplayFixedOutput", wintypes.DWORD),
                ("dmColor", ctypes.c_short), ("dmDuplex", ctypes.c_short), ("dmYResolution", ctypes.c_short),
                ("dmTTOption", ctypes.c_short), ("dmCollate", ctypes.c_short),
                ("dmFormName", wintypes.WCHAR * 32), ("dmLogPixels", wintypes.WORD),
                ("dmBitsPerPel", wintypes.DWORD), ("dmPelsWidth", wintypes.DWORD),
                ("dmPelsHeight", wintypes.DWORD),
                ("dmDisplayFlags", wintypes.DWORD), ("dmDisplayFrequency", wintypes.DWORD),
                ("dmICMMethod", wintypes.DWORD), ("dmICMIntent", wintypes.DWORD),
                ("dmMediaType", wintypes.DWORD), ("dmDitherType", wintypes.DWORD),
                ("dmReserved1", wintypes.DWORD), ("dmReserved2", wintypes.DWORD),
                ("dmPanningWidth", wintypes.DWORD), ("dmPanningHeight", wintypes.DWORD)]


class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [("BlendOp", ctypes.c_ubyte), ("BlendFlags", ctypes.c_ubyte),
                ("SourceConstantAlpha", ctypes.c_ubyte), ("AlphaFormat", ctypes.c_ubyte)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG),
                ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD)]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 3)]


class ICONINFO(ctypes.Structure):
    _fields_ = [("fIcon", wintypes.BOOL), ("xHotspot", wintypes.DWORD),
                ("yHotspot", wintypes.DWORD), ("hbmMask", wintypes.HBITMAP),
                ("hbmColor", wintypes.HBITMAP)]


class CUR_BITMAP(ctypes.Structure):       # a GetObjectW(GDI BITMAP) structja
    _fields_ = [("bmType", wintypes.LONG), ("bmWidth", wintypes.LONG),
                ("bmHeight", wintypes.LONG), ("bmWidthBytes", wintypes.LONG),
                ("bmPlanes", wintypes.WORD), ("bmBitsPixel", wintypes.WORD),
                ("bmBits", ctypes.c_void_p)]


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("style", wintypes.UINT),
                ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE),
                ("hIcon", wintypes.HICON), ("hCursor", wintypes.HANDLE),
                ("hbrBackground", wintypes.HBRUSH), ("lpszMenuName", wintypes.LPCWSTR),
                ("lpszClassName", wintypes.LPCWSTR), ("hIconSm", wintypes.HICON)]


class MSG(ctypes.Structure):
    _fields_ = [("hwnd", wintypes.HWND), ("message", wintypes.UINT),
                ("wParam", WPARAM), ("lParam", LPARAM), ("time", wintypes.DWORD),
                ("pt", POINT)]


class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("pt", POINT), ("mouseData", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND),
                ("uID", wintypes.UINT), ("uFlags", wintypes.UINT),
                ("uCallbackMessage", wintypes.UINT), ("hIcon", wintypes.HICON),
                ("szTip", wintypes.WCHAR * 128), ("dwState", wintypes.DWORD),
                ("dwStateMask", wintypes.DWORD), ("szInfo", wintypes.WCHAR * 256),
                ("uVersion", wintypes.UINT), ("szInfoTitle", wintypes.WCHAR * 64),
                ("dwInfoFlags", wintypes.DWORD), ("guidItem", ctypes.c_byte * 16),
                ("hBalloonIcon", wintypes.HICON)]


def _setup_prototypes():
    user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, WPARAM, LPARAM]
    user32.DefWindowProcW.restype = LRESULT
    user32.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEXW)]
    user32.RegisterClassExW.restype = wintypes.ATOM
    user32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR,
                                       wintypes.DWORD, ctypes.c_int, ctypes.c_int,
                                       ctypes.c_int, ctypes.c_int, wintypes.HWND,
                                       wintypes.HMENU, wintypes.HINSTANCE, ctypes.c_void_p]
    user32.CreateWindowExW.restype = wintypes.HWND
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_int, ctypes.c_int, wintypes.UINT]
    user32.GetMessageW.argtypes = [ctypes.POINTER(MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
    user32.GetMessageW.restype = ctypes.c_int
    user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
    user32.GetAsyncKeyState.restype = ctypes.c_short
    user32.MonitorFromPoint.argtypes = [POINT, wintypes.DWORD]
    user32.MonitorFromPoint.restype = ctypes.c_void_p
    user32.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    user32.GetMonitorInfoW.restype = wintypes.BOOL
    user32.EnumDisplaySettingsW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_void_p]
    user32.EnumDisplaySettingsW.restype = wintypes.BOOL
    user32.UpdateLayeredWindow.argtypes = [wintypes.HWND, wintypes.HDC, ctypes.POINTER(POINT),
                                           ctypes.POINTER(SIZE), wintypes.HDC,
                                           ctypes.POINTER(POINT), wintypes.DWORD,
                                           ctypes.POINTER(BLENDFUNCTION), wintypes.DWORD]
    user32.UpdateLayeredWindow.restype = wintypes.BOOL
    user32.GetCursorPos.argtypes = [ctypes.POINTER(POINT)]
    user32.GetCursorInfo.argtypes = [ctypes.POINTER(CURSORINFO)]
    user32.GetCursorInfo.restype = wintypes.BOOL
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetClassNameW.restype = ctypes.c_int
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.EnumWindows.argtypes = [WNDENUMPROC, LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.GetWindowRect.restype = wintypes.BOOL
    user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetWindowLongW.restype = ctypes.c_long
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD,
                                                    wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
    kernel32.GetModuleHandleW.restype = wintypes.HMODULE
    user32.TranslateMessage.argtypes = [ctypes.POINTER(MSG)]
    user32.DispatchMessageW.argtypes = [ctypes.POINTER(MSG)]
    user32.DispatchMessageW.restype = LRESULT
    user32.PostQuitMessage.argtypes = [ctypes.c_int]
    user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
    user32.SetWindowsHookExW.restype = wintypes.HHOOK
    user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, WPARAM, LPARAM]
    user32.CallNextHookEx.restype = LRESULT
    user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
    user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
    user32.RegisterHotKey.restype = wintypes.BOOL
    user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
                                  ctypes.c_int, ctypes.c_int, wintypes.UINT]
    user32.LoadImageW.restype = wintypes.HANDLE
    user32.DestroyIcon.argtypes = [wintypes.HICON]
    user32.DestroyIcon.restype = wintypes.BOOL
    user32.LoadCursorW.argtypes = [wintypes.HINSTANCE, ctypes.c_void_p]
    user32.LoadCursorW.restype = wintypes.HANDLE
    user32.SetCursor.argtypes = [wintypes.HANDLE]
    user32.SetCursor.restype = wintypes.HANDLE
    user32.LoadCursorFromFileW.argtypes = [wintypes.LPCWSTR]
    user32.LoadCursorFromFileW.restype = wintypes.HANDLE
    user32.DestroyCursor.argtypes = [wintypes.HANDLE]
    user32.DestroyCursor.restype = wintypes.BOOL
    user32.CopyIcon.argtypes = [wintypes.HANDLE]
    user32.CopyIcon.restype = wintypes.HICON
    user32.GetIconInfo.argtypes = [wintypes.HICON, ctypes.POINTER(ICONINFO)]
    user32.GetIconInfo.restype = wintypes.BOOL
    user32.DestroyWindow.argtypes = [wintypes.HWND]
    user32.DestroyWindow.restype = wintypes.BOOL
    if hasattr(user32, "SetWindowDisplayAffinity"):
        user32.SetWindowDisplayAffinity.argtypes = [wintypes.HWND, wintypes.DWORD]
        user32.SetWindowDisplayAffinity.restype = wintypes.BOOL
    gdi32.GetObjectW.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p]
    gdi32.GetObjectW.restype = ctypes.c_int
    gdi32.GetDIBits.argtypes = [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT,
                                ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT]
    gdi32.GetDIBits.restype = ctypes.c_int
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    user32.CreatePopupMenu.restype = wintypes.HMENU
    user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
    user32.AppendMenuW.restype = wintypes.BOOL
    user32.TrackPopupMenu.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int,
                                      ctypes.c_int, wintypes.HWND, ctypes.c_void_p]
    user32.TrackPopupMenu.restype = wintypes.UINT
    user32.DestroyMenu.argtypes = [wintypes.HMENU]
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, WPARAM, LPARAM]
    user32.PostMessageW.restype = wintypes.BOOL
    user32.GetSystemMetrics.argtypes = [ctypes.c_int]
    user32.SetSystemCursor.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    user32.CreateCursor.argtypes = [wintypes.HINSTANCE, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p]
    user32.CreateCursor.restype = wintypes.HANDLE
    user32.SystemParametersInfoW.argtypes = [wintypes.UINT, wintypes.UINT, ctypes.c_void_p,
                                             wintypes.UINT]
    if hasattr(user32, "SetProcessDpiAwarenessContext"):
        user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        user32.SetProcessDpiAwarenessContext.restype = wintypes.BOOL
    gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
    gdi32.CreateCompatibleDC.restype = wintypes.HDC
    gdi32.CreateDIBSection.argtypes = [wintypes.HDC, ctypes.POINTER(BITMAPINFO), wintypes.UINT,
                                       ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE,
                                       wintypes.DWORD]
    gdi32.CreateDIBSection.restype = wintypes.HBITMAP
    gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
    gdi32.SelectObject.restype = wintypes.HGDIOBJ
    gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    gdi32.DeleteDC.argtypes = [wintypes.HDC]
    gdi32.GetDeviceCaps.argtypes = [wintypes.HDC, ctypes.c_int]
    shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
    user32.GetDC.argtypes = [wintypes.HWND]
    user32.GetDC.restype = wintypes.HDC
    user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    user32.SetProcessDPIAware.restype = wintypes.BOOL
    user32.MessageBoxW.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.UINT]
    user32.MessageBoxW.restype = ctypes.c_int


_setup_prototypes()
HINST = kernel32.GetModuleHandleW(None)


def enable_dpi_awareness():
    try:
        # PER_MONITOR_AWARE_V2 = -4
        if not user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            user32.SetProcessDPIAware()
    except Exception:
        pass


def system_dpi_scale():
    hdc = user32.GetDC(None)
    try:
        dpi = gdi32.GetDeviceCaps(hdc, 88)  # LOGPIXELSX
        if dpi:
            return dpi / 96.0
    finally:
        if hdc:
            user32.ReleaseDC(None, hdc)
    return 1.0


def monitor_refresh(x, y):
    """Az (x, y) pont alatti monitor frissítési frekvenciája Hz-ben (fallback TICK_HZ)."""
    try:
        hm = user32.MonitorFromPoint(POINT(int(x), int(y)), 2)   # MONITOR_DEFAULTTONEAREST
        mi = MONITORINFOEXW()
        mi.cbSize = ctypes.sizeof(mi)
        if hm and user32.GetMonitorInfoW(hm, ctypes.byref(mi)):
            dm = DEVMODEW()
            dm.dmSize = ctypes.sizeof(DEVMODEW)
            if user32.EnumDisplaySettingsW(mi.szDevice, 0xFFFFFFFF, ctypes.byref(dm)):  # ENUM_CURRENT_SETTINGS
                hz = int(dm.dmDisplayFrequency)
                if hz >= 30:
                    return float(min(500, hz))
    except Exception:
        pass
    return float(TICK_HZ)


def monitor_handle(x, y):
    """A pont alatti monitor handle-je (MONITOR_DEFAULTTONEAREST) vagy None."""
    try:
        return user32.MonitorFromPoint(POINT(int(x), int(y)), 2) or None
    except Exception:
        return None


def monitor_rect(x, y):
    """A pont alatti monitor teljes területe tálcával együtt (left, top, right, bottom)."""
    try:
        hm = monitor_handle(x, y)
        if hm:
            mi = MONITORINFOEXW()
            mi.cbSize = ctypes.sizeof(mi)
            if user32.GetMonitorInfoW(hm, ctypes.byref(mi)):
                r = mi.rcMonitor
                return int(r.left), int(r.top), int(r.right), int(r.bottom)
    except Exception:
        pass
    return 0, 0, 1920, 1080


def monitor_work_area(x, y):
    """A pont alatti monitor munkaterülete (left, top, right, bottom); fallback: 1920x1080."""
    try:
        hm = monitor_handle(x, y)
        if hm:
            mi = MONITORINFOEXW()
            mi.cbSize = ctypes.sizeof(mi)
            if user32.GetMonitorInfoW(hm, ctypes.byref(mi)):
                r = mi.rcWork
                return int(r.left), int(r.top), int(r.right), int(r.bottom)
    except Exception:
        pass
    return 0, 0, 1920, 1080


def monitor_dpi_scale(x, y):
    """A pont alatti monitor DPI-skálája (96 DPI = 1.0); fallback: system_dpi_scale()."""
    try:
        hm = monitor_handle(x, y)
        if hm:
            try:
                fn = ctypes.WinDLL("shcore", use_last_error=True).GetDpiForMonitor
            except Exception:
                fn = None
            if fn is not None:
                fn.argtypes = [ctypes.c_void_p, ctypes.c_int,
                               ctypes.POINTER(wintypes.UINT), ctypes.POINTER(wintypes.UINT)]
                fn.restype = ctypes.c_long
                dx = wintypes.UINT()
                dy = wintypes.UINT()
                if fn(hm, 0, ctypes.byref(dx), ctypes.byref(dy)) == 0 and dx.value:
                    return dx.value / 96.0
    except Exception:
        pass
    return system_dpi_scale()


def _cursor_image(hcur):
    """Kurzor-handle -> (RGBA kép, hotspot arány) vagy None. Minden ideiglenes handle elengedve."""
    hicon = None
    ii = ICONINFO()
    hdc = None
    try:
        if not hcur:
            return None
        hicon = user32.CopyIcon(hcur)
        if not hicon or not user32.GetIconInfo(hicon, ctypes.byref(ii)):
            return None
        if not ii.hbmColor:
            return None
        bm = CUR_BITMAP()
        if not gdi32.GetObjectW(ii.hbmColor, ctypes.sizeof(bm), ctypes.byref(bm)):
            return None
        w, h = int(bm.bmWidth), int(bm.bmHeight)
        if w < 8 or h < 8:
            return None
        bih = BITMAPINFOHEADER()
        bih.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bih.biWidth = w
        bih.biHeight = -h
        bih.biPlanes = 1
        bih.biBitCount = 32
        buf = (ctypes.c_ubyte * (w * h * 4))()
        hdc = user32.GetDC(None)
        if not hdc:
            return None
        if gdi32.GetDIBits(hdc, ii.hbmColor, 0, h, buf, ctypes.byref(bih), 0) != h:
            return None
        im = Image.frombuffer("RGBA", (w, h), bytes(buf), "raw", "BGRA", 0, 1).copy()
        return im, (ii.xHotspot / float(w), ii.yHotspot / float(h))
    except Exception:
        return None
    finally:
        if hdc:
            user32.ReleaseDC(None, hdc)
        if ii.hbmColor:
            gdi32.DeleteObject(ii.hbmColor)
        if ii.hbmMask:
            gdi32.DeleteObject(ii.hbmMask)
        if hicon:
            user32.DestroyIcon(hicon)


def _system_cursor(ocr_id, fallback_name):
    """Rendszerkurzor képe (RGBA) és hotspotja arányban (0..1), opcionális Cursors/*.cur tartalékkal."""
    got = None
    try:
        # a megosztott rendszerkurzort NEM szabad DestroyCursor-ral elengedni
        got = _cursor_image(user32.LoadCursorW(None, ctypes.c_void_p(ocr_id)))
        if got is None and fallback_name:
            cur = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "Cursors", fallback_name)
            if os.path.exists(cur):
                hcur = user32.LoadCursorFromFileW(cur)
                try:
                    got = _cursor_image(hcur)
                finally:
                    if hcur:
                        user32.DestroyCursor(hcur)
    except Exception:
        got = None
    if got is not None:
        return got
    return None, (0.0, 0.0)


def system_arrow():
    """A nyílkurzor képe (RGBA) és hotspotja arányban (0..1) — futásidőben, a gépről.

    Először a mostani kurzortémát (LoadCursorW(IDC_ARROW)), ha az épp el van rejtve
    (pl. a saját SetSystemCursor-unk), akkor a Windows alap nyilát
    (a Windows Cursors mappájában lévő aero_arrow.cur), végül None → ilyenkor assets/arrow.png a tartalék."""
    return _system_cursor(OCR_NORMAL, "aero_arrow.cur")


def system_hand():
    """A mutató kéz kurzor képe (RGBA) és hotspotja arányban (0..1) — futásidőben, a gépről."""
    return _system_cursor(OCR_HAND, "aero_link.cur")


_CURSOR_CACHE = {}


def _cursor_table():
    """A szabványos Windows kurzor-handle-ek egyszeri cache-e a gyors cursor_kind()-hez."""
    if not _CURSOR_CACHE:
        for cid in (OCR_NORMAL, OCR_HAND, OCR_IBEAM) + _SYSTEM_CURSOR_IDS:
            h = user32.LoadCursorW(None, ctypes.c_void_p(cid))
            if h:
                _CURSOR_CACHE[cid] = h
    return _CURSOR_CACHE


def cursor_kind():
    """Az aktív rendszerkurzor típusa: 'arrow' | 'ibeam' | 'hand' | 'system' | 'custom' | 'hidden'."""
    try:
        ci = CURSORINFO()
        ci.cbSize = ctypes.sizeof(ci)
        if not user32.GetCursorInfo(ctypes.byref(ci)):
            return "arrow"
        if not (ci.flags & CURSOR_SHOWING) or not ci.hCursor:
            return "hidden"
        h = ci.hCursor
        tbl = _cursor_table()
        if h == tbl.get(OCR_NORMAL):
            return "arrow"
        if h == tbl.get(OCR_HAND):
            return "hand"
        if h == tbl.get(OCR_IBEAM):
            return "ibeam"
        for cid in _SYSTEM_CURSOR_IDS:
            if h == tbl.get(cid):
                return "system"
        return "custom"
    except Exception:
        return "arrow"


def _hwnd_exe_name(hwnd):
    """A megadott ablak folyamatának kisbetűs fájlneve (pl. 'screenclippinghost.exe') vagy ''."""
    pid = wintypes.DWORD(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return ""
    hp = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not hp:
        return ""
    try:
        pbuf = ctypes.create_unicode_buffer(260)
        sz = wintypes.DWORD(260)
        if kernel32.QueryFullProcessImageNameW(hp, 0, pbuf, ctypes.byref(sz)):
            return os.path.basename(pbuf.value).lower()
    finally:
        kernel32.CloseHandle(hp)
    return ""


def _is_cloaked(hwnd):
    try:
        dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)
        dwmapi.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD,
                                                ctypes.c_void_p, wintypes.DWORD]
        dwmapi.DwmGetWindowAttribute.restype = ctypes.c_long
        val = wintypes.DWORD(0)
        if dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, ctypes.byref(val), ctypes.sizeof(val)) == 0:
            return val.value != 0
    except Exception:
        pass
    return False


def is_capture_hotkey_down():
    """True, ha épp a Win+Shift+S vagy a PrtSc képernyőkép-billentyű van lenyomva."""
    try:
        if user32.GetAsyncKeyState(VK_SNAPSHOT) & 0x8000:
            return True
        win_down = bool((user32.GetAsyncKeyState(VK_LWIN) & 0x8000)
                        or (user32.GetAsyncKeyState(VK_RWIN) & 0x8000))
        if win_down and (user32.GetAsyncKeyState(VK_SHIFT) & 0x8000) \
                and (user32.GetAsyncKeyState(ord("S")) & 0x8000):
            return True
    except Exception:
        pass
    return False


def has_visible_capture_overlay():
    """True, ha látható, nem elfedett ScreenClippingHost ablak vagy teljesképernyős SnippingTool overlay fut."""
    found = False

    def _cb(hwnd, _lp):
        nonlocal found
        try:
            if not user32.IsWindowVisible(hwnd):
                return True
            rc = wintypes.RECT()
            if not user32.GetWindowRect(hwnd, ctypes.byref(rc)):
                return True
            w, h = rc.right - rc.left, rc.bottom - rc.top
            if w < 120 or h < 40:
                return True
            exe = _hwnd_exe_name(hwnd)
            if exe not in _CAPTURE_PROCS:
                return True
            if _is_cloaked(hwnd):
                return True
            if exe == "screenclippinghost.exe":
                found = True
                return False
            # SnippingTool.exe: a normal/maximalizált szerkesztőablakot NE keverjük össze a rögzítő overlay-jel!
            # Valódi rögzítő overlay = keret nélküli, WS_EX_TOPMOST, teljes monitor (tálcával együtt).
            style = user32.GetWindowLongW(hwnd, GWL_STYLE)
            exstyle = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            if (style & WS_CAPTION) or not (exstyle & WS_EX_TOPMOST):
                return True
            ml, mt, mr, mb = monitor_rect((rc.left + rc.right) // 2, (rc.top + rc.bottom) // 2)
            if rc.left <= ml + 2 and rc.top <= mt + 2 and rc.right >= mr - 2 and rc.bottom >= mb - 2:
                found = True
                return False
        except Exception:
            pass
        return True

    try:
        cb = WNDENUMPROC(_cb)
        user32.EnumWindows(cb, 0)
    except Exception:
        pass
    return found


_TRAY_OVERFLOW_CLASSES = frozenset((
    "TopLevelWindowForOverflowXamlIsland",  # Win11 tálca túlcsordulás
    "NotifyIconOverflowWindow",             # Tálca ikon-túlcsordulás
))


def is_capture_active():
    """True, ha képernyőkép-készítő (Win+Shift+S / PrtSc / ScreenClippingHost / teljesképernyős SnippingTool) aktív."""
    try:
        if is_capture_hotkey_down():
            return True
        fg = user32.GetForegroundWindow()
        if fg:
            buf = ctypes.create_unicode_buffer(64)
            if user32.GetClassNameW(fg, buf, 64) > 0 and buf.value in (
                "Microsoft-Windows-SnipperToolbar",
                "Microsoft-Windows-SnipperCaptureForm",
            ):
                return True
            if _hwnd_exe_name(fg) == "screenclippinghost.exe":
                return True
        if has_visible_capture_overlay():
            return True
    except Exception:
        pass
    return False


def is_shell_overlay_active(ignore_tray_overflow=False):
    """True, ha olyan rendszerfelület (Win+Tab, Alt+Tab, Start, Keresés, Gyorsbeállítások,
    Win+Shift+S Képmetsző) van elöl, amely elfedi a macskát — ilyenkor visszaadjuk az irányítást a Windowsnak."""
    try:
        if is_capture_active():
            return True
        fg = user32.GetForegroundWindow()
        if fg:
            buf = ctypes.create_unicode_buffer(64)
            if user32.GetClassNameW(fg, buf, 64) > 0:
                cls = buf.value
                if cls in _SHELL_OVERLAY_CLASSES:
                    if not (ignore_tray_overflow and cls in _TRAY_OVERFLOW_CLASSES):
                        return True
            if _hwnd_exe_name(fg) in _SHELL_OVERLAY_PROCS:
                return True
    except Exception:
        pass
    return False


HIDDEN_CURSOR = False


def restore_cursors():
    global HIDDEN_CURSOR
    if HIDDEN_CURSOR:
        user32.SystemParametersInfoW(SPI_SETCURSORS, 0, None, 0)
        HIDDEN_CURSOR = False


def hide_system_cursor(hide):
    """A rendszer nyíl-, írási (I-beam) és mutató kéz kurzorját átlátszóra cseréli (vagy visszaállítja)."""
    global HIDDEN_CURSOR
    if hide == HIDDEN_CURSOR:
        return
    if hide:
        # minden kurzor-ID saját 1x1 átlátszó kurzort kap (SetSystemCursor átveszi a tulajdonjogot)
        and_mask = ctypes.c_byte(-1)
        xor_mask = ctypes.c_byte(0)
        ok_any = False
        for cid in _HIDDEN_CURSOR_IDS:
            hcur = user32.CreateCursor(HINST, 0, 0, 1, 1,
                                       ctypes.byref(and_mask), ctypes.byref(xor_mask))
            if hcur:
                if user32.SetSystemCursor(hcur, cid):
                    ok_any = True
                else:
                    user32.DestroyCursor(hcur)
        if ok_any:
            HIDDEN_CURSOR = True
    else:
        restore_cursors()


_SINGLE_MUTEX = None


def single_instance(name="Local\\Macskattinto"):
    """Egypéldány-őr (named mutex): ha már fut egy példány, False."""
    global _SINGLE_MUTEX
    try:
        kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
        kernel32.CreateMutexW.restype = wintypes.HANDLE
        ctypes.set_last_error(0)
        h = kernel32.CreateMutexW(None, False, name)
        if not h:
            return True
        if ctypes.get_last_error() == 183:      # ERROR_ALREADY_EXISTS
            kernel32.CloseHandle(wintypes.HANDLE(h))
            return False
        _SINGLE_MUTEX = h
    except Exception:
        pass
    return True


def cursor_pos():
    pt = POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


class LayeredWindow:
    """Átlátszó, mindig felül lévő ablak UpdateLayeredWindow-val (alapból kattintás-átengedő)."""

    EX_STYLE = WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE

    def __init__(self, cls_name, w, h, x, y, click_through=True):
        self.w, self.h = w, h
        ex = self.EX_STYLE if click_through else (self.EX_STYLE & ~WS_EX_TRANSPARENT)
        self.hwnd = user32.CreateWindowExW(ex, cls_name, "Macskattintó", WS_POPUP,
                                           int(x), int(y), int(w), int(h),
                                           None, None, HINST, None)
        if not self.hwnd:
            raise ctypes.WinError(ctypes.get_last_error())
        self._dibs = OrderedDict()
        self._use_dib(w, h)
        user32.SetWindowPos(self.hwnd, wintypes.HWND(HWND_TOPMOST), 0, 0, 0, 0,
                            SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
        user32.ShowWindow(self.hwnd, SW_SHOWNOACTIVATE)
        self.visible = True

    @staticmethod
    def _dib(w, h):
        bmi = BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = w
        bmi.bmiHeader.biHeight = -h
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = BI_RGB
        bits = ctypes.c_void_p()
        hdc = gdi32.CreateCompatibleDC(None)
        hbmp = gdi32.CreateDIBSection(hdc, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
        gdi32.SelectObject(hdc, hbmp)
        return hdc, hbmp, bits

    def _use_dib(self, w, h):
        """A (w, h)-hoz tartozó DIB (kis cache: a marker pop-animáció méretei újrahasznosulnak)."""
        key = (w, h)
        ent = self._dibs.get(key)
        if ent is None:
            ent = self._dib(w, h)
            self._dibs[key] = ent
            while len(self._dibs) > DIB_CACHE:
                _k, (hdc, hbmp, _b) = self._dibs.popitem(last=False)
                gdi32.DeleteDC(hdc)
                gdi32.DeleteObject(hbmp)
        else:
            self._dibs.move_to_end(key)
        self.w, self.h = w, h
        self.hdc, self.hbmp, self.bits = ent

    def blit(self, w, h, data, x, y):
        if (w, h) != (self.w, self.h):
            self._use_dib(w, h)
        ctypes.memmove(self.bits, data, len(data))
        pt = POINT(int(x), int(y))
        sz = SIZE(w, h)
        src = POINT(0, 0)
        bf = BLENDFUNCTION(AC_SRC_OVER, 0, 255, AC_SRC_ALPHA)
        user32.UpdateLayeredWindow(self.hwnd, None, ctypes.byref(pt), ctypes.byref(sz),
                                   self.hdc, ctypes.byref(src), 0, ctypes.byref(bf), ULW_ALPHA)

    def show(self):
        if self.hwnd and not self.visible:
            user32.ShowWindow(self.hwnd, SW_SHOWNOACTIVATE)
            self.visible = True

    def hide(self):
        if self.hwnd and self.visible:
            user32.ShowWindow(self.hwnd, SW_HIDE)
            self.visible = False

    def set_exclude_capture(self, exclude):
        """Windows 10/11: elrejtés képernyőkép és képernyőmegosztás elől (WDA_EXCLUDEFROMCAPTURE)."""
        if self.hwnd and hasattr(user32, "SetWindowDisplayAffinity"):
            try:
                user32.SetWindowDisplayAffinity(
                    self.hwnd, WDA_EXCLUDEFROMCAPTURE if exclude else WDA_NONE
                )
            except Exception:
                pass

    def destroy(self):
        """Az ablak és a hozzá tartozó GDI-készletek elengedése (kilépésnél)."""
        try:
            for hdc, hbmp, _b in list(self._dibs.values()):
                gdi32.DeleteDC(hdc)
                gdi32.DeleteObject(hbmp)
            self._dibs.clear()
        except Exception:
            pass
        try:
            if self.hwnd:
                user32.DestroyWindow(self.hwnd)
        except Exception:
            pass
        self.hwnd = None
        self.hdc = self.hbmp = self.bits = None
        self.visible = False

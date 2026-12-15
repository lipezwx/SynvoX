"""
Windows-only window effects: real acrylic (the desktop behind the window, blurred) and rounded corners.
Everything is best effort: on other systems, or if the undocumented API is missing, nothing happens
and the app paints its own opaque backdrop instead.
"""
import ctypes
import os
import sys


def _win_build():
    try:
        return sys.getwindowsversion().build
    except AttributeError:
        return 0


def supported():
    return os.name == "nt" and _win_build() >= 17134          # Windows 10 1803+


def enable_acrylic(hwnd, tint="#0B100E", alpha=0x66):
    """Blur the desktop behind the window. Returns True if the call succeeded."""
    if not supported():
        return False
    try:
        from ctypes import wintypes

        class ACCENT_POLICY(ctypes.Structure):
            _fields_ = [("AccentState", ctypes.c_int), ("AccentFlags", ctypes.c_int),
                        ("GradientColor", ctypes.c_uint), ("AnimationId", ctypes.c_int)]

        class WINCOMPATTRDATA(ctypes.Structure):
            _fields_ = [("Attribute", ctypes.c_int), ("Data", ctypes.c_void_p), ("SizeOfData", ctypes.c_size_t)]

        r, g, b = int(tint[1:3], 16), int(tint[3:5], 16), int(tint[5:7], 16)
        accent = ACCENT_POLICY()
        accent.AccentState = 4                                    # ACCENT_ENABLE_ACRYLICBLURBEHIND
        accent.AccentFlags = 2
        accent.GradientColor = (alpha << 24) | (b << 16) | (g << 8) | r     # AABBGGRR
        data = WINCOMPATTRDATA()
        data.Attribute = 19                                       # WCA_ACCENT_POLICY
        data.Data = ctypes.cast(ctypes.pointer(accent), ctypes.c_void_p)
        data.SizeOfData = ctypes.sizeof(accent)
        fn = ctypes.windll.user32.SetWindowCompositionAttribute
        fn.argtypes = [wintypes.HWND, ctypes.POINTER(WINCOMPATTRDATA)]
        ok = bool(fn(wintypes.HWND(int(hwnd)), ctypes.byref(data)))
        if ok and _win_build() >= 22000:                          # Windows 11: native rounded corners
            pref = ctypes.c_int(2)                                # DWMWCP_ROUND
            ctypes.windll.dwmapi.DwmSetWindowAttribute(wintypes.HWND(int(hwnd)), 33,
                                                       ctypes.byref(pref), ctypes.sizeof(pref))
        return ok
    except Exception:
        return False


def set_round_corners(hwnd, on):
    """Windows 11: rounded corners for a normal window, square ones while it fills the screen."""
    if not supported() or _win_build() < 22000:
        return
    try:
        from ctypes import wintypes
        pref = ctypes.c_int(2 if on else 1)                       # DWMWCP_ROUND / DWMWCP_DONOTROUND
        ctypes.windll.dwmapi.DwmSetWindowAttribute(wintypes.HWND(int(hwnd)), 33,
                                                   ctypes.byref(pref), ctypes.sizeof(pref))
    except Exception:
        pass


def disable_acrylic(hwnd):
    if not supported():
        return
    try:
        from ctypes import wintypes

        class ACCENT_POLICY(ctypes.Structure):
            _fields_ = [("AccentState", ctypes.c_int), ("AccentFlags", ctypes.c_int),
                        ("GradientColor", ctypes.c_uint), ("AnimationId", ctypes.c_int)]

        class WINCOMPATTRDATA(ctypes.Structure):
            _fields_ = [("Attribute", ctypes.c_int), ("Data", ctypes.c_void_p), ("SizeOfData", ctypes.c_size_t)]

        accent = ACCENT_POLICY()
        data = WINCOMPATTRDATA(19, ctypes.cast(ctypes.pointer(accent), ctypes.c_void_p), ctypes.sizeof(accent))
        ctypes.windll.user32.SetWindowCompositionAttribute(wintypes.HWND(int(hwnd)), ctypes.byref(data))
    except Exception:
        pass

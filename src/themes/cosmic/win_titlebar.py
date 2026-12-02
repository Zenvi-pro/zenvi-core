"""Dark native title bar for the cosmic theme (Windows, DWM).

The app is dark but the OS draws the title bar, so every window carried a light strip on top.
DWM can paint the caption in the theme's colours without giving up the native frame (snap,
resize, accessibility). Looks only: every failure is logged once and ignored, and other
platforms are untouched.

One application-level event filter styles each top-level window as it is shown, so dialogs
need no per-window code and nothing runs after the window appears.
"""

import sys

# dwmapi.h attribute ids. 20 is the documented dark-mode id; 19 is the same switch on builds
# before Windows 10 20H1. Caption/border/text colours exist from Windows 11 (build 22000).
DWMWA_USE_IMMERSIVE_DARK_MODE_OLD = 19
DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_BORDER_COLOR = 34
DWMWA_CAPTION_COLOR = 35
DWMWA_TEXT_COLOR = 36

_warned = False


def colorref(hex_color):
    """``#rrggbb`` to the 0x00BBGGRR integer DWM expects."""
    value = hex_color.lstrip("#")
    red, green, blue = int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)
    return (blue << 16) | (green << 8) | red


def _set(dwm, hwnd, attribute, value):
    import ctypes
    data = ctypes.c_int(value)
    return dwm.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), attribute, ctypes.byref(data), ctypes.sizeof(data)) == 0


def apply(hwnd, caption, border, text):
    """Style one window's title bar. Returns True when the dark switch took effect."""
    global _warned
    if sys.platform != "win32" or not hwnd:
        return False
    try:
        import ctypes
        dwm = ctypes.windll.dwmapi
        dark = _set(dwm, hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, 1) or _set(
            dwm, hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE_OLD, 1)
        # Not supported before Windows 11: the call fails and the dark frame stays.
        _set(dwm, hwnd, DWMWA_CAPTION_COLOR, colorref(caption))
        _set(dwm, hwnd, DWMWA_BORDER_COLOR, colorref(border))
        _set(dwm, hwnd, DWMWA_TEXT_COLOR, colorref(text))
        return dark
    except Exception:
        if not _warned:
            _warned = True
            from classes.logger import log
            log.info("Dark title bar unavailable", exc_info=True)
        return False


def install(app, tokens):
    """Style existing top-level windows and every one shown later. Safe to call on each theme apply."""
    if sys.platform != "win32":
        return
    from qt_api import QEvent, QObject, QWidget

    caption, border, text = tokens["bg"], tokens["line"], tokens["text"]

    class _TitleBarFilter(QObject):
        def eventFilter(self, obj, event):
            if event.type() == QEvent.Show and isinstance(obj, QWidget) and obj.isWindow():
                apply(int(obj.winId()), caption, border, text)
            return False

    previous = getattr(app, "_zenvi_titlebar_filter", None)
    if previous is not None:
        app.removeEventFilter(previous)
    app._zenvi_titlebar_filter = _TitleBarFilter(app)
    app.installEventFilter(app._zenvi_titlebar_filter)

    for widget in app.topLevelWidgets():
        if widget.isVisible():
            apply(int(widget.winId()), caption, border, text)

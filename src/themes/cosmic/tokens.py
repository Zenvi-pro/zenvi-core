"""Zenvi design tokens: the one place the dark theme's colors and sizes live.

The Qt stylesheet (``{name}`` placeholders, see ``resolve``) and the widgets that
paint themselves (timeline, properties sliders, scopes) read these, so a change
here restyles the whole app. Charcoal base (near-black only for footage), hairline structure, one accent.
"""

import re
import sys

TOKENS = {
    # Surfaces, darkest to lightest. Charcoal like Cursor, not black; only ``stage`` is near-black.
    "stage": "#050505",       # where footage is judged: viewer stage, scopes, frame letterbox
    "bg": "#141414",          # window floor, title/menu row, icon rail, inactive tabs
    "surface": "#181818",     # panels, chat canvas, active tab
    "sunken": "#141414",      # inputs, tables, lists (one step below the panel they sit on)
    "raised": "#1f1f1f",      # buttons, menus, popovers, cards, composer
    "bubble": "#1f1f1f",      # chat user message
    "hover": "#252525",
    "selected": "#313131",    # selected row (Cursor: text at 12% over the panel)
    "active": "#2a2a2a",
    # Lines
    "line": "#242424",        # hairlines between panels and rows
    "hairline": "#282828",    # Cursor: 7.5% text over the panel; borders of cards, inputs, bubbles, tabs
    "field": "#202020",       # Cursor: 4% text over the panel; composer and input fill
    "line_strong": "#303030", # control and popup borders
    # Text
    "text": "#f0f0f0",         # Cursor Dark foreground
    "text_muted": "#9a9a9a",
    "text_faint": "#6b6b6b",
    "text_off": "#4a4a4a",
    "white": "#ffffff",
    # Accent (Zenvi brand blue): focus, selection, progress only
    "accent": "#3a72f5",
    "accent_hover": "#5b8cff",
    "accent_soft": "rgba(58, 114, 245, 0.16)",
    "focus_ring": "#3a72f5",
    # Primary action (Cursor convention: light button on dark)
    "primary": "#f0f0f0",
    "primary_text": "#141414",
    "primary_hover": "#ffffff",
    # Status
    "danger": "#f04438",
    "success": "#3ccf6e",
    "playhead": "#ff4a3d",
    # Timeline items
    "clip": "#1f1f1f",
    "clip_border": "#303030",
    # Type ladder (one family, the platform UI font 400/600) and radii. Sizes are CSS-style strings for the stylesheet.
    "font_ui": "13px",        # labels, menu items, inputs
    "font_small": "12px",     # descriptions, tabs, secondary text
    "font_caption": "11px",   # captions, badges, timecode
    "font_chat": "14px",      # chat body
    "font_title": "17px",     # a settings page title (Cursor: 17px / 500)
    "radius": "6px",          # controls
    "radius_lg": "8px",       # menus, cards, popovers
    "radius_xl": "12px",      # chat bubbles and composer
}

# Colour variants of the Cosmic theme. Each one overrides only what differs from TOKENS above, so a new
# token added to TOKENS reaches every palette. "Cosmic Dusk" is the base (Cursor's own dark colours) and overrides
# nothing. The rest come from VS Code's and Cursor's bundled colour themes (see vscode_palettes.py), plus
# "Cosmic Black": the all-black colours the app had before the charcoal redesign.
from themes.cosmic.vscode_palettes import GENERATED_PALETTES  # noqa: E402

PALETTES = {
    "Cosmic Dusk": {},
    "Cosmic Black": {
        "stage": "#000000", "bg": "#000000", "surface": "#0a0a0a", "sunken": "#121212", "raised": "#171717",
        "bubble": "#171717", "hover": "#1f1f1f", "selected": "#1f1f1f", "active": "#262626",
        "line": "#1c1c1c", "line_strong": "#2a2a2a",
        "text": "#ededed", "text_muted": "#a1a1a1", "text_faint": "#6b6b6b", "text_off": "#4a4a4a",
        "primary": "#ededed", "primary_text": "#0a0a0a",
        "clip": "#1a1a1a", "clip_border": "#2e2e2e",
    },
}
PALETTES.update({name: values for name, values in GENERATED_PALETTES.items() if name != "Cosmic Dusk"})

# Names an earlier build saved in the user's settings, mapped to what replaced them.
LEGACY_PALETTE_NAMES = {"Cosmic Warm": "Cosmic Dusk", "Cosmic Slate": "Cosmic Dusk"}

_BASE_TOKENS = dict(TOKENS)


def _channel(value):
    return int(value[1:3], 16), int(value[3:5], 16), int(value[5:7], 16)


def mix(foreground, background, alpha):
    """Opaque hex for *foreground* at *alpha* over *background* (how Cursor's translucent tokens look)."""
    fg, bg = _channel(foreground), _channel(background)
    return "#%02x%02x%02x" % tuple(round(b + (f - b) * alpha) for f, b in zip(fg, bg))


# Cursor's input.background is text at 0x0A/255 and its borders are text at 0x13/255, over the panel.
DERIVED = {"field": ("text", "surface", 10 / 255), "hairline": ("text", "surface", 19 / 255)}


def palette_tokens(name):
    """The full token set for a palette, without changing the live TOKENS."""
    merged = dict(_BASE_TOKENS)
    overrides = PALETTES.get(name, {})
    merged.update(overrides)
    if overrides:  # a variant that did not set them gets Cursor's translucent look over its own colours
        for key, (fg, bg, alpha) in DERIVED.items():
            if key not in overrides:
                merged[key] = mix(merged[fg], merged[bg], alpha)
    return merged


def use_palette(name):
    """Make *name* the live palette. TOKENS is updated in place, so every module holding it sees the change."""
    TOKENS.clear()
    TOKENS.update(palette_tokens(name))


# Cursor's UI font. Its workbench stylesheet sets Segoe WPC / Segoe UI on Windows and the platform's own UI font
# elsewhere ("" here means the system general font), at 13px / line-height 1.4. Matching it means no bundled face.
FONT_FAMILY = "Segoe UI" if sys.platform == "win32" else ""
FONT_POINT_SIZE = 9.75  # 13px at 96 dpi


_DPI_SCALE = None
_PX = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)px")


def dpi_scale():
    """How much bigger a CSS-style pixel must be drawn to look as it does in Cursor on this screen.

    Cursor (Electron) zooms everything with the display: 13px text is 16px on a 125% screen. Qt rounds a 125%
    screen down to 1x and leaves px sizes alone, while text sized in points still grows, so px sizes (this
    stylesheet, the chat page) came out about 20% smaller than Cursor's. The scale is the screen's DPI over 96,
    less whatever Qt already applies itself, so a screen Qt scales exactly is not scaled twice.
    """
    global _DPI_SCALE
    if _DPI_SCALE is not None:
        return _DPI_SCALE
    try:
        from qt_api import QApplication  # lazy: this module is also read where Qt is not installed

        app = QApplication.instance()
        screen = app.primaryScreen() if app else None
        if screen is None:
            return 1.0  # no app yet: do not remember it
        _DPI_SCALE = max(1.0, min(3.0, screen.logicalDotsPerInchX() / 96.0 / max(1.0, screen.devicePixelRatio())))
    except Exception:
        return 1.0
    return _DPI_SCALE


def set_dpi_scale(value):
    """Fix the scale (tests, or a user override). None goes back to asking the screen."""
    global _DPI_SCALE
    _DPI_SCALE = value


def px(value):
    """A size in CSS-style pixels, as device pixels on this screen."""
    return int(value * dpi_scale() + 0.5)


def scale_px(text, scale=None):
    """Scale every ``Npx`` in a stylesheet. A 1px rule stays 1px; 0px stays 0px."""
    scale = dpi_scale() if scale is None else scale
    if scale == 1.0:
        return text

    def one(match):
        number = float(match.group(1))
        return "%dpx" % (number if number <= 1 else int(number * scale + 0.5))

    return _PX.sub(one, text)


def resolve(text):
    """Replace ``{name}`` token placeholders in a stylesheet, sized for this screen."""
    for name, value in TOKENS.items():
        text = text.replace("{%s}" % name, value)
    return scale_px(text)


def qcolor(name):
    """QColor for a token. QColor() cannot read CSS rgba(), so those are split up."""
    from qt_api import QColor  # lazy: this module is also read where Qt is not installed

    value = TOKENS[name]
    if value.startswith("rgba("):
        red, green, blue, alpha = (float(part) for part in value[5:-1].split(","))
        return QColor(int(red), int(green), int(blue), round(alpha * 255))
    return QColor(value)

"""Generate src/themes/cosmic/vscode_palettes.py from VS Code / Cursor colour-theme files.

Dev-only. Run it against a local Cursor (or VS Code) install; the app itself reads only the generated module,
so nothing here ships or needs the install at runtime:

    python scripts/gen_theme_palettes.py "C:/Users/<you>/AppData/Local/Programs/cursor/resources/app/extensions"

Each theme's UI colours are reduced to Zenvi's token set. Translucent colours are composited over what they sit
on, so the result is opaque hex. The preview stage stays a neutral near-black in every theme: it is where
footage is judged, so it must not take a tint.

The VS Code themes are MIT licensed (Copyright (c) Microsoft Corporation).
"""

from __future__ import annotations

import json
import os
import re
import sys

# (display name, path under the extensions folder, high contrast)
THEMES = [
    ("Cosmic Dusk", "theme-cursor/themes/cursor-dark-color-theme.json", False),
    ("Cosmic Midnight", "theme-cursor/themes/cursor-dark-midnight-color-theme.json", False),
    ("Cosmic High Contrast", "theme-cursor/themes/cursor-dark-hc-color-theme.json", True),
    ("Cosmic Dusk v2", "theme-cursor/themes/cursor-dark-v2-color-theme.json", False),
    ("Dark Modern", "theme-defaults/themes/dark_modern.json", False),
    ("Dark+", "theme-defaults/themes/dark_plus.json", False),
    ("Dark High Contrast", "theme-defaults/themes/hc_black.json", True),
    ("Abyss", "theme-abyss/themes/abyss-color-theme.json", False),
    ("Kimbie Dark", "theme-kimbie-dark/themes/kimbie-dark-color-theme.json", False),
    ("Monokai", "theme-monokai/themes/monokai-color-theme.json", False),
    ("Monokai Dimmed", "theme-monokai-dimmed/themes/dimmed-monokai-color-theme.json", False),
    ("Red", "theme-red/themes/Red-color-theme.json", False),
    ("Solarized Dark", "theme-solarized-dark/themes/solarized-dark-color-theme.json", False),
    ("Tomorrow Night Blue", "theme-tomorrow-night-blue/themes/tomorrow-night-blue-color-theme.json", False),
]

STAGE = "#050505"
ZENVI_ACCENT = "#3a72f5"


def load_jsonc(path):
    """Parse a theme file: JSON with comments and trailing commas."""
    text = open(path, encoding="utf-8").read()
    out, i, n, in_string = [], 0, len(text), False
    while i < n:
        ch = text[i]
        if in_string:
            out.append(ch)
            if ch == "\\":
                out.append(text[i + 1])
                i += 1
            elif ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
            out.append(ch)
        elif text.startswith("//", i):
            while i < n and text[i] != "\n":
                i += 1
            continue
        elif text.startswith("/*", i):
            i = text.index("*/", i) + 2
            continue
        else:
            out.append(ch)
        i += 1
    return json.loads(re.sub(r",(\s*[}\]])", r"\1", "".join(out)))


def theme_colors(path):
    """The colours of a theme, with its `include` chain underneath (the child wins)."""
    data = load_jsonc(path)
    colors = {}
    if data.get("include"):
        colors.update(theme_colors(os.path.join(os.path.dirname(path), data["include"])))
    colors.update(data.get("colors") or {})
    return colors


def parse(value):
    """(r, g, b, a) for #rgb, #rrggbb or #rrggbbaa; None for anything else."""
    if not isinstance(value, str) or not value.startswith("#"):
        return None
    h = value[1:]
    if len(h) in (3, 4):
        h = "".join(c * 2 for c in h)
    if len(h) == 6:
        h += "ff"
    if len(h) != 8:
        return None
    try:
        r, g, b, a = (int(h[k:k + 2], 16) for k in (0, 2, 4, 6))
    except ValueError:
        return None
    return r, g, b, a / 255


def hexed(rgb):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in rgb)


def mix(fg, bg, alpha):
    f, b = parse(fg), parse(bg)
    return hexed(tuple(b[k] + (f[k] - b[k]) * alpha for k in range(3)))


def over(value, background):
    """*value* composited over *background*, as opaque hex (None if it is not a colour)."""
    c = parse(value)
    if c is None:
        return None
    b = parse(background)
    return hexed(tuple(b[k] + (c[k] - b[k]) * c[3] for k in range(3)))


def luminance(color):
    def lin(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b, _ = parse(color)
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def first(colors, keys, background):
    for key in keys:
        got = over(colors.get(key), background)
        if got:
            return got
    return None


def readable_mix(fg, base, backgrounds, start, floor):
    """Mix *fg* into *base* from *start*, raising the share until it reaches *floor* contrast on every background."""
    alpha = start
    while alpha < 1 and min(contrast(mix(fg, base, alpha), bg) for bg in backgrounds) < floor:
        alpha += 0.04
    return mix(fg, base, min(alpha, 1))


def palette(colors, high_contrast):
    editor = over(colors.get("editor.background"), "#1e1e1e") or "#1e1e1e"
    fg = (first(colors, ["foreground", "editor.foreground"], editor)) or "#cccccc"
    side = first(colors, ["sideBar.background", "activityBar.background", "titleBar.activeBackground"], editor) or editor
    # The floor (title bar, rail, inactive tabs) is never lighter than the panel on it
    bg, surface = sorted((side, editor), key=luminance)
    raised = mix(fg, surface, 0.05)
    hover = first(colors, ["list.hoverBackground"], surface)
    if not hover or luminance(hover) < luminance(raised):
        hover = mix(fg, surface, 0.07)
    selected = first(colors, ["list.activeSelectionBackground"], surface)
    if not selected or selected == surface:
        selected = mix(fg, surface, 0.12)
    if contrast(hover, fg) < 4.5:
        hover = mix(fg, surface, 0.07)
    if contrast(selected, fg) < 4.5:
        selected = mix(fg, surface, 0.12)
    active = mix(fg, surface, 0.14)
    while luminance(active) < luminance(hover):  # the ramp only goes up: surface, raised, hover, active
        active = mix(fg, active, 0.08)
    # Text must stay readable on every surface it can sit on, selection and hover included
    surfaces = (bg, surface, raised, hover, selected, active)
    target = "#ffffff" if luminance(surface) < 0.5 else "#000000"
    step = 0.0
    while min(contrast(fg, c) for c in surfaces) < 4.5 and step < 1:
        step += 0.05
        fg = mix(target, fg, step)
    muted = first(colors, ["descriptionForeground"], surface)
    if not muted or min(contrast(muted, c) for c in surfaces) < 4.5:
        muted = readable_mix(fg, surface, surfaces, 0.62, 4.5)
    faint = readable_mix(fg, surface, (bg, surface, raised), 0.42, 3.0)
    line = first(colors, ["panel.border", "sideBar.border", "editorGroup.border"], bg)
    if not line or line == bg:
        line = mix(fg, bg, 0.08)
    strong = first(colors, ["input.border", "dropdown.border"], surface)
    if not strong or strong == surface:
        strong = mix(fg, surface, 0.14)
    if high_contrast:
        # The bright border is for controls, as in VS Code's own high-contrast themes; the rules between panels
        # and rows stay quiet, or every divider in the app becomes a bold line.
        border = first(colors, ["contrastBorder", "focusBorder"], surface) or mix(fg, surface, 0.6)
        if contrast(border, bg) < 1.8:  # a theme whose "contrast border" is the background draws no lines at all
            border = mix(fg, bg, 0.5)
        strong = mix(border, bg, 0.55)  # still clearly visible on controls, not a white outline on everything
        line = mix(border, bg, 0.25)
    accent = None
    for key in ("button.background", "textLink.foreground", "progressBar.background", "activityBarBadge.background"):
        candidate = first(colors, [key], surface)
        if candidate and contrast(candidate, surface) >= 3.0:
            accent = candidate
            break
    if accent is None:  # the theme's own accents are too dim to see here: use Zenvi's blue, lifted if need be
        accent = ZENVI_ACCENT
        while contrast(accent, surface) < 3.0:
            accent = mix("#ffffff", accent, 0.1)
    return {
        "stage": "#000000" if high_contrast else STAGE,
        "bg": bg, "surface": surface, "sunken": bg, "raised": raised, "bubble": raised,
        "hover": hover, "selected": selected, "active": active,
        "line": line, "line_strong": strong,
        "text": fg, "text_muted": muted, "text_faint": faint, "text_off": mix(fg, surface, 0.28),
        "accent": accent, "accent_hover": mix("#ffffff", accent, 0.18),
        "accent_soft": "rgba(%d, %d, %d, 0.16)" % parse(accent)[:3], "focus_ring": accent,
        "primary": fg, "primary_text": bg,
        "clip": raised, "clip_border": strong,
    }


HEADER = '''"""Colour palettes taken from VS Code's and Cursor's bundled colour themes (generated, do not edit).

Regenerate with scripts/gen_theme_palettes.py. Each entry overrides only the colours of the Cosmic token set;
translucent source colours are composited into opaque hex. The VS Code themes are MIT licensed
(Copyright (c) Microsoft Corporation). "Cosmic Dusk" is listed for the tests; the live default palette is the
base token set.
"""

GENERATED_PALETTES = {
'''


def main(extensions):
    lines = [HEADER]
    for name, rel, high_contrast in THEMES:
        values = palette(theme_colors(os.path.join(extensions, rel)), high_contrast)
        lines.append("    %r: {\n" % name)
        for key in sorted(values):
            lines.append("        %r: %r,\n" % (key, values[key]))
        lines.append("    },\n")
    lines.append("}\n")
    target = os.path.join(os.path.dirname(__file__), "..", "src", "themes", "cosmic", "vscode_palettes.py")
    with open(target, "w", encoding="utf-8", newline="\n") as out:
        out.write("".join(lines))
    print("wrote %d palettes to %s" % (len(THEMES), os.path.normpath(target)))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])

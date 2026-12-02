"""The dark theme takes every color from one token set (#330), so docks,
dialogs and self-painted widgets can't drift apart."""

from __future__ import annotations

import re
from pathlib import Path

from themes.cosmic import tokens

SRC = Path(__file__).resolve().parents[1] / "src"
THEME = SRC / "themes" / "cosmic" / "theme.py"
QSS = SRC / "themes" / "cosmic" / "zenvi.qss"


def test_resolve_replaces_placeholders():
    assert tokens.resolve("QWidget { color: {text}; }") == "QWidget { color: %s; }" % tokens.TOKENS["text"]


def test_theme_placeholders_all_exist():
    source = THEME.read_text(encoding="utf-8")
    used = set(re.findall(r"\{([a-z_]+)\}", source))
    python_names = set(re.findall(r"^\s*([a-z_]+) = ", source, re.M))  # f-string variables
    assert used - python_names - set(tokens.TOKENS) == set()


def test_qss_placeholders_all_exist():
    used = set(re.findall(r"\{([a-z_]+)\}", QSS.read_text(encoding="utf-8")))
    assert used - set(tokens.TOKENS) == set()


def test_theme_has_no_colors_outside_the_tokens():
    source = THEME.read_text(encoding="utf-8") + QSS.read_text(encoding="utf-8")
    hexes = {h.lower() for h in re.findall(r"#[0-9a-fA-F]{6}\b", source)}
    allowed = {v.lower() for v in tokens.TOKENS.values() if v.startswith("#")}
    assert hexes - allowed == set()


def test_the_ui_font_is_the_one_cursor_uses():
    # Read from Cursor's own workbench stylesheet: ".windows{font-family:Segoe WPC,Segoe UI,sans-serif}" at 13px.
    # Elsewhere Cursor uses the platform's UI font, which an empty family means here.
    import sys

    assert tokens.FONT_FAMILY == ("Segoe UI" if sys.platform == "win32" else "")
    assert tokens.TOKENS["font_ui"] == "13px"


def test_self_painted_timeline_chrome_uses_tokens():
    # The zoom minimap painted a saturated blue block over the timeline toolbar
    source = (SRC / "windows" / "views" / "zoom_slider.py").read_text(encoding="utf-8")
    assert re.findall(r"#[0-9a-fA-F]{6,8}\b", source) == []
    assert "TOKENS[" in source


def test_python_code_never_passes_a_raw_placeholder_to_qcolor():
    # QColor("{surface}") is an invalid color: the whole palette went black
    source = THEME.read_text(encoding="utf-8")
    assert re.findall(r"QColor\(\s*[\"']\{", source) == []


def test_minimap_window_is_translucent_so_clips_show_through():
    # The viewport window sits over the clip lines; an opaque fill hid them
    source = (SRC / "windows" / "views" / "zoom_slider.py").read_text(encoding="utf-8")
    alpha = re.search(r"scroll_color\.setAlpha\((\d+)\)", source)
    assert alpha and 1 <= int(alpha.group(1)) <= 254


def test_dock_border_reset_spares_controls():
    # "QDockWidget QWidget { border: none }" also hit combos, spin boxes and buttons in
    # docks, and their hover/focus rules only change border-color, so they lost borders
    qss = QSS.read_text(encoding="utf-8")
    for rule in re.findall(r"^([^{}\n]*QDockWidget[^{}\n]*)\{([^}]*)\}", qss, re.M):
        selector, body = rule
        if "border: none" not in body:
            continue
        for part in selector.split(","):
            assert not re.fullmatch(r"\s*QDockWidget(#\w+)?\s+QWidget\s*", part), part


def test_webengine_chat_page_follows_the_theme_background():
    # The WebEngine boot script pinned the body to the dark theme's surface color
    source = (SRC / "windows" / "ai_chat_ui.py").read_text(encoding="utf-8")
    assert "document.body.style.background = '%(surface)s'" not in source
    assert "document.body.style.background = 'var(--chat-bg)'" in source


def test_every_placeholder_string_in_the_theme_is_resolved():
    # The Export button's inline sheet kept "{accent}" literally, so Qt dropped its colors
    import ast

    tree = ast.parse(THEME.read_text(encoding="utf-8"))
    resolved = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "resolve":
            for arg in node.args:
                resolved.update(id(n) for n in ast.walk(arg))
        if isinstance(node, ast.JoinedStr):  # the message-box f-string joins self.style_sheet, resolved after
            resolved.update(id(n) for n in ast.walk(node))
    names = "|".join(sorted(tokens.TOKENS))
    leaks = [n.lineno for n in ast.walk(tree)
             if isinstance(n, ast.Constant) and isinstance(n.value, str)
             and re.search(r"\{(%s)\}" % names, n.value) and id(n) not in resolved
             and not n.value.lstrip().startswith(("/*", "QMainWindow"))]
    assert leaks == []


def test_font_hinting_enum_works_on_qt5_and_qt6():
    # PyQt6 keeps PreferNoHinting under QFont.HintingPreference; QFont.PreferNoHinting crashed theming
    assert "QFont.PreferNoHinting)" not in THEME.read_text(encoding="utf-8")


def test_activity_bar_sheets_agree_on_size_and_indicator():
    # The per-tab-bar sheet drew a right accent bar on top of the global left text bar
    source = THEME.read_text(encoding="utf-8")
    sheet = source[source.index('tabbar.setStyleSheet(resolve("""'):]
    sheet = sheet[:sheet.index('"""))')]
    assert "border-right: 2px solid {accent}" not in sheet
    assert "border-left: 2px solid {text}" in sheet
    assert "min-width:  40px" in sheet and "_tab_size = px(40)" in source  # resolve() scales the 40px the same way


def test_disabled_tracks_look_different_from_enabled_ones():
    source = THEME.read_text(encoding="utf-8")
    track = re.search(r"\.track \{[^}]*background: (\{\w+\})", source).group(1)
    disabled = re.search(r"\.track_disabled \{[^}]*background: (\{\w+\})", source).group(1)
    assert track != disabled


def test_chat_page_uses_cursors_font_stack_and_loads_no_font_files():
    css = (SRC / "chat_ui" / "chat.css").read_text(encoding="utf-8")
    assert "@font-face" not in css  # system fonts: nothing to download or register per page load
    assert "Inter" not in css
    for sheet in ("chat.css", "chat-webkit.css"):
        text = (SRC / "chat_ui" / sheet).read_text(encoding="utf-8")
        assert '"Segoe WPC", "Segoe UI"' in text, sheet
    assert css.count("Consolas") >= 2 and "ui-monospace," not in css.replace("no ui-monospace", "")
    # Cursor's markdown headings are sized in em from the body size
    assert "h1            { font-size: 1.428em; }" in css


def test_one_shared_parser_turns_tokens_into_qcolors():
    import os as _os

    import pytest as _pytest

    if _os.environ.get("ZENVI_REAL_QT") != "1":  # CI stubs Qt, so QColor would be a mock
        _pytest.skip("builds real QColors: run with ZENVI_REAL_QT=1")
    soft = tokens.qcolor("accent_soft")      # CSS rgba(), which QColor() cannot read
    assert (soft.red(), soft.green(), soft.blue(), soft.alpha()) == (58, 114, 245, 41)
    assert tokens.qcolor("accent").name() == tokens.TOKENS["accent"]
    copies = [p for p in (SRC / "windows").rglob("*.py")
              if 'startswith("rgba(")' in p.read_text(encoding="utf-8")]
    assert copies == []  # views use tokens.qcolor instead of their own parser


def _luminance(hex_color):
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast(a, b):
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def test_text_is_readable_on_every_surface_it_sits_on():
    t = tokens.TOKENS
    for surface in ("bg", "surface", "raised", "hover", "selected", "sunken"):
        assert _contrast(t["text"], t[surface]) >= 4.5, surface
        assert _contrast(t["text_muted"], t[surface]) >= 4.5, surface
    # Faint text is captions, shortcuts and placeholders: the UI-component bar, not body text.
    for surface in ("bg", "surface", "raised", "sunken"):
        assert _contrast(t["text_faint"], t[surface]) >= 3.0, surface
    assert _contrast(t["primary_text"], t["primary"]) >= 4.5
    assert _contrast(t["accent"], t["surface"]) >= 3.0


def test_surfaces_are_separated_and_only_the_stage_is_near_black():
    t = tokens.TOKENS
    ramp = [t[name] for name in ("bg", "surface", "raised", "hover", "active")]
    assert [_luminance(c) for c in ramp] == sorted(_luminance(c) for c in ramp)
    assert _luminance(t["stage"]) < _luminance(t["bg"])
    assert _contrast(t["line"], t["surface"]) >= 1.1  # hairlines are visible, not loud


def test_qss_sizes_and_radii_come_from_the_ladder():
    qss = QSS.read_text(encoding="utf-8")
    assert re.findall(r"font-size:\s*(?!\{)(?!1px)\d+(?:px|pt)", qss) == []
    # 6px and 8px radii are the shared control and card radii; they must be the tokens
    assert re.findall(r"border-radius:\s*(?:5|6|7|8)px", qss) == []


def test_type_ladder_is_ordered_and_declared_once():
    t = tokens.TOKENS
    sizes = [int(t[name][:-2]) for name in ("font_caption", "font_small", "font_ui", "font_chat")]
    assert sizes == sorted(set(sizes))
    assert [int(t[name][:-2]) for name in ("radius", "radius_lg", "radius_xl")] == [6, 8, 12]


def test_hover_borders_are_lighter_than_resting_borders():
    # A hover border darker than the rest border reads as the control dimming under the cursor
    t = tokens.TOKENS
    assert _luminance(t["text_off"]) > _luminance(t["line_strong"])
    qss = QSS.read_text(encoding="utf-8")
    assert "QPushButton:hover    { background-color: {hover}; border-color: {text_off}; }" in qss
    assert "QLineEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover { border-color: {text_off}; }" in qss


def test_scrollbar_thumbs_are_visible_against_the_panel():
    t = tokens.TOKENS
    assert _contrast(t["line_strong"], t["surface"]) >= 1.2
    assert _luminance(t["text_off"]) > _luminance(t["line_strong"])


def test_every_palette_is_readable_ordered_and_complete():
    base_names = set(tokens._BASE_TOKENS)
    for name in tokens.PALETTES:
        t = tokens.palette_tokens(name)
        assert set(t) == base_names, name  # a palette may override, never add or drop a token
        ramp = [t[k] for k in ("bg", "surface", "raised", "hover", "active")]
        assert [_luminance(c) for c in ramp] == sorted(_luminance(c) for c in ramp), name
        assert _luminance(t["stage"]) <= _luminance(t["bg"]), name
        for surface in ("bg", "surface", "raised", "hover", "selected", "sunken"):
            assert _contrast(t["text"], t[surface]) >= 4.5, (name, surface)
            assert _contrast(t["text_muted"], t[surface]) >= 4.5, (name, surface)
        for surface in ("bg", "surface", "raised", "sunken"):
            assert _contrast(t["text_faint"], t[surface]) >= 3.0, (name, surface)
        assert _contrast(t["primary_text"], t["primary"]) >= 4.5, name
        assert _contrast(t["accent"], t["surface"]) >= 3.0, name


def test_use_palette_swaps_tokens_in_place_and_restores_the_default():
    live = tokens.TOKENS
    default = dict(tokens.palette_tokens("Cosmic Dusk"))
    try:
        tokens.use_palette("Cosmic Black")
        assert tokens.TOKENS is live  # same dict object: modules holding it see the change
        assert live["accent"] == tokens.palette_tokens("Cosmic Black")["accent"]
        assert live["font_ui"] == default["font_ui"]  # untouched tokens carry over
    finally:
        tokens.use_palette("Cosmic Dusk")
    assert dict(live) == default


def test_every_palette_is_a_selectable_theme_and_has_chat_colours():
    from themes.manager import ThemeName

    names = set(ThemeName.get_sorted_theme_names())
    assert set(tokens.PALETTES) <= names
    assert set(ThemeName.cosmic_names()) == set(tokens.PALETTES)
    chat = (SRC / "windows" / "ai_chat_ui.py").read_text(encoding="utf-8")
    assert "for _palette_name in PALETTES:" in chat and "CHAT_THEME_COLORS[_palette_name]" in chat


def test_chat_text_size_is_a_ui_setting_the_chat_reads():
    import json

    defaults = json.loads((SRC / "settings" / "_default.settings").read_text(encoding="utf-8"))
    item = next(i for i in defaults if i.get("setting") == "chat-font-size")
    assert item["category"] == "UI" and item["type"] == "dropdown"
    values = [v["value"] for v in item["values"]]
    assert item["value"] in values and all(12 <= int(v) <= 18 for v in values)
    assert len([i for i in defaults if i.get("setting") == "chat-font-size"]) == 1  # one key, never duplicated
    chat = (SRC / "windows" / "ai_chat_ui.py").read_text(encoding="utf-8")
    assert '"font-chat": _chat_font_px()' in chat
    assert "--font-chat" in (SRC / "chat_ui" / "chat.css").read_text(encoding="utf-8")


def test_stylesheet_pixels_scale_with_the_display_like_cursors_zoom():
    try:
        tokens.set_dpi_scale(1.25)  # a 125% screen that Qt rounds down to 1x
        assert tokens.scale_px("font-size: 13px; padding: 12px 14px; border: 1px solid #fff; margin: 0px;") == (
            "font-size: 16px; padding: 15px 18px; border: 1px solid #fff; margin: 0px;")
        assert tokens.resolve("QLabel { font-size: {font_ui}; }") == "QLabel { font-size: 16px; }"
        assert tokens.px(40) == 50
        tokens.set_dpi_scale(1.0)
        assert tokens.scale_px("font-size: 13px;") == "font-size: 13px;"  # 100% screens are untouched
        assert tokens.px(40) == 40
    finally:
        tokens.set_dpi_scale(None)


def test_the_chat_page_and_the_rail_use_the_same_scale():
    chat = (SRC / "windows" / "ai_chat_ui.py").read_text(encoding="utf-8")
    assert "self._chat_view.setZoomFactor(dpi_scale())" in chat
    theme = (SRC / "themes" / "cosmic" / "theme.py").read_text(encoding="utf-8")
    assert "_tab_size = px(40)" in theme and "QSize(px(20), px(20))" in theme

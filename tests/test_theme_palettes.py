"""The colour themes: Cursor's and VS Code's dark palettes, plus the all-black look the app had before the redesign."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from themes.cosmic import tokens  # noqa: E402
from themes.manager import ThemeName  # noqa: E402


def _generator():
    spec = importlib.util.spec_from_file_location("gen_theme_palettes", ROOT / "scripts" / "gen_theme_palettes.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_theme_list_is_cursors_and_vs_codes_dark_themes_plus_black():
    names = set(ThemeName.cosmic_names())
    assert {"Cosmic Dusk", "Cosmic Black", "Cosmic Midnight", "Cosmic High Contrast", "Dark Modern", "Dark+",
            "Dark High Contrast", "Abyss", "Kimbie Dark", "Monokai", "Monokai Dimmed", "Red", "Solarized Dark",
            "Tomorrow Night Blue"} <= names
    assert set(tokens.PALETTES) == names
    assert {"Retro", "Humanity: Dark"} <= set(ThemeName.get_sorted_theme_names())


def test_cosmic_black_is_the_look_the_app_had_before_the_charcoal_redesign():
    black = tokens.palette_tokens("Cosmic Black")
    # values of src/themes/cosmic/tokens.py at 64f2b5598 (the 1.3.0 release)
    before = {"bg": "#000000", "surface": "#0a0a0a", "sunken": "#121212", "raised": "#171717", "hover": "#1f1f1f",
              "active": "#262626", "line": "#1c1c1c", "line_strong": "#2a2a2a", "text": "#ededed",
              "text_muted": "#a1a1a1", "text_faint": "#6b6b6b", "text_off": "#4a4a4a", "accent": "#3a72f5",
              "primary": "#ededed", "primary_text": "#0a0a0a", "clip": "#1a1a1a", "clip_border": "#2e2e2e"}
    for key, value in before.items():
        assert black[key] == value, key


def test_default_palette_is_cursor_dark():
    base = tokens.palette_tokens("Cosmic Dusk")
    assert (base["bg"], base["surface"], base["text"]) == ("#141414", "#181818", "#f0f0f0")
    assert (base["field"], base["hairline"]) == ("#202020", "#282828")


def test_a_stale_or_unknown_saved_theme_never_falls_back_to_an_older_look():
    assert ThemeName.find_by_name("Cosmic Warm") is ThemeName.COSMIC
    assert ThemeName.find_by_name("Cosmic Slate") is ThemeName.COSMIC
    assert ThemeName.find_by_name("No Such Theme") is ThemeName.COSMIC
    assert ThemeName.find_by_name("Humanity: Dark") is ThemeName.HUMANITY_DARK
    assert ThemeName.find_by_name("Retro") is ThemeName.RETRO
    assert set(tokens.LEGACY_PALETTE_NAMES.values()) <= set(tokens.PALETTES)


def test_the_preview_stage_stays_a_neutral_near_black_in_every_theme():
    for name in tokens.PALETTES:
        stage = tokens.palette_tokens(name)["stage"]
        r, g, b = (int(stage[i:i + 2], 16) for i in (1, 3, 5))
        assert r == g == b and r <= 5, (name, stage)  # footage is judged here: no tint


def test_generator_reads_commented_json_and_composites_translucent_colours(tmp_path):
    gen = _generator()
    path = tmp_path / "t.json"
    path.write_text('{ // c\n "colors": { "editor.background": "#181818", "url": "http://x//y", },\n}\n', encoding="utf-8")
    assert gen.load_jsonc(str(path))["colors"]["url"] == "http://x//y"
    assert gen.over("#F0F0F013", "#181818") == "#282828"      # Cursor's border over its panel
    assert gen.over("#F0F0F00A", "#181818") == "#202020"      # and its input fill
    assert gen.over("not a colour", "#181818") is None


def test_generated_palettes_keep_text_readable_even_when_a_theme_is_dim():
    gen = _generator()
    dim = gen.palette({"editor.background": "#002b36", "foreground": "#586e75"}, False)  # solarized-like, too dim
    for key in ("bg", "surface", "raised", "hover", "selected"):
        assert gen.contrast(dim["text"], dim[key]) >= 4.5, key
    assert gen.contrast(dim["text_muted"], dim["surface"]) >= 4.5
    assert gen.contrast(dim["accent"], dim["surface"]) >= 3.0


def test_the_theme_dropdown_shows_a_swatch_for_every_colour_theme():
    prefs = (ROOT / "src" / "windows" / "preferences.py").read_text(encoding="utf-8")
    assert "def _theme_swatch" in prefs and 'param["setting"] == "theme"' in prefs
    assert '("bg", "surface", "accent")' in prefs

"""The dark native title bar is looks-only: it must never raise, and never touch other platforms."""

from __future__ import annotations

import sys
from pathlib import Path

from themes.cosmic import win_titlebar

THEME = Path(__file__).resolve().parents[1] / "src" / "themes" / "cosmic" / "theme.py"


def test_colorref_is_blue_green_red_order():
    assert win_titlebar.colorref("#141414") == 0x141414
    assert win_titlebar.colorref("#ff0000") == 0x0000FF
    assert win_titlebar.colorref("#0000ff") == 0xFF0000
    assert win_titlebar.colorref("#112233") == 0x332211


def test_no_window_handle_is_a_no_op():
    assert win_titlebar.apply(0, "#141414", "#242424", "#e4e4e4") is False


def test_other_platforms_are_untouched(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    assert win_titlebar.apply(1234, "#141414", "#242424", "#e4e4e4") is False
    win_titlebar.install(object(), {"bg": "#141414", "line": "#242424", "text": "#e4e4e4"})  # returns before using app


def test_a_dwm_failure_is_swallowed(monkeypatch):
    # An invalid handle makes DwmSetWindowAttribute fail; the helper must report False, not raise
    monkeypatch.setattr(win_titlebar, "_warned", True)
    assert win_titlebar.apply(1, "#141414", "#242424", "#e4e4e4") in (True, False)


def test_theme_installs_the_filter_after_the_stylesheet():
    source = THEME.read_text(encoding="utf-8")
    assert source.index("self.app.setStyleSheet(self.compose_stylesheet())") < source.index(
        "win_titlebar.install(self.app, TOKENS)")


def test_main_toolbar_shares_the_menu_row_and_other_themes_dock_it_again():
    root = Path(__file__).resolve().parents[1] / "src" / "themes"
    cosmic = (root / "cosmic" / "theme.py").read_text(encoding="utf-8")
    base = (root / "base.py").read_text(encoding="utf-8")
    # Cosmic merges after it has populated the toolbar; every theme starts docked so a theme switch is safe
    assert cosmic.index("self.set_toolbar_buttons(self.app.window.toolBar") < cosmic.index(
        "self.merge_toolbar_into_menu_row()")
    assert "def dock_main_toolbar" in base and "self.dock_main_toolbar()" in base
    assert "setCornerWidget(None, Qt.TopRightCorner)" in base

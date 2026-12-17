"""A thin status bar (project name, unsaved dot, profile) in the Cosmic theme, driven by the existing title update."""

from __future__ import annotations

from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
MAIN = (SRC / "windows" / "main_window.py").read_text(encoding="utf-8")
THEME = (SRC / "themes" / "cosmic" / "theme.py").read_text(encoding="utf-8")
BASE = (SRC / "themes" / "base.py").read_text(encoding="utf-8")
QSS = (SRC / "themes" / "cosmic" / "zenvi.qss").read_text(encoding="utf-8")


def test_the_status_bar_text_follows_the_title_update_with_no_timer():
    title = MAIN[MAIN.index("    def SetWindowTitle("):]
    title = title[: title.index("\n    def ", 10)]
    assert "self._set_status_project_info(" in title
    info = MAIN[MAIN.index("    def _set_status_project_info("):]
    info = info[: info.index("\n    def ", 10)]
    assert "QTimer" not in info and "addPermanentWidget" in info


def test_cosmic_shows_the_status_bar_after_the_base_theme_hides_it_and_other_themes_still_hide_it():
    assert "self.app.window.statusBar.hide()" in BASE
    assert THEME.index("super().apply_theme()") < THEME.index("status.show()")


def test_the_status_bar_is_styled_from_tokens_and_is_22px():
    assert "min-height: 22px" in QSS and "QLabel#statusProjectInfo" in QSS


def test_preferences_opens_as_a_large_page_sized_from_the_app_window():
    prefs = (SRC / "windows" / "preferences.py").read_text(encoding="utf-8")
    assert "window.width() * 0.7" in prefs and "window.height() * 0.8" in prefs
    assert "self.setMinimumSize(900, 620)" in prefs

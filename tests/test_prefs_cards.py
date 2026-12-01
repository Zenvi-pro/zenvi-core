"""Preferences shows each group of settings as a rounded card with a row per setting."""

from __future__ import annotations

from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
PREFS = (SRC / "windows" / "preferences.py").read_text(encoding="utf-8")
QSS = (SRC / "themes" / "cosmic" / "zenvi.qss").read_text(encoding="utf-8")


def test_rows_go_into_cards_and_a_heading_starts_a_new_card():
    assert 'card.setObjectName("prefCard")' in PREFS and 'row.setObjectName("prefRow")' in PREFS
    heading = PREFS[PREFS.index("# A heading: close the open card"):]
    heading = heading[:heading.index("tabWidget.layout().addWidget(label)")]
    assert "card_layout = None" in heading and 'label.setObjectName("prefGroupLabel")' in heading


def test_the_last_row_of_a_card_has_no_rule_under_it_and_cards_are_closed_at_the_end_of_a_page():
    assert 'last_row.setObjectName("prefRowLast")' in PREFS
    assert PREFS.index("            _close_card()\n            if category == \"AI\"") > PREFS.index("for param in params:")


def test_settings_and_dependencies_still_register_the_same_widgets():
    # the row frame wraps the original label and widget; registration (and enable/disable by dependency) is unchanged
    block = PREFS[PREFS.index('row.setObjectName("prefRow")'):]
    assert "self.register_setting_widget(param, widget, label)" in block[:400]


def test_cards_are_styled_from_tokens():
    for rule in ("QFrame#prefCard", "QFrame#prefRow", "QLabel#prefGroupLabel"):
        assert rule in QSS
    card = next(line for line in QSS.splitlines() if line.startswith("QFrame#prefCard {"))
    assert "{raised}" in card and "{hairline}" in card and "{radius_lg}" in card

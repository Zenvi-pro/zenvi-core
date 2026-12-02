"""Preferences shows settings the way Cursor's settings page does: a borderless card per group, a row per setting."""

from __future__ import annotations

from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
PREFS = (SRC / "windows" / "preferences.py").read_text(encoding="utf-8")
QSS = (SRC / "themes" / "cosmic" / "zenvi.qss").read_text(encoding="utf-8")


def _qss_line(start):
    return next(line for line in QSS.splitlines() if line.startswith(start))


def test_rows_go_into_cards_and_a_heading_starts_a_new_card():
    assert 'card.setObjectName("prefCard")' in PREFS and 'row.setObjectName("prefRow")' in PREFS
    heading = PREFS[PREFS.index("# A heading: close the open card"):]
    heading = heading[:heading.index("tabWidget.layout().addWidget(label)")]
    assert "card_layout = None" in heading and 'label.setObjectName("prefGroupLabel")' in heading


def test_rows_are_cursors_12_by_14_with_a_20px_gap_and_the_control_at_the_right():
    assert "layout_hbox.setContentsMargins(px(14), px(12), px(14), px(12))" in PREFS and "layout_hbox.setSpacing(px(20))" in PREFS
    assert "layout_hbox.addWidget(label, 1)" in PREFS  # the label takes the room, the control keeps its width


def test_rows_are_split_by_a_rule_inset_12px_not_a_full_width_border():
    assert "rule_layout.setContentsMargins(px(12), 0, px(12), 0)" in PREFS and 'rule.setObjectName("prefRule")' in PREFS
    assert "border-bottom" not in _qss_line("QFrame#prefRow")


def test_inputs_in_a_card_are_a_step_lighter_than_it_and_shortcuts_are_narrow_chips():
    assert "background: {hover}; border: 1px solid {hairline};" in QSS
    assert 'short = category == "Keyboard"' in PREFS and "widget.setSizeAdjustPolicy(QComboBox.AdjustToContents)" in PREFS


def test_controls_in_a_card_are_26px_so_a_row_is_65px_at_125_percent_like_cursors():
    line = next(line for line in QSS.splitlines() if "QFrame#prefCard QPushButton" in line)
    assert "min-height: 26px" in line and "max-height: 26px" in line and "padding: 0 10px" in line


def test_selection_is_cursors_neutral_grey_and_table_rows_and_dividers_are_flat():
    assert "background: {selected};" in QSS[QSS.index("QTreeView::item:selected"):QSS.index("QHeaderView {")]
    assert "QTableView::item, QTreeView::item { border-radius: 0; }" in QSS
    assert 'QFrame[frameShape="4"]' in QSS and "max-height: 1px" in QSS


def test_every_page_starts_with_its_title():
    assert 'title.setObjectName("prefPageTitle")' in PREFS
    title = _qss_line("QLabel#prefPageTitle")
    assert "font-size: {font_title}" in title and "font-weight: 500" in title


def test_settings_and_dependencies_still_register_the_same_widgets():
    block = PREFS[PREFS.index('row.setObjectName("prefRow")'):]
    assert "self.register_setting_widget(param, widget, label)" in block[:400]


def test_cards_are_the_field_fill_with_a_12px_radius_and_no_border():
    card = _qss_line("QFrame#prefCard {")
    assert "{field}" in card and "{radius_xl}" in card and "border: none" in card
    assert "{hairline}" in _qss_line("QFrame#prefRule")


def test_the_sidebar_items_are_cursors_12px_with_4_to_6px_padding():
    nav = QSS[QSS.index("QListWidget#prefsNav::item {"):]
    nav = nav[:nav.index(chr(10) + "}")]
    assert "font-size: {font_small}" in nav and "padding: 4px 8px" in nav and "min-height: 18px" in nav


def test_the_page_title_helper_does_not_reach_for_a_translation_function_it_cannot_see():
    """A staticmethod cannot see the `_` that Populate defines locally; it takes already-translated text."""
    helper = PREFS[PREFS.index("def _add_page_title("):]
    helper = helper[:helper.index("\n    _theme_swatches")]
    assert "_(" not in helper
    assert PREFS.count("self._add_page_title(layout, _(category))") == 2

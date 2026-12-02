"""Settings, About and Export open as tabs in the preview area (like Cursor's Settings tab), not as popups."""

from __future__ import annotations

from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
MAIN = (SRC / "windows" / "main_window.py").read_text(encoding="utf-8")
PREFS = (SRC / "windows" / "preferences.py").read_text(encoding="utf-8")
TABS = (SRC / "windows" / "page_tabs.py").read_text(encoding="utf-8")
QSS = (SRC / "themes" / "cosmic" / "zenvi.qss").read_text(encoding="utf-8")


def _body(source, name):
    start = source.index("    def %s(" % name)
    end = source.find("\n    def ", start + 10)
    return source[start:end if end != -1 else len(source)]


def test_the_preview_area_is_a_stack_with_the_preview_first_and_a_strip_that_starts_hidden():
    body = _body(MAIN, "_install_preview_pages")
    assert "self.previewStack.addWidget(contents)" in body and "dock.setWidget(host)" in body
    assert "self.pageTabs.hide()" not in body  # the preview always has its tab header
    assert "self._install_preview_pages()" in _body(MAIN, "__init__") or "self._install_preview_pages()" in MAIN


def test_settings_opens_as_a_tab_in_the_cosmic_theme_and_as_a_dialog_elsewhere():
    trigger = _body(MAIN, "actionPreferences_trigger")
    assert "self._open_settings_page()" in trigger and "cosmic_names()" in trigger
    assert trigger.index("self._open_settings_page()") < trigger.index("win = Preferences()")  # the old dialog is the fallback


def test_about_and_export_use_the_same_tab_path_with_the_dialog_as_the_fallback():
    for method, call in (("actionAbout_trigger", 'open_dialog_page("about"'), ("actionExportVideo_trigger", 'open_dialog_page("export"')):
        body = _body(MAIN, method)
        assert call in body and "exec_()" in body
        assert body.index(call) < body.index("exec_()")


def test_the_tab_close_button_rejects_a_dialog_so_it_can_stop_work_first():
    body = _body(MAIN, "_request_close_index")
    assert "dialog.reject()" in body and "self._close_page_index(" in body
    assert "dialog.finished.connect(" in _body(MAIN, "open_dialog_page")


def test_an_open_page_gets_most_of_the_height_and_the_timeline_comes_back_at_its_size():
    grow = _body(MAIN, "_grow_preview_area")
    assert "self._split_before_pages = (video.height(), timeline.height())" in grow
    assert "self.resizeDocks([video, timeline], [video_height, timeline_height], Qt.Vertical)" in grow
    assert "self._grow_preview_area(True)" in _body(MAIN, "open_page")
    assert "self._grow_preview_area(False)" in _body(MAIN, "_close_page_index")
    # the squeezed height is never what gets saved
    assert "before[1] if before else dock.height()" in MAIN


def test_the_profile_chooser_is_a_tab_that_applies_its_choice_and_restores_caching_when_it_finishes():
    body = _body(MAIN, "actionProfile_trigger")
    assert 'open_dialog_page("profile"' in body and "on_finished=profile_chosen" in body
    assert body.index('open_dialog_page("profile"') < body.index("win.exec_()")  # the dialog is still the fallback
    finish = body[body.index("def profile_chosen"):body.index("if self.open_dialog_page")]
    assert "ENABLE_PLAYBACK_CACHING = True" in finish and "apply_project_profile(" in finish
    assert "on_finished(result)" in _body(MAIN, "open_dialog_page")


def test_the_preview_tab_cannot_be_closed_and_the_strip_hides_when_only_it_is_left():
    assert "if index <= 0" in _body(MAIN, "_close_page_index")
    assert "self.pageTabs.setVisible(True)" in _body(MAIN, "_select_page")
    assert "closable=False" in _body(MAIN, "_install_preview_pages")


def test_settings_page_has_search_in_the_left_column_and_an_embedded_mode():
    nav = _body(PREFS, "_install_category_nav")
    assert "column.addWidget(self.txtSearch)" in nav and "column.addWidget(self.navList, 1)" in nav
    assert "layout.insertLayout(0, row)" in nav and "QKeySequence.Find" in nav
    embed = _body(PREFS, "embed")
    assert "setWindowFlags(Qt.Widget)" in embed and "self.buttonBox.hide()" in embed


def test_tab_strip_is_square_editor_tabs_in_the_theme():
    for rule in ("QWidget#pageTabs", "QFrame#pageTab[active=\"true\"]", "QPushButton#pageTabLabel", "QToolButton#pageTabClose"):
        assert rule in QSS
    assert "min-height: 35px" in QSS
    assert "def add_tab(self, title, closable=True)" in TABS and "closeRequested = pyqtSignal(int)" in TABS


def test_the_other_dialogs_with_nothing_to_return_open_as_tabs_too_with_the_popup_as_fallback():
    for method, call in (("actionAnimatedTitle_trigger", 'open_dialog_page("animated-title"'),
                         ("actionAnimation_trigger", 'open_dialog_page("animation"'),
                         ("actionTitle_trigger", 'open_dialog_page("title-editor"'),
                         ("actionEditTitle_trigger", '"title-edit:%s" % file_path'),
                         ("actionFile_Properties_trigger", 'open_dialog_page("file-properties:%s" % f.id'),
                         ("actionExportFiles_trigger", 'open_dialog_page("export-clips"')):
        body = _body(MAIN, method)
        assert call in body, method
        assert "exec_()" in body, method  # the old dialog stays as the fallback
    assert "on_closed=lambda: self.FileUpdated.emit(file_id)" in _body(MAIN, "actionEditTitle_trigger")


def test_a_removed_tab_button_is_hidden_at_once_not_when_qt_gets_to_deleting_it():
    body = TABS[TABS.index("def remove_tab"):TABS.index("def set_current")]
    assert body.index("frame.hide()") < body.index("frame.deleteLater()")
    assert "frame.setParent(None)" in body

"""The chat panel keeps Cursor's shapes: square tabs, one header, an 8px composer, a round send button."""

from __future__ import annotations

import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
CSS = (SRC / "chat_ui" / "chat.css").read_text(encoding="utf-8")
WEBKIT = (SRC / "chat_ui" / "chat-webkit.css").read_text(encoding="utf-8")
HTML = (SRC / "chat_ui" / "index.html").read_text(encoding="utf-8")
JS = (SRC / "chat_ui" / "chat.js").read_text(encoding="utf-8")
TOKENS = (SRC / "themes" / "cosmic" / "tokens.py").read_text(encoding="utf-8")


def _last_rule(css, selector):
    """The body of the last rule written for exactly *selector* (later rules win)."""
    bodies = re.findall(r"(?:^|[};/])\s*" + re.escape(selector) + r"\s*\{([^}]*)\}", css, re.M)
    assert bodies, selector
    return bodies[-1]


def test_tabs_are_square_with_a_hairline_between_them():
    tab = _last_rule(CSS, ".chat-tab")
    assert "border-radius: 0" in tab and "border-right: 1px solid var(--chat-border)" in tab
    assert "height: 35px" in tab
    assert "border-radius" not in _last_rule(CSS, ".chat-tab.active").replace("border-radius: 0", "")


def test_active_tab_is_the_panel_colour_and_the_strip_is_one_step_darker():
    assert "background: var(--chat-bg)" in _last_rule(CSS, ".chat-tab.active")
    assert "var(--chat-tabbar" in _last_rule(CSS, ".chat-tab")


def test_the_header_has_no_title_row_and_the_menu_holds_credits_history_and_panel_actions():
    header = HTML[HTML.index('id="chat-tab-bar"'):HTML.index('id="chat-messages"')]
    assert 'id="chat-preamble-label" style="display:none;"' in header
    menu = header[header.index('id="chat-overflow-menu"'):]
    for needed in ("chat-credits-badge", "chat-tab-history", "chat-trace-btn", "chat-gap-log-btn",
                   "chat-float-btn", "chat-hide-btn", "chat-clear-btn"):
        assert needed in menu, needed
    assert "chat-tab-add" in header and header.index("chat-tab-add") < header.index("chat-overflow-btn")


def test_tabs_are_added_to_the_scrolling_strip_not_the_bar():
    assert "tabsEl.appendChild(btn)" in JS
    assert "insertBefore(btn" not in JS[JS.index("function renderTabs"):JS.index("tabAddBtn.addEventListener")]


def test_composer_is_an_8px_card_with_the_field_fill_and_a_translucent_border():
    inner = _last_rule(CSS, ".chat-input-glow-inner")
    assert "border-radius: 8px" in inner and "var(--chat-input-bg)" in inner
    assert "var(--chat-border)" in _last_rule(CSS, ".chat-input-glow-wrap:not(.glow-active) .chat-input-glow-inner")
    focus = re.search(r"\.chat-input-glow-wrap\.glow-active \.chat-input-glow-inner\s*\{([^}]*)\}", WEBKIT).group(1)
    assert "--chat-accent" not in focus  # Cursor's focus border is a faint white, not blue


def test_send_button_is_round_and_the_model_is_plain_text():
    assert "border-radius: 50%" in _last_rule(CSS, ".chat-send-circle")
    model = _last_rule(CSS, ".chat-model-trigger")
    assert "border: none" in model and "background: transparent" in model


def test_mode_is_a_chip_with_a_two_row_menu_and_the_original_buttons_are_the_rows():
    assert 'id="chat-mode-chip"' in HTML
    menu = HTML[HTML.index('id="chat-mode-menu"'):]
    assert menu.index('id="chat-mode-agent"') < menu.index('id="chat-mode-plan"') < menu.index("</div>")
    assert "chat-mode-chip-label" in JS and "closeModeMenu" in JS


def test_chat_dock_has_no_title_bar_of_its_own_in_cosmic_and_the_menu_can_float_or_close_it():
    docking = (SRC / "classes" / "docking.py").read_text(encoding="utf-8")
    block = docking[docking.index('objectName() == "AIChatWindow"'):]
    assert 'return "hidden"' in block[:260]
    ui = (SRC / "windows" / "ai_chat_ui.py").read_text(encoding="utf-8")
    assert "def floatPanel" in ui and "def hidePanel" in ui


def test_credits_also_reach_the_status_bar():
    ui = (SRC / "windows" / "ai_chat_ui.py").read_text(encoding="utf-8")
    assert "set_status_credits" in ui
    assert "def set_status_credits" in (SRC / "windows" / "main_window.py").read_text(encoding="utf-8")


def test_translucent_cursor_values_are_composited_into_opaque_tokens():
    assert '"field": "#202020"' in TOKENS and '"hairline": "#282828"' in TOKENS
    assert '"text": "#f0f0f0"' in TOKENS


def test_slash_and_mention_lists_are_one_compact_line_with_a_neutral_highlight():
    assert "var(--accent-soft)" not in WEBKIT[WEBKIT.index(".chat-mention-item.active"):WEBKIT.index("Message enter animation")]
    row = WEBKIT[WEBKIT.index(".chat-command-item {"):]
    row = row[:row.index("}")]
    assert "display: flex" in row and "display: block" not in row
    assert 'chat-command-label {\n    display: none;' in WEBKIT
    assert ".chat-command-item.active, .chat-mention-item.active" in CSS

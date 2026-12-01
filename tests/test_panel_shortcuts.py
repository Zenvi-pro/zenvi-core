"""Collapse/expand keys for the left panels, chat and timeline must never steal an existing shortcut."""

from __future__ import annotations

import json
import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
MAIN = (SRC / "windows" / "main_window.py").read_text(encoding="utf-8")


def _taken():
    defaults = json.loads((SRC / "settings" / "_default.settings").read_text(encoding="utf-8"))
    return {key.strip().lower() for item in defaults if item.get("category") == "Keyboard"
            for key in str(item["value"]).split("|")}


def _panel_keys():
    block = MAIN[MAIN.index("PANEL_SHORTCUTS = ("):]
    block = block[: block.index("\n    )\n")]
    return re.findall(r'\("([^"]+)", "(\w+)"\)', block)


def test_the_collapse_keys_are_not_used_by_any_default_shortcut():
    keys = _panel_keys()
    assert [region for _key, region in keys] == ["media", "chat", "timeline"]
    taken = _taken()
    for key, region in keys:
        assert key.lower() not in taken, "%s (%s) is already a shortcut" % (key, region)
    assert len({key.lower() for key, _ in keys}) == 3


def test_shortcuts_are_installed_after_the_docks_exist_and_survive_a_shortcut_rebuild():
    restore = MAIN[MAIN.index("    def _restore_state_and_timeline("):]
    restore = restore[: restore.index("\n    def ", 10)]
    assert restore.index("self._dock_plan_with_media_tabs(hidden_names)") < restore.index("self._install_panel_shortcuts()")
    install = MAIN[MAIN.index("    def _install_panel_shortcuts("):]
    install = install[: install.index("\n    def ", 10)]
    assert "self._panel_shortcuts" in install and "self.shortcuts" not in install.replace("self._panel_shortcuts", "")


def test_collapsing_remembers_what_was_showing_and_restores_it():
    body = MAIN[MAIN.index("    def toggle_panel("):]
    body = body[: body.index("\n    def ", 10)]
    assert "memory[region] = showing" in body and "memory.get(region) or docks[:1]" in body


def test_layout_preset_keys_are_free_and_the_presets_cover_every_region():
    block = MAIN[MAIN.index("PRESET_SHORTCUTS = ("):]
    keys = re.findall(r'\("([^"]+)", "(\w+)"\)', block[: block.index(")\n", block.index("))") )])
    assert [name for _key, name in keys] == ["editor", "agent"]
    taken = _taken() | {key.lower() for key, _ in _panel_keys()}
    for key, name in keys:
        assert key.lower() not in taken, "%s (%s)" % (key, name)
    presets = MAIN[MAIN.index("LAYOUT_PRESETS = {"):MAIN.index("PRESET_SHORTCUTS")]
    assert presets.count('"media"') == 2 and presets.count('"chat"') == 2 and presets.count('"timeline"') == 2
    assert '"agent": {"media": False, "chat": True, "timeline": False}' in presets
    assert '"editor": {"media": True, "chat": True, "timeline": True}' in presets


def test_a_collapsed_panel_returns_at_the_size_it_had():
    body = MAIN[MAIN.index("    def toggle_panel("):]
    body = body[: body.index(chr(10) + "    def ", 10)]
    assert "sizes[region] = showing[0].height() if vertical else showing[0].width()" in body
    assert "self.resizeDocks([docks[0]], [size], Qt.Vertical if vertical else Qt.Horizontal)" in body

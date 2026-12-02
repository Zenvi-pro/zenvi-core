"""The Plan panel is one more vertical tab beside the media, not a panel on the right."""

from __future__ import annotations

import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
MAIN = (SRC / "windows" / "main_window.py").read_text(encoding="utf-8")
THEME = (SRC / "themes" / "cosmic" / "theme.py").read_text(encoding="utf-8")


def _method(name):
    start = MAIN.index("    def %s(" % name)
    return MAIN[start:MAIN.index("\n    def ", start + 10)]


def test_plan_joins_the_media_tab_group_after_the_saved_layout_is_restored():
    restore = _method("_restore_state_and_timeline")
    assert restore.index("self.restoreState(self.saved_state)") < restore.index("self._dock_plan_with_media_tabs(hidden_names)")


def test_plan_is_left_alone_when_the_user_closed_floated_or_already_grouped_it():
    body = _method("_dock_plan_with_media_tabs")
    assert '"dockPlan" in (hidden_names or ())' in body
    assert "plan.isFloating()" in body
    assert "plan in self.tabifiedDockWidgets(files)" in body
    assert body.index("self.tabifyDockWidget(files, plan)") < body.index("files.raise_()")  # Files stays the open tab


def test_the_plan_tab_has_a_rail_icon_that_exists():
    assert '("dockPlan", "nav-plan-review.svg")' in THEME
    assert (SRC / "themes" / "cosmic" / "images" / "nav-plan-review.svg").is_file()
    assert re.search(r'self\.setObjectName\("dockPlan"\)', (SRC / "windows" / "plan_dock_ui.py").read_text(encoding="utf-8"))


def test_a_layout_failure_is_logged_and_never_blocks_startup():
    body = _method("_dock_plan_with_media_tabs")
    assert "except Exception:" in body and "log.error(" in body and "exc_info=True" in body

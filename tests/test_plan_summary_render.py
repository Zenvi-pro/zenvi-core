"""The Plan panel showed the model's **bold** markers literally and ran the labels together."""

from __future__ import annotations

from pathlib import Path

PLAN_JS = Path(__file__).resolve().parents[1] / "src" / "plan_ui" / "plan.js"


def test_summary_is_rendered_not_dropped_in_as_raw_text():
    source = PLAN_JS.read_text(encoding="utf-8")
    assert "summaryEl.innerHTML = renderSummary(plan.summary)" in source
    assert "summaryEl.textContent = plan.summary" not in source


def test_summary_text_is_escaped_before_any_markup_is_added():
    source = PLAN_JS.read_text(encoding="utf-8")
    body = source[source.index("function renderSummary"):]
    body = body[: body.index("\n    }\n")]
    assert body.index("&amp;") < body.index("<strong>")  # escape first, then add our own tags
    assert "&lt;" in body and "&gt;" in body

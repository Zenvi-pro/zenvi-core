"""A list written straight under a sentence must still render as a list (it collapsed into the paragraph)."""

from __future__ import annotations

from classes.markdown_lists import ensure_blank_line_before_lists as fix


def test_a_blank_line_is_added_between_a_sentence_and_its_list():
    assert fix("Project Files:\n- a\n- b") == "Project Files:\n\n- a\n- b"
    assert fix("Steps:\n1. one\n2. two") == "Steps:\n\n1. one\n2. two"


def test_a_well_formed_list_is_left_alone():
    text = "Intro\n\n- a\n- b\n\nOutro"
    assert fix(text) == text


def test_items_of_one_list_are_not_separated():
    assert fix("x:\n- a\n- b\n- c") == "x:\n\n- a\n- b\n- c"


def test_nested_items_and_wrapped_lines_stay_in_their_list():
    text = "x:\n- a\n  - nested\n  wrapped text\n- b"
    assert fix(text) == "x:\n\n- a\n  - nested\n  wrapped text\n- b"


def test_code_fences_are_never_edited():
    text = "Code:\n```\n- not a list\n1. nor this\n```\nafter"
    assert fix(text) == text


def test_plain_text_and_empty_input_pass_through():
    assert fix("") == ""
    assert fix("one line - with a dash") == "one line - with a dash"
    assert fix("a\nb") == "a\nb"


def test_the_collapsed_list_now_renders_as_a_list():
    markdown = __import__("pytest").importorskip("markdown")
    html = markdown.markdown(fix("Project Files:\n- a\n- b"), extensions=["extra"])
    assert "<ul>" in html and html.count("<li>") == 2
    assert "<ul>" not in markdown.markdown("Project Files:\n- a\n- b", extensions=["extra"])

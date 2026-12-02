"""Make assistant markdown render lists the way people read them.

Python-Markdown only starts a list after a blank line, but models routinely write a sentence and the list
straight under it. Without the blank line the whole list collapses into the paragraph above it
("Project Files: - clip_1 - 5 s - clip_2 - 6 s"). This inserts the missing blank line, leaving code blocks and
lists that are already well formed untouched.
"""

import re

_LIST_ITEM = re.compile(r"^ {0,3}(?:[-*+]|\d{1,3}[.)])\s+\S")
_FENCE = re.compile(r"^\s*(```|~~~)")


def ensure_blank_line_before_lists(text):
    """Return *text* with a blank line before every list that directly follows a paragraph line."""
    if not text or "\n" not in text:
        return text
    out = []
    in_fence = False
    prev_blank = True
    prev_in_list = False
    for line in text.split("\n"):
        if _FENCE.match(line):
            in_fence = not in_fence
        is_item = not in_fence and bool(_LIST_ITEM.match(line))
        if is_item and out and not prev_blank and not prev_in_list:
            out.append("")
        out.append(line)
        blank = line.strip() == ""
        # Indented lines under an item (nested items, wrapped text) belong to the same list
        prev_in_list = is_item or (prev_in_list and not blank and line[:1] in (" ", "\t"))
        prev_blank = blank
    return "\n".join(out)

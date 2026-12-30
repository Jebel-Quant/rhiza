"""No line of prose may turn into a heading on the docs site (#2085).

GitHub needs a space after the ``#`` of a heading. Python-Markdown, which the site uses, does
not: a wrapped line starting with an issue number became a top-level heading. markdownlint
follows GitHub's rule, so it cannot see this.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_PAGES = [_ROOT / "README.md", *sorted((_ROOT / "docs").rglob("*.md"))]
_FENCE = re.compile(r"^[\s>]*(?:```|~~~)")
# At the start of a line, or of a line inside a quote or an indented list item.
_HEADING_WITHOUT_SPACE = re.compile(r"^(?:> ?| {4})*#{1,6}[^#\s]")


def _accidental_headings(text: str) -> list[str]:
    """Return the lines outside code fences that only Python-Markdown reads as headings."""
    found, fenced = [], False
    for number, line in enumerate(text.splitlines(), 1):
        if _FENCE.match(line):
            fenced = not fenced
        elif not fenced and _HEADING_WITHOUT_SPACE.match(line):
            found.append(f"{number}: {line}")
    return found


@pytest.mark.parametrize("page", _PAGES, ids=lambda page: page.relative_to(_ROOT).as_posix())
def test_no_line_becomes_a_heading_by_accident(page: Path) -> None:
    """Rewrap a reported line so that it does not start with ``#``."""
    assert not _accidental_headings(page.read_text(encoding="utf-8"))


@pytest.mark.parametrize("line", ["#1545 was fixed", "> #1545 was fixed", "    #1545 was fixed"])
def test_an_issue_number_at_the_start_of_a_line_is_found(line: str) -> None:
    """Positive control: the pages above are clean, so only this shows the check works."""
    assert _accidental_headings(f"Text\n{line}\n") == [f"2: {line}"]


def test_headings_and_code_are_left_alone() -> None:
    """A real heading, a number within a line and a comment in a code block all pass."""
    assert not _accidental_headings("# Title\n\nSee #1545.\n\n```bash\n#comment\n```\n")

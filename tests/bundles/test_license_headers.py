"""Every file a bundle ships must state its copyright and license (#1953, #1956).

OpenSSF Best Practices gold asks for both in each source file. A consumer cannot add them to
a synced file: the next sync overwrites the change and `check-managed-files` refuses it. So
the header has to be right here.

The rule covers every shipped file, not only program code, so a new file type is checked
without anyone extending a list. A file that cannot carry the header is exempted below, with
the reason.
"""

from __future__ import annotations

import re
import subprocess  # nosec B404
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]

# Why each of these carries no header. Keyed by file name, or by suffix for a whole format.
_EXEMPT = {
    ".json": "JSON has no comments",
    ".python-version": "CI jobs read it with `cat`, so a comment would become part of the version",
    "LICENSE": "it is the license text itself",
}


def _exemption(path: Path) -> str | None:
    """Return the `_EXEMPT` key that covers ``path``, or None if it needs the header."""
    return next((key for key in (path.name, path.suffix) if key in _EXEMPT), None)


def _shipped() -> list[Path]:
    """Return every tracked file under ``bundles/``."""
    result = subprocess.run(  # nosec B603 B607
        ["git", "ls-files", "-z", "bundles"], cwd=_ROOT, capture_output=True, text=True, check=True
    )
    return [_ROOT / name for name in result.stdout.split("\0") if name]


_SHIPPED = _shipped()
_COVERED = [path for path in _SHIPPED if _exemption(path) is None]


def _expected_header(path: Path) -> list[str]:
    """Return the two header lines in the comment syntax of ``path``.

    The copyright line is taken from ``LICENSE``, so the two cannot disagree.
    """
    text = (_ROOT / "LICENSE").read_text(encoding="utf-8")
    assert text.startswith("MIT License"), "LICENSE is no longer MIT, so the SPDX line below is wrong"
    match = re.search(r"^Copyright \(c\) .+$", text, re.MULTILINE)
    assert match, "LICENSE names no copyright holder"
    opening, closing = {".md": ("<!-- ", " -->"), ".go": ("// ", "")}.get(path.suffix, ("# ", ""))
    return [f"{opening}{line}{closing}" for line in (match.group(0), "SPDX-License-Identifier: MIT")]


def test_bundles_ship_files() -> None:
    """The scan must find files, or the parametrized test below checks nothing."""
    assert _COVERED, "no tracked file that needs a header was found under bundles/"


def test_every_exemption_is_still_needed() -> None:
    """An exemption that matches no shipped file must be dropped."""
    unused = set(_EXEMPT) - {_exemption(path) for path in _SHIPPED}
    assert not unused, f"_EXEMPT entries {sorted(unused)} match no shipped file -- drop them"


@pytest.mark.parametrize("path", _COVERED, ids=lambda p: str(p.relative_to(_ROOT)))
def test_shipped_file_has_the_license_header(path: Path) -> None:
    """The header must be the first two lines, below a shebang or the opening of front matter.

    Front matter must open on the first line, so there the header is a YAML comment inside it.
    """
    lines = path.read_text(encoding="utf-8").splitlines()
    expected = _expected_header(path)
    if lines and lines[0].startswith("#!"):
        lines = lines[1:]
    elif lines and lines[0] == "---":
        lines = lines[1:]
        expected = _expected_header(path.with_suffix(".yml"))
    assert lines[:2] == expected, f"{path.relative_to(_ROOT)} must start with:\n" + "\n".join(expected)


def test_the_go_header_is_not_part_of_the_package_doc() -> None:
    """A blank line must follow the header in Go, or godoc prints it as the package's text."""
    files = [path for path in _COVERED if path.suffix == ".go"]
    assert files, "no Go file found under bundles/"
    glued = [str(p.relative_to(_ROOT)) for p in files if p.read_text(encoding="utf-8").splitlines()[2] != ""]
    assert not glued, f"add a blank line below the license header in {glued}"

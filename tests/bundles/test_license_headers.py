"""Every Python file a bundle ships must state its copyright and license (#1953).

OpenSSF Best Practices gold asks for both in each source file. A consumer cannot add them to
a synced file: the next sync overwrites the change and `check-managed-files` refuses it. So
the header has to be right here.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_SHIPPED = sorted((_ROOT / "bundles").rglob("*.py"))


def _expected_header() -> list[str]:
    """Return the two header lines, with the copyright line taken from ``LICENSE``."""
    text = (_ROOT / "LICENSE").read_text(encoding="utf-8")
    assert text.startswith("MIT License"), "LICENSE is no longer MIT, so the SPDX line below is wrong"
    match = re.search(r"^Copyright \(c\) .+$", text, re.MULTILINE)
    assert match, "LICENSE names no copyright holder"
    return [f"# {match.group(0)}", "# SPDX-License-Identifier: MIT"]


def test_bundles_ship_python_files() -> None:
    """The scan must find files, or the parametrized test below checks nothing."""
    assert _SHIPPED, "no Python file found under bundles/"


@pytest.mark.parametrize("path", _SHIPPED, ids=lambda p: str(p.relative_to(_ROOT)))
def test_shipped_python_file_has_the_license_header(path: Path) -> None:
    """The header must be the first two lines, below a shebang if there is one."""
    lines = path.read_text(encoding="utf-8").splitlines()
    if lines and lines[0].startswith("#!"):
        lines = lines[1:]
    expected = _expected_header()
    assert lines[:2] == expected, f"{path.relative_to(_ROOT)} must start with:\n" + "\n".join(expected)

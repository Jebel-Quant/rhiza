"""README.md's `make help` block must list the targets `make help` prints (#1996).

The block sits between the ``MAKE_HELP_START`` and ``MAKE_HELP_END`` markers. The language
bundles ship an ``update-readme-help`` hook that rewrites it in consumer repositories, but
this repository's own pre-commit config does not carry that hook, so a new ``rhiza-task`` pin
or a new target in ``local.mk`` left the block stale twice (#1581, #1996).

Only the target names are compared. The descriptions and the table layout are the CLI's.
Asking the CLI needs uv and the network: a local run without them skips, a CI run fails.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

from tests.util import run_make, strip_ansi

_ROOT = Path(__file__).resolve().parents[2]
_BLOCK = re.compile(r"<!-- MAKE_HELP_START -->\n(.*?)<!-- MAKE_HELP_END -->", re.DOTALL)

# A task row starts with one space and a repo-owned target with two. Continuation lines are
# indented to a later column. The table cuts a long name short with an ellipsis.
_TARGET = re.compile(r"^ {1,2}([a-z][a-z0-9_-]*…?)(?= )", re.MULTILINE)
_TABLE_HEADER = "task"

# One target from the CLI and one from local.mk, so a parser that lost either half fails.
_ANCHORS = {"install", "sync-self"}


def _targets(text: str) -> set[str]:
    """Return the target names a `make help` listing shows.

    Args:
        text: The output of `make help`, or README.md's copy of it.

    Returns:
        The names, without the table's header.
    """
    return set(_TARGET.findall(text)) - {_TABLE_HEADER}


@pytest.fixture(scope="module")
def readme_targets() -> set[str]:
    """Return the target names in README.md's block.

    Returns:
        The names listed between the two markers.
    """
    match = _BLOCK.search((_ROOT / "README.md").read_text(encoding="utf-8"))
    assert match, "README.md has lost its MAKE_HELP_START/MAKE_HELP_END block"
    return _targets(match.group(1))


@pytest.fixture
def help_targets(logger) -> set[str]:
    """Return the target names `make help` prints with the pinned CLI.

    Args:
        logger: The test logger.

    Returns:
        The names `make help` lists.
    """
    # 80 columns is the width the block is rendered at; it decides which names are cut short.
    result = run_make(logger, ["help"], check=False, dry_run=False, env={**os.environ, "COLUMNS": "80"}, cwd=_ROOT)
    if result.returncode != 0:
        report = pytest.fail if os.environ.get("CI") else pytest.skip
        report(f"`make help` did not run (offline?):\n{result.stderr[-400:]}")
    return _targets(strip_ansi(result.stdout))


def test_the_readme_block_is_parsed(readme_targets: set[str]) -> None:
    """The block yields targets from both halves of the listing.

    Args:
        readme_targets: The names in README.md's block.
    """
    assert readme_targets >= _ANCHORS


def test_the_readme_block_lists_what_make_help_prints(readme_targets: set[str], help_targets: set[str]) -> None:
    """README.md lists every target `make help` prints, and no other.

    Args:
        readme_targets: The names in README.md's block.
        help_targets: The names `make help` prints.
    """
    assert help_targets >= _ANCHORS, "`make help` was not parsed, so this comparison would measure nothing"
    drift = {
        "missing": sorted(help_targets - readme_targets),
        "no longer printed": sorted(readme_targets - help_targets),
    }
    assert not any(drift.values()), (
        f"README.md's `make help` block is out of date: {drift}. "
        "Replace the text between the MAKE_HELP markers with the output of `make help`."
    )

"""Decide whether the checked-out commit is a merged release that still needs its tag.

rhiza_tag.yml runs this on every push to the default branch that changes CHANGELOG.md. A
release commit is recognised by two things that have to agree: its subject,
``chore: release vX.Y.Z`` (GitHub appends `` (#123)`` on a squash merge), and the newest
heading in CHANGELOG.md. An edited changelog alone therefore never publishes anything.

Prints ``tag=vX.Y.Z`` to GITHUB_OUTPUT, or ``tag=`` when there is nothing to release.
Run it with ``uv run --no-project --with packaging`` from the repository root.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess  # nosec B404 - fixed git argument vectors, never shell=True
import sys
from pathlib import Path

from packaging.version import InvalidVersion, Version

_SUBJECT = re.compile(r"chore: release (?P<tag>v\d+\.\d+\.\d+[0-9A-Za-z.+-]*)(?: \(#\d+\))?")
_HEADING = re.compile(r"^## \[v?(?P<version>\d[^\]]*)\]", re.MULTILINE)


class ReleaseTagError(ValueError):
    """Refuse to tag a commit that claims to be a release but contradicts itself."""


def _git(*args: str) -> str:
    """Return the output of a git command run in the current directory."""
    git = shutil.which("git") or "/usr/bin/git"
    result = subprocess.run(  # noqa: S603  # nosec B603 -- fixed argv, no shell
        [git, *args], capture_output=True, text=True, check=True
    )
    return result.stdout


def _version(tag: str) -> Version | None:
    """Parse a tag as a version, or return None when it is not one."""
    try:
        return Version(tag.removeprefix("v"))
    except InvalidVersion:
        return None


def pending_tag(subject: str, changelog: str, tags: list[str]) -> str | None:
    """Return the tag this commit still needs, or None when it is not an untagged release.

    Args:
        subject: The commit's subject line.
        changelog: The text of CHANGELOG.md at that commit.
        tags: Every existing tag.

    Returns:
        The tag to create, e.g. ``v1.2.3``, or None.

    Raises:
        ReleaseTagError: The subject names a release the changelog or the tags contradict.
    """
    match = _SUBJECT.fullmatch(subject.strip())
    if match is None or match["tag"] in tags:
        return None
    tag = match["tag"]
    version = _version(tag)
    if version is None:
        message = f"{tag} is not a valid version"
        raise ReleaseTagError(message)
    heading = _HEADING.search(changelog)
    newest = heading["version"] if heading else "none"
    if newest != tag.removeprefix("v"):
        message = f"The commit releases {tag}, but the newest version in CHANGELOG.md is {newest}"
        raise ReleaseTagError(message)
    released = [known for known in map(_version, tags) if known is not None]
    if released and version <= max(released):
        message = f"{tag} is not newer than the latest tag, v{max(released)}"
        raise ReleaseTagError(message)
    return tag


def main() -> int:
    """Write the pending tag to GITHUB_OUTPUT, reporting a contradiction as an error."""
    try:
        subject = _git("log", "-1", "--format=%s")
        changelog = Path("CHANGELOG.md")
        text = changelog.read_text(encoding="utf-8") if changelog.is_file() else ""
        tag = pending_tag(subject, text, _git("tag", "--list").split())
    except ReleaseTagError as error:
        print(f"::error::{error}. Nothing was tagged.")
        return 1
    print(f"Release to tag: {tag}" if tag else "::notice::Not an untagged release commit; nothing to do.")
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as output:
        print(f"tag={tag or ''}", file=output)
    return 0


if __name__ == "__main__":
    sys.exit(main())

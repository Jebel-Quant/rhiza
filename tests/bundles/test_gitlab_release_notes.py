r"""GitLab's release notes are readable and link only to what was published (#2045).

``release:finalize`` built its text with ``\n`` inside a double-quoted string, which the
shell leaves as two characters, so the release page showed ``\n\n### PyPI Package``. It
also linked to PyPI whenever pyproject.toml named a package, published or not. The job's
own shell runs here against a fake ``curl`` that records the description it is given.
"""

from __future__ import annotations

import os
import shutil
import subprocess  # nosec B404 - runs the shipped job against a fake curl
import sys
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]
_RELEASE = _ROOT / "bundles/gitlab/.gitlab/workflows/rhiza_release.yml"
# The job's image is Alpine, whose shell is not bash.
_SH = shutil.which("sh")
_PYPROJECT = '[project]\nname = "demo"\n'
_PRIVATE = _PYPROJECT + 'classifiers = ["Private :: Do Not Upload"]\n'
_WHEEL = "demo-1.2.3-py3-none-any.whl"

# --data-urlencode sends the value as written; plain --data would let an `&` cut it short.
_FAKE_CURL = """#!/bin/sh
while [ $# -gt 0 ]; do
  if [ "$1" = --data-urlencode ]; then printf '%s' "$2" > "$FAKE_LOG"; fi
  shift
done
"""

pytestmark = pytest.mark.skipif(_SH is None, reason="sh not available")


def _description(tmp_path: Path, pyproject: str | None, dist: str | None, feed: str = "") -> str:
    """Run release:finalize for v1.2.3 and return the description it sends.

    Args:
        tmp_path: pytest's temporary directory.
        pyproject: The project's pyproject.toml, or None for a project without one.
        dist: The one file in dist/, or None for an empty folder.
        feed: PYPI_REPOSITORY_URL.

    Returns:
        The release description.
    """
    project, bin_dir, log = tmp_path / "project", tmp_path / "bin", tmp_path / "curl.log"
    (project / "dist").mkdir(parents=True)
    bin_dir.mkdir()
    if pyproject is not None:
        (project / "pyproject.toml").write_text(pyproject)
    if dist is not None:
        (project / "dist" / dist).touch()
    for name, body in (("curl", _FAKE_CURL), ("python3", f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')):
        (bin_dir / name).write_text(body)
        (bin_dir / name).chmod(0o755)
    (script,) = yaml.safe_load(_RELEASE.read_text(encoding="utf-8"))["release:finalize"]["script"]
    subprocess.run(  # nosec B603
        [str(_SH), "-e", "-c", script],
        cwd=project,
        env={
            **os.environ,
            "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
            "CI_COMMIT_TAG": "v1.2.3",
            "CI_JOB_TOKEN": "job-token",
            "PYPI_REPOSITORY_URL": feed,
            "FAKE_LOG": str(log),
        },
        capture_output=True,
        check=True,
        timeout=60,
    )
    return log.read_text().removeprefix("description=")


@pytest.mark.parametrize("dist", [_WHEEL, "demo-1.2.3.tar.gz"])
def test_a_published_package_is_linked_on_its_own_line(tmp_path, dist):
    """Real line breaks, so GitLab renders a heading and a link."""
    assert _description(tmp_path, _PYPROJECT, dist).splitlines() == [
        "Release v1.2.3",
        "",
        "### PyPI Package",
        "",
        "[demo](https://pypi.org/project/demo/1.2.3/)",
    ]


def test_a_custom_feed_is_linked_instead_of_pypi(tmp_path):
    """The package went to the feed, so that is where the link points."""
    description = _description(tmp_path, _PYPROJECT, _WHEEL, feed="https://feed.example/simple?a=1&b=2")
    assert description.endswith("### Custom Feed Package\n\n[demo](https://feed.example/simple?a=1&b=2)")


@pytest.mark.parametrize(
    ("pyproject", "dist"),
    [(_PRIVATE, _WHEEL), (_PYPROJECT, None), (None, "demo-1.2.3.crate")],
    ids=["private", "nothing-built", "rust"],
)
def test_an_unpublished_package_gets_no_link(tmp_path, pyproject, dist):
    """release:pypi skips all three, so a link would lead nowhere."""
    assert _description(tmp_path, pyproject, dist) == "Release v1.2.3"

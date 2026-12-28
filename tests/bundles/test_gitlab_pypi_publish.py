"""GitLab's release:pypi job gets as far as uploading (#2044).

The job ran ``uv pip install twine`` with no virtual environment. uv refuses that, so the
job failed in ``before_script`` and no GitLab release ever reached PyPI. The job's own
lines run here against a fake ``uv`` that refuses the same way and a fake ``uvx`` that logs
its arguments.
"""

from __future__ import annotations

import shutil
import subprocess  # nosec B404 - runs the shipped job against fake tools
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]
_RELEASE = _ROOT / "bundles/gitlab/.gitlab/workflows/rhiza_release.yml"
_BASH = shutil.which("bash")

# What uv does in a job without a virtual environment.
_FAKE_UV = """#!/bin/sh
[ "$1" = pip ] && { echo "error: No virtual environment found" >&2; exit 2; }
exit 0
"""
_FAKE_UVX = '#!/bin/sh\necho "$*" >> "$FAKE_LOG"\n'

pytestmark = pytest.mark.skipif(_BASH is None, reason="bash not available")


def _publish(tmp_path: Path, feed: str = "", classifier: str = "", dist: str = "demo-1.2.3.tar.gz"):
    """Run release:pypi's before_script and script as one shell, as GitLab does.

    Args:
        tmp_path: pytest's temporary directory.
        feed: PYPI_REPOSITORY_URL.
        classifier: A line for pyproject.toml.
        dist: The one file release:build left in dist/.

    Returns:
        The finished process, and the uvx command lines it ran.
    """
    project, bin_dir, log = tmp_path / "project", tmp_path / "bin", tmp_path / "uvx.log"
    (project / "dist").mkdir(parents=True)
    (project / "dist" / dist).touch()
    (project / "pyproject.toml").write_text(f'[project]\nname = "demo"\n{classifier}\n')
    (project / ".python-version").write_text("3.12\n")
    bin_dir.mkdir()
    log.touch()
    for name, body in (("uv", _FAKE_UV), ("uvx", _FAKE_UVX)):
        (bin_dir / name).write_text(body)
        (bin_dir / name).chmod(0o755)
    # Only these: a twine that happens to be installed here must not rescue the job.
    for tool in ("cat", "grep"):
        (bin_dir / tool).symlink_to(str(shutil.which(tool)))
    job = yaml.safe_load(_RELEASE.read_text(encoding="utf-8"))["release:pypi"]
    result = subprocess.run(  # nosec B603
        [str(_BASH), "-eo", "pipefail", "-c", "\n".join([*job["before_script"], *job["script"]])],
        cwd=project,
        env={"PATH": str(bin_dir), "PYPI_REPOSITORY_URL": feed, "PYPI_TOKEN": "pypi-token", "FAKE_LOG": str(log)},
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    return result, log.read_text().splitlines()


@pytest.mark.parametrize("feed", ["", "https://feed.example/simple"])
def test_a_distribution_is_uploaded(tmp_path, feed):
    """The bug: the job stopped before twine ran, for PyPI and for a custom feed."""
    result, commands = _publish(tmp_path, feed=feed)
    assert result.returncode == 0, result.stderr
    (command,) = commands
    assert command.startswith("twine@")
    assert command.endswith("dist/demo-1.2.3.tar.gz")
    assert ("--repository-url https://feed.example/simple" in command) is bool(feed)
    # twine exits 1 on --skip-existing for anything but PyPI.
    assert ("--skip-existing" in command) is not bool(feed)


@pytest.mark.parametrize(
    "kwargs",
    [{"classifier": 'classifiers = ["Private :: Do Not Upload"]'}, {"dist": "demo-1.2.3.crate"}],
    ids=["private", "no-python-distribution"],
)
def test_nothing_else_is_uploaded(tmp_path, kwargs):
    """A private package, or a release without a wheel or sdist, ends green with no upload."""
    result, commands = _publish(tmp_path, **kwargs)
    assert result.returncode == 0, result.stderr
    assert commands == []

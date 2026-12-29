"""The shell scripts the bundles ship parse, stop on errors, and recover as documented (#2048).

``tests/shell/test_scripts.sh`` used to check ``bootstrap.sh``. Nothing ran it, so nobody
saw that it had crashed on its first check since the root ``.devcontainer/`` was removed.
These tests are part of ``make test`` and find the scripts themselves, so a new one is
covered the day it ships. ``bootstrap.sh`` runs for real, with fake tools and a throwaway
home folder, because the documentation promises what it does when a step fails.
"""

from __future__ import annotations

import shutil
import subprocess  # nosec B404 - runs shipped scripts against fake tools
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPTS = sorted(path.relative_to(_ROOT).as_posix() for path in (_ROOT / "bundles").rglob("*.sh"))
_BOOTSTRAP = _ROOT / "bundles/devcontainer/.devcontainer/bootstrap.sh"
_REFERENCE = _ROOT / "docs/reference/SHELL_SCRIPTS.md"

# Sourced into a job's own shell: strict mode there would change the job, not the script.
_SOURCED = {
    "bundles/gitlab/.gitlab/scripts/rhiza_toolchain.sh",
    "bundles/gitlab-tests/.gitlab/scripts/rhiza_python_version.sh",
}

_BASH = shutil.which("bash")
pytestmark = pytest.mark.skipif(_BASH is None, reason="bash not available")


def test_the_scan_finds_the_shipped_scripts():
    """Positive control: an empty scan would pass every test below."""
    assert _BOOTSTRAP.relative_to(_ROOT).as_posix() in _SCRIPTS
    assert set(_SCRIPTS) > _SOURCED


@pytest.mark.parametrize("path", _SCRIPTS)
def test_the_script_parses(path):
    """``bash -n`` reads the whole file without running it."""
    result = subprocess.run(  # nosec B603
        [str(_BASH), "-n", str(_ROOT / path)], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("path", sorted(set(_SCRIPTS) - _SOURCED))
def test_an_executed_script_names_bash_and_uses_strict_mode(path):
    """Without strict mode a failed step is followed by the next one."""
    lines = (_ROOT / path).read_text(encoding="utf-8").splitlines()
    assert lines[0] in {"#!/bin/bash", "#!/usr/bin/env bash"}
    assert "set -euo pipefail" in lines


@pytest.mark.parametrize("path", _SCRIPTS)
def test_the_reference_describes_the_script(path):
    """docs/reference/SHELL_SCRIPTS.md left out the two GitLab scripts."""
    assert f"`{path}`" in _REFERENCE.read_text(encoding="utf-8")


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """A project with a Python pin and hooks, beside a folder of tools that all succeed.

    Args:
        tmp_path: pytest's temporary directory.

    Returns:
        The project folder.
    """
    root, bin_dir = tmp_path / "project", tmp_path / "bin"
    root.mkdir()
    bin_dir.mkdir()
    (tmp_path / "home").mkdir()
    (root / ".python-version").write_text("3.12\n")
    (root / ".pre-commit-config.yaml").touch()
    for tool in ("make", "uv", "uvx"):
        _fake(root, tool, 0)
    return root


def _fake(project: Path, tool: str, status: int) -> None:
    """Give *project* a *tool* that does nothing and exits with *status*."""
    path = project.parent / "bin" / tool
    path.write_text(f"#!/bin/sh\nexit {status}\n")
    path.chmod(0o755)


def _bootstrap(project: Path) -> subprocess.CompletedProcess[str]:
    """Run bootstrap.sh in *project*, with its own home folder and only the fake tools."""
    bin_dir = project.parent / "bin"
    return subprocess.run(  # nosec B603
        [str(_BASH), str(_BOOTSTRAP)],
        cwd=project,
        env={"HOME": str(project.parent / "home"), "INSTALL_DIR": str(bin_dir), "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )


def test_bootstrap_sets_up_the_container(project):
    """Every step succeeds, and later shells find uv."""
    result = _bootstrap(project)
    assert result.returncode == 0, result.stderr
    assert "Using Python version from .python-version: 3.12" in result.stdout
    assert "WARNING" not in result.stdout
    assert str(project.parent / "bin") in (project.parent / "home/.bashrc").read_text()


def test_bootstrap_stops_without_a_python_version(project):
    """Fatal, and it says what to do."""
    (project / ".python-version").unlink()
    result = _bootstrap(project)
    assert result.returncode == 1
    assert "Suggested fix: Ensure .python-version file exists" in result.stdout


def test_bootstrap_stops_when_the_install_fails(project):
    """Fatal: a container without its dependencies is not ready."""
    _fake(project, "make", 2)
    result = _bootstrap(project)
    assert result.returncode == 1
    assert "make install failed" in result.stdout
    assert "Bootstrap completed" not in result.stdout


@pytest.mark.parametrize(
    ("tool", "warning"), [("uv", "Marimo installation failed"), ("uvx", "Pre-commit hook installation failed")]
)
def test_bootstrap_continues_without_an_optional_tool(project, tool, warning):
    """Marimo and the commit hook can be installed later."""
    _fake(project, tool, 1)
    result = _bootstrap(project)
    assert result.returncode == 0, result.stderr
    assert f"{warning} (non-critical)" in result.stdout
    assert "Bootstrap completed successfully" in result.stdout

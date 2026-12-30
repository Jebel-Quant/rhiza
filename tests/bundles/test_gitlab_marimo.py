"""The GitLab notebook job fails when it cannot find out where the notebooks are (#1989).

The folder comes from ``rhiza-task print marimo_folder``. A failed lookup used to fall back
to ``marimo`` with its error discarded, and a missing folder is a legitimate "nothing to
run", so the job went green having run nothing. The job's own shell runs here against a
fake ``uvx``.
"""

from __future__ import annotations

import os
import shutil
import subprocess  # nosec B404 - runs the shipped job against a fake uvx
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]
_WORKFLOW = _ROOT / "bundles/gitlab-marimo/.gitlab/workflows/rhiza_marimo.yml"
_BASH = shutil.which("bash")

pytestmark = pytest.mark.skipif(_BASH is None, reason="bash not available")


def _run_job(tmp_path: Path, uvx: str) -> subprocess.CompletedProcess[str]:
    """Run the job's script in an empty project.

    ``-e`` is left out although GitLab sets it: the script must stop on its own.

    Args:
        tmp_path: pytest's temporary directory.
        uvx: The body of the fake ``uvx``.

    Returns:
        The finished process.
    """
    project, bin_dir = tmp_path / "project", tmp_path / "bin"
    project.mkdir()
    bin_dir.mkdir()
    fake = bin_dir / "uvx"
    fake.write_text(f"#!/bin/sh\n{uvx}\n")
    fake.chmod(0o755)
    # GitLab runs the entries in order in one shell.
    script = "\n".join(yaml.safe_load(_WORKFLOW.read_text(encoding="utf-8"))["marimo:notebooks"]["script"])
    return subprocess.run(  # nosec B603
        [str(_BASH), "-c", script],
        cwd=project,
        env={**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"},
        capture_output=True,
        text=True,
        check=False,
    )


def test_a_failed_lookup_fails_the_job_and_shows_why(tmp_path):
    """The tool's own error reaches the log, and no other folder is tried."""
    result = _run_job(tmp_path, 'echo "no such setting" >&2; exit 2')
    assert result.returncode == 1
    assert "no such setting" in result.stderr
    assert "Searching notebooks" not in result.stdout


def test_a_project_without_notebooks_passes(tmp_path):
    """A lookup that works and names an absent folder leaves nothing to run."""
    result = _run_job(tmp_path, "echo docs/notebooks")
    assert result.returncode == 0, result.stderr
    assert "No notebooks to run" in result.stdout

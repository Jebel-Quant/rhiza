"""The reusable lowest-dependency job rejects pytest floors its strict ini cannot read."""

from __future__ import annotations

import subprocess  # nosec B404: fixed shell command from the repository's workflow
from pathlib import Path

import pytest
import yaml

_CI = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "rhiza_ci.yml"


@pytest.mark.parametrize(
    ("declaration", "accepted"),
    [("pytest>=8.0", False), ("pytest>=9.0", True), ("pytest>=10.0", True), ("pytest-cov>=6", False)],
)
def test_strict_pytest_config_requires_a_compatible_declared_floor(
    tmp_path: Path, declaration: str, accepted: bool
) -> None:
    """Execute the actual workflow step against the old floor and compatible floors."""
    jobs = yaml.safe_load(_CI.read_text(encoding="utf-8"))["jobs"]
    steps = [
        step
        for step in jobs["lowest-deps"]["steps"]
        if step.get("name") == "Check the pytest floor required by the synced configuration"
    ]
    assert len(steps) == 1
    (tmp_path / "pytest.ini").write_text("[pytest]\nstrict_config = true\n", encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text(
        f'[project]\nname = "probe"\nversion = "0.1.0"\n[dependency-groups]\ntest = ["{declaration}"]\n',
        encoding="utf-8",
    )
    result = subprocess.run(  # nosec B603: workflow command is reviewed in this repository
        ["bash", "-e", "-c", steps[0]["run"]],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert (result.returncode == 0) is accepted, result.stdout + result.stderr
    if not accepted:
        assert "pytest>=9" in result.stderr

"""Every variable the tools reference lists changes a rhiza-task setting (#2059).

The page still listed the retired make layer's variables. ``PYTHON_VERSION``, ``VENV`` and
``DRY_RUN`` did nothing, and a reader who trusted ``DRY_RUN=1`` would have had a real run. So
these tests set each listed variable and ask the pinned CLI what it resolves to.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess  # nosec B404 - fixed argument vectors, never shell=True
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_PAGE = (_ROOT / "docs/reference/TOOLS_REFERENCE.md").read_text(encoding="utf-8")
_SECTION = _PAGE.split("\n## Environment Variables\n", 1)[1].split("\n---\n", 1)[0]
_VARIABLES = re.findall(r"^\| `(\w+)` \|", _SECTION, re.MULTILINE)

# A value each setting accepts and none has by default, so that an ignored variable shows.
_VALUES = {"RHIZA_COVERAGE_FAIL_UNDER": "41", "RHIZA_TYPECHECKER": "ty"}


def _pin() -> str:
    """Return the ``rhiza-task@X.Y.Z`` the root Makefile pins."""
    match = re.search(r"^RHIZA_TASK \?= (\S+)", (_ROOT / "Makefile").read_text(encoding="utf-8"), re.MULTILINE)
    assert match, "the root Makefile must pin RHIZA_TASK"
    return match.group(1)


def _print(setting: str, **variables: str) -> subprocess.CompletedProcess[str]:
    """Ask the pinned CLI what *setting* resolves to with *variables* set."""
    return subprocess.run(  # nosec B603 B607
        ["uvx", _pin(), "print", setting],
        cwd=_ROOT,
        env={**os.environ, **variables},
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


@pytest.fixture(scope="module")
def cli() -> None:
    """Skip when the pinned CLI cannot run at all, which offline is an outage."""
    if shutil.which("uvx") is None or _print("layers").returncode != 0:
        pytest.skip(f"could not run {_pin()} (offline?)")


def test_the_scan_finds_the_table():
    """A page whose table was not found would pass every test below."""
    assert "RHIZA_COVERAGE_FAIL_UNDER" in _VARIABLES


@pytest.mark.usefixtures("cli")
def test_an_unknown_setting_is_noticed():
    """The old table's `VENV` must fail the check below, or the check proves nothing."""
    assert _print("venv", RHIZA_VENV="elsewhere").returncode != 0


@pytest.mark.usefixtures("cli")
@pytest.mark.parametrize("variable", _VARIABLES)
def test_every_listed_variable_changes_its_setting(variable):
    """A variable the CLI ignores leaves the setting at its old value."""
    value = _VALUES.get(variable, "elsewhere")
    setting = variable.removeprefix("RHIZA_").lower().replace("_", "-")
    result = _print(setting, **{variable: value})
    assert result.returncode == 0, f"rhiza-task does not know {variable}: {result.stderr.strip()[-200:]}"
    assert result.stdout.strip() == value


def test_the_docker_header_matches_the_scan():
    """The header promised a failing run, while the scan step only reports."""
    workflow = (_ROOT / ".github/workflows/rhiza_docker.yml").read_text(encoding="utf-8")
    scan = workflow.split("aquasecurity/trivy-action", 1)[1].split("- name:", 1)[0]
    assert "exit-code: '0'" in scan
    assert "they do not fail the run" in workflow.split("\nname:", 1)[0]

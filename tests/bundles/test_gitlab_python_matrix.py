"""Each GitLab `ci:test` job runs its tests on the Python version it names (#2056).

The matrix set ``PYTHON_VERSION``, which neither uv nor rhiza-task reads, so all five jobs
tested the version in ``.python-version``. The tests run the job's own lines with a fake
``uvx`` that records ``UV_PYTHON``, the variable uv does read.
"""

from __future__ import annotations

import os
import shutil
import subprocess  # nosec B404 - runs the shipped job against a fake uvx
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]
_BUNDLES = _ROOT / "bundles"
_JOB = yaml.safe_load((_BUNDLES / "gitlab-tests/.gitlab/workflows/rhiza_ci.yml").read_text(encoding="utf-8"))["ci:test"]
_MATRIX = _JOB["parallel"]["matrix"][0]["PYTHON_VERSION"]
_SCRIPTS = (
    _BUNDLES / "gitlab/.gitlab/scripts/rhiza_toolchain.sh",
    _BUNDLES / "gitlab-tests/.gitlab/scripts/rhiza_python_version.sh",
)
_CLASSIFIER = "Programming Language :: Python :: "
_FAKE_UVX = """#!/bin/sh
case "$2" in
  print) echo python ;;
  test) echo "TESTED ${UV_PYTHON:-unset}" ;;
  *) echo "unexpected uvx call: $*" >&2; exit 2 ;;
esac
"""

pytestmark = pytest.mark.skipif(not (shutil.which("bash") and shutil.which("uv")), reason="needs bash and uv")


def _run(tmp_path: Path, version: str, project: str) -> subprocess.CompletedProcess[str]:
    """Run the job's `before_script` and `script` in one shell, as GitLab does.

    Args:
        tmp_path: The project folder.
        version: The matrix leg.
        project: The body of the `[project]` table.

    Returns:
        The finished process.
    """
    scripts = tmp_path / ".gitlab/scripts"
    scripts.mkdir(parents=True)
    for script in _SCRIPTS:
        shutil.copy(script, scripts)
    (tmp_path / "pyproject.toml").write_text(f'[project]\nname = "demo"\n{project}\n', encoding="utf-8")
    tools = tmp_path / "bin"
    tools.mkdir()
    for name, body in {"uvx": _FAKE_UVX, "apt-get": "#!/bin/sh\n", "git": "#!/bin/sh\n"}.items():
        (tools / name).write_text(body, encoding="utf-8")
        (tools / name).chmod(0o755)
    env = {key: value for key, value in os.environ.items() if key != "UV_PYTHON"}
    env |= {"PATH": f"{tools}{os.pathsep}{env['PATH']}", "RHIZA_TASK": "rhiza-task@0"}
    env |= {"PYTHON_VERSION": version, "PYTHON_VERSIONS": _JOB["variables"]["PYTHON_VERSIONS"]}
    lines = "\n".join(["set -eo pipefail", *_JOB["before_script"], *_JOB["script"]])
    return subprocess.run(  # nosec B603 B607
        ["bash", "-c", lines], cwd=tmp_path, env=env, capture_output=True, text=True, encoding="utf-8", check=False
    )


def test_the_script_knows_the_whole_matrix():
    """A version missing from the second list could never be tested."""
    assert _JOB["variables"]["PYTHON_VERSIONS"].split() == _MATRIX


@pytest.mark.parametrize("version", _MATRIX)
def test_the_version_reaches_uv(tmp_path, version):
    """Without this, every job tests `.python-version` and the label is the only difference."""
    result = _run(tmp_path, version, 'requires-python = ">=3.11"')
    assert result.returncode == 0, result.stderr
    assert f"TESTED {version}" in result.stdout


@pytest.mark.parametrize(
    ("version", "project"),
    [
        pytest.param("3.11", 'requires-python = ">=3.12"', id="below-requires-python"),
        pytest.param("3.13", 'requires-python = ">=3.11,<3.13"', id="above-requires-python"),
        pytest.param(
            "3.14", f'requires-python = ">=3.11"\nclassifiers = ["{_CLASSIFIER}3.12"]', id="not-in-the-classifiers"
        ),
    ],
)
def test_an_unsupported_version_is_skipped_with_a_message(tmp_path, version, project):
    """Uv would refuse the interpreter, and a project's pipeline would turn red."""
    result = _run(tmp_path, version, project)
    assert result.returncode == 0, result.stderr
    assert f"does not support Python {version}" in result.stdout
    assert "TESTED" not in result.stdout


@pytest.mark.parametrize(
    "project",
    [
        pytest.param('requires-python = ">=3.12.4"', id="patch-bound"),
        pytest.param("", id="nothing-declared"),
        pytest.param(f'classifiers = ["{_CLASSIFIER}3", "{_CLASSIFIER}3.12"]', id="classifiers"),
        pytest.param(f'classifiers = ["{_CLASSIFIER}3"]', id="only-the-major-version"),
    ],
)
def test_a_supported_version_is_not_skipped(tmp_path, project):
    """A skip here would be a green job that tested nothing."""
    assert "TESTED 3.12" in _run(tmp_path, "3.12", project).stdout


@pytest.mark.parametrize(
    "project", ['requires-python = ">=3.99"', 'requires-python = "not a version"'], ids=["none-supported", "unreadable"]
)
def test_a_matrix_that_would_test_nothing_fails(tmp_path, project):
    """Five skipped jobs would make a green pipeline without a single test."""
    result = _run(tmp_path, "3.12", project)
    assert result.returncode != 0
    assert "❌" in result.stderr
    assert "TESTED" not in result.stdout


def test_another_layer_gets_no_interpreter(tmp_path):
    """A pyproject.toml in a Rust project says nothing about which tests to skip."""
    script = _SCRIPTS[1]
    command = f'RHIZA_LAYER=rust; source "{script}"; echo "UV_PYTHON=${{UV_PYTHON:-unset}}"'
    env = {key: value for key, value in os.environ.items() if key != "UV_PYTHON"}
    result = subprocess.run(  # nosec B603 B607
        ["bash", "-ec", command], cwd=tmp_path, env=env, capture_output=True, text=True, check=True
    )
    assert result.stdout.strip() == "UV_PYTHON=unset"

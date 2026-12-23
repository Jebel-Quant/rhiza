"""The import test python-core ships finds every module, and never passes having found none.

``test_rhiza_imports.py`` runs in a consumer's ``test-minimal`` job. It once recognised only a
package directly below the source folder, so a namespace package (``src/cvx/risk`` with no
``src/cvx/__init__.py``) was skipped and the job passed without importing anything (#1962).
Each test here copies the shipped file into a scaffold and runs it with pytest there.
"""

from __future__ import annotations

import os
import shutil
import subprocess  # nosec B404 - runs the shipped test in a scaffold
import sys
from pathlib import Path

import pytest

_SHIPPED = Path(__file__).resolve().parents[2] / "bundles" / "python-core" / "tests" / "test_rhiza_imports.py"
_BUILT = '[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'


def _run(project: Path, files: dict[str, str], pyproject: str = _BUILT, source: str = "src"):
    """Run the shipped import test in a scaffold.

    Args:
        project: An empty directory to build the scaffold in.
        files: File contents by project-relative path.
        pyproject: The text of ``pyproject.toml``.
        source: The directory put on the import path, standing in for the installed package.

    Returns:
        The finished pytest process.
    """
    for name, text in {"pyproject.toml": pyproject, **files}.items():
        path = project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    (project / "tests").mkdir()
    shutil.copyfile(_SHIPPED, project / "tests" / _SHIPPED.name)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("RHIZA_", "PYTEST_", "COV_"))}
    env["PYTHONPATH"] = str(project / source)
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-v", "-rs", "-p", "no:cacheprovider", "--rootdir", str(project), "tests"],
        cwd=project,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _imported(stdout: str) -> set[str]:
    """Return the module names pytest reports as passed."""
    return {line.split("[", 1)[1].split("]", 1)[0] for line in stdout.splitlines() if "] PASSED" in line}


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        pytest.param(
            {"src/demo/__init__.py": "", "src/demo/a.py": "", "src/demo/__main__.py": "raise SystemExit(1)"},
            {"demo", "demo.a"},
            id="regular",
        ),
        pytest.param(
            {
                "src/cvx/core/__init__.py": "",
                "src/cvx/risk/__init__.py": "",
                "src/cvx/risk/cvar/__init__.py": "",
                "src/cvx/risk/cvar/model.py": "",
                "src/cvx/loose.py": "",
            },
            {"cvx.core", "cvx.risk", "cvx.risk.cvar", "cvx.risk.cvar.model", "cvx.loose"},
            id="namespace",
        ),
        pytest.param(
            {"src/a/b/c/__init__.py": "", "src/a/b/c/d.py": ""},
            {"a.b.c", "a.b.c.d"},
            id="nested-namespace",
        ),
        pytest.param({"src/ns/only.py": "", "src/single.py": ""}, {"ns.only", "single"}, id="no-init-anywhere"),
        pytest.param(
            {
                "src/demo/__init__.py": "",
                "src/demo/templates/job.py": "raise RuntimeError",
                "src/demo/templates/sub/__init__.py": "raise RuntimeError",
                "src/scripts/run.py": "raise RuntimeError",
            },
            {"demo"},
            id="data-and-scripts-stay-out",
        ),
    ],
)
def test_every_module_is_imported(tmp_path, files, expected):
    """The modules of each layout are imported, and only those."""
    result = _run(tmp_path, files)
    assert result.returncode == 0, result.stdout + result.stderr
    assert _imported(result.stdout) == expected


def test_a_source_folder_that_is_the_package(tmp_path):
    """A flat layout names the package itself as its source folder."""
    pyproject = _BUILT + '[tool.rhiza-task]\nsource-folder = "demo"\n'
    result = _run(tmp_path, {"demo/__init__.py": "", "demo/a.py": ""}, pyproject, source=".")
    assert result.returncode == 0, result.stdout + result.stderr
    assert _imported(result.stdout) == {"demo", "demo.a"}


def test_a_missing_optional_package_below_a_namespace_fails(tmp_path):
    """The failure the test exists for (#1904), in the layout that used to hide it."""
    files = {"src/cvx/risk/__init__.py": "", "src/cvx/risk/plot.py": "import not_installed_anywhere"}
    result = _run(tmp_path, files)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "`import cvx.risk.plot` needs 'not_installed_anywhere'" in result.stdout


def test_python_without_a_module_fails(tmp_path):
    """Python in a built project's source folder and nothing collected is not a pass."""
    result = _run(tmp_path, {"src/not-a-module.py": ""})
    assert result.returncode == 1, result.stdout + result.stderr
    assert "nothing was checked" in result.stdout


@pytest.mark.parametrize(
    ("files", "pyproject"),
    [
        pytest.param({}, _BUILT, id="no-source-folder"),
        pytest.param({"src/run.py": "raise RuntimeError"}, "", id="scripts-of-a-virtual-project"),
    ],
)
def test_nothing_to_import_skips(tmp_path, files, pyproject):
    """Without code that gets installed there is nothing to check."""
    result = _run(tmp_path, files, pyproject)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "no package found" in result.stdout

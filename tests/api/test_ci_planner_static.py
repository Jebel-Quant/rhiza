"""Hold the CI planner inlined in ``rhiza_ci.yml`` to the static checks ``utils/`` gets (#2000).

The planner decides which jobs run for every consumer. It stays inline because a reusable
workflow must run the planner of its own tag, so no gate scoped by folder ever reads it: it
had grown to complexity 53 unnoticed. These tests lift it out of the YAML and run the pinned
tools over it. ``test_ci_profiles.py`` covers what it does.
"""

from __future__ import annotations

import ast
import subprocess  # nosec B404 - fixed argument vectors
from pathlib import Path

import pytest
import yaml

from tests.util import strip_ansi

_ROOT = Path(__file__).resolve().parents[2]
_WORKFLOW = yaml.safe_load((_ROOT / ".github/workflows/rhiza_ci.yml").read_text(encoding="utf-8"))
_PLANNER = next(s for s in _WORKFLOW["jobs"]["generate-matrix"]["steps"] if s.get("id") == "plan")["run"]
_RHIZA_TASK = _WORKFLOW["env"]["RHIZA_TASK"]
_DEFINITIONS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def _run(folder: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run ``uvx`` with *args* in *folder*."""
    return subprocess.run(  # nosec B603
        ["uvx", *args], cwd=folder, capture_output=True, text=True, check=False
    )


def _with_module_body_as_a_function(source: str) -> str:
    """Return *source* with its top-level statements moved into one function.

    radon scores functions and classes only, so code left at module level, which is where
    the whole planner used to be, would escape the ceiling.
    """
    tree = ast.parse(source)
    definitions = [node for node in tree.body if isinstance(node, _DEFINITIONS)]
    body = [node for node in tree.body if not isinstance(node, _DEFINITIONS)]
    wrapper = ast.parse("def module_body():\n    pass").body[0]
    assert isinstance(wrapper, ast.FunctionDef)
    wrapper.body = body or wrapper.body
    return ast.unparse(ast.Module(body=[*definitions, wrapper], type_ignores=[]))


def _complexity(folder: Path, source: str) -> subprocess.CompletedProcess[str]:
    """Run the pinned ``complexity`` gate, at its own ceiling, over *source*."""
    (folder / "src").mkdir()
    (folder / "src" / "planner.py").write_text(_with_module_body_as_a_function(source), encoding="utf-8")
    return _run(folder, _RHIZA_TASK, "complexity", "--strict")


def _mypy(folder: Path, source: str) -> subprocess.CompletedProcess[str]:
    """Run the mypy version rhiza-task pins, in strict mode, over *source*."""
    version = strip_ansi(_run(folder, _RHIZA_TASK, "print", "mypy_version").stdout).strip()
    assert version.startswith("=="), f"rhiza-task no longer pins mypy exactly: {version!r}"
    (folder / "planner.py").write_text(source, encoding="utf-8")
    return _run(folder, "--from", f"mypy{version}", "mypy", "--strict", "planner.py")


def test_no_planner_block_exceeds_the_complexity_ceiling(tmp_path: Path) -> None:
    """Every function, and the code at module level, stays under the repo's ceiling."""
    result = _complexity(tmp_path, _PLANNER)
    assert result.returncode == 0, result.stdout + result.stderr


def test_the_planner_passes_mypy_strict(tmp_path: Path) -> None:
    """The planner meets the bar ``typecheck`` sets for ``utils/``."""
    result = _mypy(tmp_path, _PLANNER)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("indent", ["", "    "], ids=["module level", "function"])
def test_the_complexity_check_catches_a_complex_block(tmp_path: Path, indent: str) -> None:
    """Positive control: a block above the ceiling fails wherever it sits."""
    branches = "".join(f"{indent}if value == {n}:\n{indent}    value += 1\n" for n in range(20))
    head = "def plan(value: int) -> None:\n" if indent else "value = 0\n"
    result = _complexity(tmp_path, head + branches)
    assert result.returncode != 0
    assert "above the complexity ceiling" in result.stdout + result.stderr


def test_the_type_check_catches_an_error(tmp_path: Path) -> None:
    """Positive control: strict mode is really on."""
    result = _mypy(tmp_path, "def plan(value):\n    return value\n")
    assert result.returncode != 0
    assert "no-untyped-def" in result.stdout

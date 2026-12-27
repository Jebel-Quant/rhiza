"""The Python script a bundle ships is reached by Ruff, Bandit and CodeQL.

One scanner per test (#1807). These checks were written for ``release_publish.py`` and moved
to ``conda_recipe.py``, the script still shipped, when #1980 retired the former.
"""

from __future__ import annotations

import configparser
import re
import tomllib
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT = Path("bundles/github-conda/.github/scripts/conda_recipe.py")


def test_the_script_exists():
    """Every check below matches a path, so a moved script must fail here first."""
    assert (_ROOT / _SCRIPT).is_file()


@pytest.fixture(scope="module")
def hooks():
    """Return the parsed root pre-commit configuration."""
    return yaml.safe_load((_ROOT / ".pre-commit-config.yaml").read_text())


@pytest.fixture(scope="module")
def codeql_job():
    """Return the CodeQL workflow's analyze job."""
    codeql = yaml.safe_load((_ROOT / ".github/workflows/rhiza_codeql.yml").read_text())
    return codeql["jobs"]["analyze"]


def _hook(hooks: dict, name: str) -> dict:
    """Return the pre-commit hook with id ``name``."""
    return next(hook for repo in hooks["repos"] for hook in repo["hooks"] if hook["id"] == name)


def test_script_is_not_excluded_from_pre_commit(hooks):
    """The pre-commit global exclude does not hide the script."""
    assert not re.search(hooks.get("exclude", "^$"), _SCRIPT.as_posix())


@pytest.mark.parametrize("name", ["ruff", "ruff-format", "bandit"])
def test_script_is_reached_by_hook(hooks, name):
    """Each scanner hook's ``files`` matches the script and its ``exclude`` does not."""
    hook = _hook(hooks, name)
    assert re.search(hook.get("files", ""), _SCRIPT.as_posix())
    assert not re.search(hook.get("exclude", "^$"), _SCRIPT.as_posix())


def test_script_is_not_excluded_from_bandit():
    """The .bandit exclude list does not cover the script."""
    bandit = configparser.ConfigParser()
    bandit.read(_ROOT / ".bandit")
    assert not any(part.strip() in _SCRIPT.as_posix() for part in bandit["bandit"]["exclude"].split(","))


def test_script_is_not_excluded_from_ruff():
    """ruff.toml's exclude patterns do not cover the script."""
    ruff = tomllib.loads((_ROOT / "ruff.toml").read_text())
    assert not any(_SCRIPT.match(pattern) for pattern in ruff["exclude"])


def test_codeql_uses_the_default_configuration(codeql_job):
    """CodeQL is initialised per matrix language with no config that could narrow its paths."""
    initialization = next(step for step in codeql_job["steps"] if step.get("name") == "Initialize CodeQL")
    assert initialization["with"]["languages"] == "${{ matrix.language }}"
    assert "config-file" not in initialization["with"]
    assert "config" not in initialization["with"]

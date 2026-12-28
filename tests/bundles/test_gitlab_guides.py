"""The GitLab guides describe the pipelines the bundles ship (#2047).

README.md, TESTING.md and COMPARISON.md in ``bundles/gitlab/.gitlab`` are synced into every
GitLab project. They had come to name five workflow files, a sync job and two variables that
no bundle ships, and workflow headers promised a link check that does not exist. Every
workflow file, job and variable named there is now looked up.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]
_BUNDLES = _ROOT / "bundles"
_GUIDES = sorted((_BUNDLES / "gitlab/.gitlab").glob("*.md"))
_PIPELINES = sorted([*_BUNDLES.glob("*/.gitlab/workflows/*.yml"), *_BUNDLES.glob("*/.gitlab-ci.yml")])
_GITHUB = {path.name for path in _BUNDLES.glob("*/.github/workflows/*.yml")}

_WORKFLOW = re.compile(r"\brhiza_\w+\.yml\b")
_JOB = re.compile(r"\b(?:ci|quality|weekly|release|paper|marimo|quality-review):[a-z][a-z:-]*[a-z]\b")
# The first column of README.md's table of variables.
_VARIABLE = re.compile(r"^\| `([A-Z_]+)` \|", re.MULTILINE)


def _text(path: Path) -> str:
    """Return a file's text."""
    return path.read_text(encoding="utf-8")


def _comments(path: Path) -> str:
    """Return the comment lines of a pipeline, which hold its header."""
    return "\n".join(line for line in _text(path).splitlines() if line.lstrip().startswith("#"))


def _jobs() -> set[str]:
    """Return the name of every job the GitLab pipelines define."""
    documents = [yaml.safe_load(_text(path)) for path in _PIPELINES]
    return {name for document in documents for name, job in document.items() if isinstance(job, dict)}


def _prose() -> list[tuple[str, str]]:
    """Return the name and prose of each guide and each pipeline's comments."""
    guides = [(path.name, _text(path)) for path in _GUIDES]
    return guides + [(path.relative_to(_BUNDLES).as_posix(), _comments(path)) for path in _PIPELINES]


def test_the_scan_reads_the_guides_and_the_pipelines():
    """Positive control: empty lists would pass every test below."""
    assert [path.name for path in _GUIDES] == ["COMPARISON.md", "README.md", "TESTING.md"]
    assert {"ci:test", "release:pypi", "weekly:semgrep"} <= _jobs()
    assert "PYPI_TOKEN" in _VARIABLE.findall(_text(_BUNDLES / "gitlab/.gitlab/README.md"))


@pytest.mark.parametrize(("name", "text"), _prose(), ids=[name for name, _ in _prose()])
def test_every_workflow_named_exists(name, text):
    """On either platform: the guides compare the two."""
    assert set(_WORKFLOW.findall(text)) <= _GITHUB | {path.name for path in _PIPELINES}


@pytest.mark.parametrize(("name", "text"), _prose(), ids=[name for name, _ in _prose()])
def test_every_job_named_exists(name, text):
    """`weekly:link-check` was promised by a header and never written."""
    assert set(_JOB.findall(text)) <= _jobs()


def test_the_readme_lists_every_pipeline():
    """A pipeline the table leaves out is one nobody sets up."""
    named = set(_WORKFLOW.findall(_text(_BUNDLES / "gitlab/.gitlab/README.md")))
    assert named >= {path.name for path in _PIPELINES if path.parent.name == "workflows"}


@pytest.mark.parametrize("variable", _VARIABLE.findall(_text(_BUNDLES / "gitlab/.gitlab/README.md")))
def test_every_variable_listed_is_used(variable):
    """`CREATE_MR` and `PAT_TOKEN` were documented, and nothing read them."""
    code = "\n".join(
        line for path in _PIPELINES for line in _text(path).splitlines() if not line.lstrip().startswith("#")
    )
    assert re.search(rf"\b{variable}\b", code)

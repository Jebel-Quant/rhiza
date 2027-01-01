"""What the documentation says about tests, hooks and editor extensions must be true.

These are the claims ``/rhiza:quality`` checks by having a model read the pages, and it kept
finding new ones: a page named a workflow that did not exist, another counted lines that had
changed. This module was written after such a reading missed that ``CLAUDE.md`` credited a
rule to a test file deleted long before, and that ``TESTS.md`` listed twelve benchmarks nobody
could run.

``HISTORY.md``, the changelog and the ADRs are exempt: they record names that are gone.
"""

from __future__ import annotations

import ast
import functools
import json
import re
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]
_HISTORICAL = {"CHANGELOG.md", "HISTORY.md"}
_PAGES = sorted(
    path
    for path in [
        *_ROOT.glob("*.md"),
        *_ROOT.glob("docs/**/*.md"),
        *_ROOT.glob("bundles/**/*.md"),
        *_ROOT.glob("bundles/*/.git*/**/*.md"),
    ]
    if path.name not in _HISTORICAL and "adr" not in path.parts and not path.is_symlink()
)

_FENCE = re.compile(r"^(`{3,}|~{3,}).*?^\1", re.DOTALL | re.MULTILINE)
_SPAN = re.compile(r"`([^`\n]+)`")
_TEST_NAME = re.compile(r"(?:test_\w+|Test[A-Z]\w*)")
_OWN_PATH = re.compile(r"(?:tests|utils)/[\w./*-]+")
_TEST_COUNT = re.compile(r"\b\d[\d,]* (?:unit )?tests\b")
_HOOK_CLAIM = re.compile(r"`([\w-]+)` (?:pre-commit |prek )?hook\b")

# Names that are right although nothing here defines them.
_ELSEWHERE = {
    "TestClass": "the placeholder in CLAUDE.md's single-test command",
    "test_cargo_toml": "a pytest-rhiza check",
    "test_code_size": "a pytest-rhiza check",
    "test_docs": "a pytest-rhiza check",
    "test_docstrings": "a pytest-rhiza check",
    "test_go_module": "a pytest-rhiza check",
    "test_imports": "a pytest-rhiza check",
    "test_method": "the placeholder in CLAUDE.md's single-test command",
    "test_public_api": "a pytest-rhiza check",
    "test_pyproject": "a pytest-rhiza check",
    "test_readme": "a pytest-rhiza check",
    "test_readme_validation": "a pytest-rhiza check",
    "test_release_tags": "a pytest-rhiza check",
    "test_test_suite": "a pytest-rhiza check",
    "test_workflows": "a pytest-rhiza check",
    "tests/property/": "a consumer's folder; TESTS.md explains where to put it",
    "tests/public_api.txt": "a file the project that turns on test_public_api writes",
}


def _prose(text: str) -> str:
    """Return a page without its fenced blocks, whose code is an example rather than a claim."""
    return _FENCE.sub("", text)


def _names(span: str) -> list[str]:
    """Return the test names and repository paths a code span consists of.

    Args:
        span: The text between two backticks, e.g. ``tests/api/test_x.py::TestY``.

    Returns:
        Its ``::``-separated parts, when each is a test name or a path; otherwise nothing.
    """
    parts = span.removeprefix("uv run pytest ").removesuffix(" -v").split("::")
    recognised = all(_TEST_NAME.fullmatch(part) or _OWN_PATH.fullmatch(part) for part in parts)
    return parts if recognised else []


@functools.cache
def _defined() -> frozenset[str]:
    """Return every test function, class and module name defined in this repository."""
    names: set[str] = set()
    for path in [*_ROOT.glob("tests/**/*.py"), *_ROOT.glob("bundles/**/tests/*.py")]:
        names.add(path.stem)
        names.update(
            node.name
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
            if isinstance(node, ast.FunctionDef | ast.ClassDef)
        )
    return frozenset(names)


def _exists(name: str) -> bool:
    """Report whether a test name is defined, or a path (or glob) matches, here or in a bundle."""
    if "/" not in name:
        return name in _defined()
    return any(_ROOT.glob(name)) or any(_ROOT.glob(f"bundles/*/{name}"))


def _missing(page: Path) -> set[str]:
    """Return the test names and paths a page mentions that do not exist."""
    spans = _SPAN.findall(_prose(page.read_text(encoding="utf-8")))
    return {name for span in spans for name in _names(span) if not _exists(name)}


def _hooks() -> set[str]:
    """Return the id of every hook in the root and the bundled pre-commit configs."""
    configs = [_ROOT / ".pre-commit-config.yaml", *_ROOT.glob("bundles/*/.pre-commit-config.yaml")]
    loaded = [yaml.safe_load(config.read_text(encoding="utf-8")) for config in configs]
    return {hook["id"] for config in loaded for repo in config["repos"] for hook in repo["hooks"]}


def _rel(path: Path) -> str:
    """Return a path relative to the repository root."""
    return path.relative_to(_ROOT).as_posix()


@pytest.mark.parametrize("page", _PAGES, ids=_rel)
def test_every_named_test_exists(page: Path) -> None:
    """A rule credited to a missing test reads as enforced when nothing enforces it."""
    missing = _missing(page) - set(_ELSEWHERE)
    assert not missing, f"{_rel(page)} names {sorted(missing)}, which do not exist"


@pytest.mark.parametrize("name", sorted(_ELSEWHERE))
def test_every_exempt_name_is_still_mentioned(name: str) -> None:
    """An unused exemption hides a real mistake. It also proves the scan finds something."""
    assert any(name in _missing(page) for page in _PAGES), f"no page needs the exemption for {name}"


@pytest.mark.parametrize("page", _PAGES, ids=_rel)
def test_no_page_counts_the_tests(page: Path) -> None:
    """The number changes with almost every pull request, and nothing updates the page."""
    counts = _TEST_COUNT.findall(_prose(page.read_text(encoding="utf-8")))
    assert not counts, f"{_rel(page)} says {counts}; leave the number out"


@pytest.mark.parametrize("page", _PAGES, ids=_rel)
def test_every_named_hook_is_configured(page: Path) -> None:
    """A page may only credit a pre-commit hook that a shipped or root config runs."""
    unknown = set(_HOOK_CLAIM.findall(_prose(page.read_text(encoding="utf-8")))) - _hooks()
    assert not unknown, f"{_rel(page)} names the hooks {sorted(unknown)}, which no config runs"


def test_the_extension_page_matches_the_dev_container() -> None:
    """The page lists what the dev container installs, and the vscode bundle recommends no more.

    Whether an extension exists in the marketplace needs the network; the weekly link check
    covers that through the page's marketplace links.
    """
    raw = (_ROOT / "bundles/devcontainer/.devcontainer/devcontainer.json").read_text(encoding="utf-8")
    config = json.loads("\n".join(line for line in raw.splitlines() if not line.lstrip().startswith("//")))
    installed = set(config["customizations"]["vscode"]["extensions"])
    page = (_ROOT / "docs/development/VSCODE_EXTENSIONS.md").read_text(encoding="utf-8")
    recommended = json.loads((_ROOT / "bundles/vscode/.vscode/extensions.json").read_text(encoding="utf-8"))

    assert set(re.findall(r"^#### .*\(`([\w.-]+)`\)$", page, re.MULTILINE)) == installed
    assert set(re.findall(r"itemName=([\w.-]+)", page)) == installed
    assert set(recommended["recommendations"]) <= installed


@pytest.mark.parametrize(
    ("span", "expected"),
    [
        ("tests/api/test_x.py", ["tests/api/test_x.py"]),
        ("tests/api/test_x.py::TestY::test_z", ["tests/api/test_x.py", "TestY", "test_z"]),
        ("uv run pytest tests/api/test_x.py::TestY -v", ["tests/api/test_x.py", "TestY"]),
        ("test_bundle_sync", ["test_bundle_sync"]),
        ("make test", []),
        ("pytest.ini:testpaths = tests", []),
    ],
)
def test_the_span_reader(span: str, expected: list[str]) -> None:
    """The control for the name scan."""
    assert _names(span) == expected


def test_the_patterns_find_the_claims_they_were_written_for() -> None:
    """The control for the scans that find nothing on a correct page."""
    assert _TEST_COUNT.findall("`make test` (909 tests, 90% coverage gate)") == ["909 tests"]
    assert _HOOK_CLAIM.findall("`detect-secrets` pre-commit hook") == ["detect-secrets"]
    assert "betterleaks" in _hooks()
    assert not _exists("tests/api/test_language_layer.py")
    assert _exists("tests/bundles/test_bundle_*_sync.py")
    assert _prose("a\n~~~markdown\n```\nb\n```\n~~~\nc") == "a\n\nc"

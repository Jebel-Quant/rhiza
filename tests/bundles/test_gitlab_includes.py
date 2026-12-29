"""`.gitlab-ci.yml` includes only files the project has (#2054).

GitLab rejects the whole pipeline when an include's rule matches and its file is missing.
``rhiza_marimo.yml`` was included without asking, and the Rust and Go profiles do not ship
it, so their pipelines were invalid on every merge request and on the default branch. A file
the ``gitlab`` bundle ships itself is always there; any other include has to ask first.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]
_BUNDLES = _ROOT / "bundles"
_INCLUDES = {
    include["local"]: include["rules"]
    for include in yaml.safe_load((_BUNDLES / "gitlab/.gitlab-ci.yml").read_text(encoding="utf-8"))["include"]
}
_PROFILES = {
    name: profile["bundles"]
    for name, profile in yaml.safe_load((_ROOT / ".rhiza/template-bundles.yml").read_text(encoding="utf-8"))[
        "profiles"
    ].items()
    if "gitlab" in profile["bundles"]
}


def _missing(bundles: list[str]) -> list[str]:
    """Return the included files none of *bundles* ships."""
    return [path for path in _INCLUDES if not any((_BUNDLES / bundle / path).is_file() for bundle in bundles)]


def _asks_first(path: str) -> bool:
    """Return whether every rule that can include *path* requires it to exist."""
    including = [rule for rule in _INCLUDES[path] if rule.get("when") != "never"]
    return all(rule.get("exists") == [path] for rule in including)


def test_the_rust_and_go_profiles_lack_the_notebook_pipeline():
    """Positive control: with nothing missing, the test below would check nothing."""
    assert "gitlab-project" in _PROFILES
    for profile in ("rust-gitlab-project", "go-gitlab-project"):
        assert ".gitlab/workflows/rhiza_marimo.yml" in _missing(_PROFILES[profile])


@pytest.mark.parametrize("bundles", [["gitlab"], *_PROFILES.values()], ids=["gitlab-bundle-alone", *_PROFILES])
def test_a_file_the_project_lacks_is_included_only_if_it_exists(bundles):
    """One rule without `exists` is enough to make the pipeline invalid."""
    assert [path for path in _missing(bundles) if not _asks_first(path)] == []


@pytest.mark.parametrize("path", _INCLUDES)
def test_every_included_file_is_shipped_by_some_bundle(path):
    """`exists` would hide a misspelt path: the include would never apply."""
    assert list(_BUNDLES.glob(f"*/{path}"))

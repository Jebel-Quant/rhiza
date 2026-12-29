"""A push to GitLab runs each gate once (#2057).

Three gates were jobs of both ``rhiza_ci.yml`` and ``rhiza_quality.yml``, and a push to a
branch with an open merge request matched the rules of two pipelines. GitLab decides both
from `rules:`, so these tests evaluate the shipped rules for the pipelines a push can start.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]
_BUNDLES = _ROOT / "bundles"
_PIPELINE = yaml.safe_load((_BUNDLES / "gitlab/.gitlab-ci.yml").read_text(encoding="utf-8"))
_PROFILES = {
    name: profile["bundles"]
    for name, profile in yaml.safe_load((_ROOT / ".rhiza/template-bundles.yml").read_text(encoding="utf-8"))[
        "profiles"
    ].items()
    if "gitlab" in profile["bundles"]
}
_MANIFESTS = {"python-core": "pyproject.toml", "rust-core": "Cargo.toml", "go-core": "go.mod"}
_GATE = re.compile(r'uvx "\$RHIZA_TASK" (?!print\b)([a-z-]+)')
_TERM = re.compile(r'^\$(\w+)(?: (==|!=|=~|!~) (?:"([^"]*)"|\$(\w+)|/(.*)/))?$')

_BRANCH = {"CI_COMMIT_BRANCH": "topic", "CI_DEFAULT_BRANCH": "main"}
_MERGE_REQUEST = {"CI_PIPELINE_SOURCE": "merge_request_event", "CI_DEFAULT_BRANCH": "main"}


def _term(term: str, variables: dict[str, str]) -> bool:
    """Evaluate one comparison of a rule; an unknown form is an error, never a guess."""
    match = _TERM.match(term)
    assert match, f"this test cannot evaluate {term!r}"
    name, operator, text, other, pattern = match.groups()
    value = variables.get(name, "")
    if operator is None:
        return bool(value)
    if pattern is not None:
        return bool(re.search(pattern, value)) == (operator == "=~")
    return (value == (variables.get(other, "") if other else text)) == (operator == "==")


def _condition(expression: str, variables: dict[str, str]) -> bool:
    """Evaluate an `if:`, where `&&` binds tighter than `||`."""
    return any(all(_term(t.strip(), variables) for t in part.split("&&")) for part in expression.split("||"))


def _applies(rules: list[dict[str, Any]] | None, variables: dict[str, str], files: set[str]) -> bool:
    """Return whether GitLab's first matching rule lets the pipeline, include or job through."""
    for rule in rules or [{}]:
        if "if" in rule and not _condition(rule["if"], variables):
            continue
        if "exists" in rule and not files.intersection(rule["exists"]):
            continue
        return rule.get("when") != "never"
    return False


def _files(bundles: list[str]) -> set[str]:
    """Return the files a project syncing *bundles* has, with its language's manifest."""
    shipped = {
        path.relative_to(_BUNDLES / bundle).as_posix()
        for bundle in bundles
        for path in (_BUNDLES / bundle).rglob("*")
        if path.is_file()
    }
    return shipped | {manifest for layer, manifest in _MANIFESTS.items() if layer in bundles}


def _gates(bundles: list[str], variables: dict[str, str]) -> Counter[str]:
    """Return how many jobs run each gate in the pipeline *variables* describe."""
    files = _files(bundles)
    gates: Counter[str] = Counter()
    for include in _PIPELINE["include"]:
        if not _applies(include["rules"], variables, files):
            continue
        source = next(path for bundle in bundles if (path := _BUNDLES / bundle / include["local"]).is_file())
        for job in yaml.safe_load(source.read_text(encoding="utf-8")).values():
            if isinstance(job, dict) and "script" in job and _applies(job.get("rules"), variables, files):
                gates.update(set(_GATE.findall("\n".join(map(str, job["script"])))))
    return gates


def _starts(**variables: str) -> bool:
    """Return whether `workflow:` lets a pipeline with *variables* start."""
    return _applies(_PIPELINE["workflow"]["rules"], variables, set())


@pytest.mark.parametrize(
    "variables", [_MERGE_REQUEST, {**_BRANCH, "CI_PIPELINE_SOURCE": "push"}], ids=["merge-request", "branch"]
)
@pytest.mark.parametrize("profile", _PROFILES)
def test_every_gate_runs_in_one_job(profile, variables):
    """`ci:test` is one job here: its matrix runs a different interpreter in each copy."""
    gates = _gates(_PROFILES[profile], variables)
    assert {"test", "typecheck", "security", "license", "deps", "fmt", "docs-coverage", "dist-check"} <= set(gates)
    assert {gate: count for gate, count in gates.items() if count > 1} == {}


def test_the_gitlab_bundle_alone_keeps_its_gates():
    """Dropping the other copy of each job would have left such a project without them."""
    gates = _gates(["core", "gitlab"], {**_BRANCH, "CI_PIPELINE_SOURCE": "push"})
    assert gates == {"deps": 1, "fmt": 1, "docs-coverage": 1, "dist-check": 1}


def test_a_push_with_an_open_merge_request_starts_one_pipeline():
    """GitLab offers both pipelines to `workflow:`; only the merge request's may pass."""
    assert _starts(**_MERGE_REQUEST)
    assert not _starts(**_BRANCH, CI_PIPELINE_SOURCE="push", CI_OPEN_MERGE_REQUESTS="group/project!1")


@pytest.mark.parametrize(
    "variables",
    [
        pytest.param({**_BRANCH, "CI_PIPELINE_SOURCE": "push"}, id="branch-without-merge-request"),
        pytest.param({"CI_COMMIT_TAG": "v1.2.3", "CI_PIPELINE_SOURCE": "push"}, id="tag"),
        pytest.param({**_BRANCH, "CI_PIPELINE_SOURCE": "schedule", "CI_OPEN_MERGE_REQUESTS": "a!1"}, id="schedule"),
        pytest.param({**_BRANCH, "CI_PIPELINE_SOURCE": "web", "CI_OPEN_MERGE_REQUESTS": "a!1"}, id="manual"),
        *(
            pytest.param(
                {
                    "CI_COMMIT_BRANCH": branch,
                    "CI_DEFAULT_BRANCH": default,
                    "CI_PIPELINE_SOURCE": "push",
                    "CI_OPEN_MERGE_REQUESTS": "a!1",
                },
                id=f"{branch}-merging-elsewhere",
            )
            for branch, default in (("trunk", "trunk"), ("main", "develop"), ("master", "develop"))
        ),
    ],
)
def test_every_other_pipeline_still_starts(variables):
    """Only these publish the documentation, release, or run the weekly checks."""
    assert _starts(**variables)

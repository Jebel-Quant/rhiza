"""Execute the shipped CI planner against consumer projects and Git histories."""

from __future__ import annotations

import functools
import json

import pytest

from tests.ci_planner import PLATFORMS, QUALITY, VERSIONS, git, init_consumer, run_planner


@pytest.fixture(scope="module")
def planned(tmp_path_factory):
    """Plan each preset and trigger once, in its own consumer, for the tests that split its properties."""

    @functools.cache
    def plan(profile, event_name, full):
        """Run the planner for one preset and trigger, failing with its stderr if planning fails."""
        project = init_consumer(tmp_path_factory.mktemp("planned"))
        result, outputs = run_planner(project, profile, event_name=event_name, full=full)
        assert result.returncode == 0, result.stderr
        return outputs

    return plan


def _scope(profile, event_name, full):
    """Return whether a preset plans a narrow matrix on a trigger, and whether it adds lowest-deps."""
    broad = full or event_name == "schedule"
    narrow = profile == "lean" and not broad
    lowest = broad or profile in (None, "comprehensive")
    return narrow, lowest


# Every preset on every trigger. One property per test (#1807): this was one C-rated function.
_PRESETS = pytest.mark.parametrize("profile", [None, "lean", "standard", "comprehensive"])
_TRIGGERS = pytest.mark.parametrize(
    ("event_name", "full"),
    [
        ("pull_request", False),
        ("push", False),
        ("schedule", False),
        ("workflow_dispatch", False),
        ("workflow_dispatch", True),
    ],
)


@_PRESETS
@_TRIGGERS
def test_profile_execution_plan(planned, profile, event_name, full):
    """Every preset names itself, plans the primary version and runs the application tests."""
    plan = planned(profile, event_name, full)
    assert plan["profile"] == (profile or "comprehensive")
    assert plan["primary"] == "3.13"
    assert plan["run_tests"] == "true"


@_PRESETS
@_TRIGGERS
def test_profile_matrix_broadens_compatibility_on_demand(planned, profile, event_name, full):
    """Only Lean narrows the matrix, and a schedule or full validation broadens it again."""
    plan = planned(profile, event_name, full)
    narrow, _ = _scope(profile, event_name, full)
    assert json.loads(plan["test_matrix"]) == (["3.13"] if narrow else VERSIONS)
    assert json.loads(plan["test_os"]) == (["ubuntu-latest"] if narrow else PLATFORMS)


@_PRESETS
@_TRIGGERS
def test_profile_retains_quality_and_security_gates(planned, profile, event_name, full):
    """Every preset retains quality/security gates; lowest-deps and typecheck follow the preset."""
    plan = planned(profile, event_name, full)
    _, lowest = _scope(profile, event_name, full)
    lean = profile == "lean"
    required = set(json.loads(plan["required_jobs"]))
    assert {"generate-matrix", "test"} <= required
    assert ("lowest-deps" in required) == lowest
    assert "minimal-deps" in required  # every preset, every trigger (#1904)
    assert ("typecheck" in required) == (not lean)
    assert ({"quality"} if lean else QUALITY) <= required


@pytest.mark.parametrize("profile", ["lean", "standard", "comprehensive"])
@pytest.mark.parametrize("event_name", ["pull_request", "push"])
@pytest.mark.parametrize(
    ("paths", "docs_only"),
    [
        (["README.md", "docs/guide.md", "docs/images/plot.svg"], True),
        (["README.md", "app.py"], False),
        (["docs/conf.py"], False),
        ([".github/workflows/check.yml"], False),
        (["mkdocs.yml"], False),
        (["pyproject.toml"], False),
    ],
)
def test_documentation_change_detection(consumer, profile, event_name, paths, docs_only):
    """Only a complete diff containing exclusively recognised docs may omit application tests."""
    base = git(consumer, "rev-parse", "HEAD")
    for name in paths:
        path = consumer / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as stream:
            stream.write("\n# changed\n")
    git(consumer, "add", ".")
    git(consumer, "commit", "-qm", "Change project files")
    event = {"before": base, "pull_request": {"base": {"sha": base}}}
    result, plan = run_planner(consumer, profile, event_name=event_name, event=event)
    assert result.returncode == 0, result.stderr
    required = set(json.loads(plan["required_jobs"]))
    assert plan["run_tests"] == str(not docs_only).lower()
    assert ("test" in required) == (not docs_only)
    if docs_only:
        assert not {"test", "typecheck", "lowest-deps", "minimal-deps"} & required
    assert ({"quality"} if profile == "lean" else QUALITY) <= required


@pytest.mark.parametrize("base", ["", "0" * 40, "a" * 40, "--help"])
def test_unknown_history_never_suppresses_tests(consumer, base):
    """New branches, unavailable commits and invalid revisions retain application checks."""
    result, plan = run_planner(consumer, "lean", event={"pull_request": {"base": {"sha": base}}})
    assert result.returncode == 0, result.stderr
    assert plan["run_tests"] == "true"


def test_empty_diff_still_runs_tests(consumer):
    """A diff with no files is not sufficient evidence of a documentation-only change."""
    base = git(consumer, "rev-parse", "HEAD")
    result, plan = run_planner(consumer, "lean", event={"pull_request": {"base": {"sha": base}}})
    assert result.returncode == 0, result.stderr
    assert plan["run_tests"] == "true"


def test_renaming_code_into_docs_does_not_hide_code_deletion(consumer):
    """Both sides of a rename count, so moving code into docs still triggers tests."""
    base = git(consumer, "rev-parse", "HEAD")
    git(consumer, "mv", "app.py", "README.md")
    git(consumer, "commit", "-qm", "Move code to docs")
    result, plan = run_planner(consumer, "lean", event={"pull_request": {"base": {"sha": base}}})
    assert result.returncode == 0, result.stderr
    assert plan["run_tests"] == "true"


@pytest.mark.parametrize("setting", ["unknown", "", True, ["lean"]])
def test_invalid_profiles_fail_planning(consumer, setting):
    """Mistyped presets fail explicitly rather than silently selecting reduced checks."""
    result, outputs = run_planner(consumer, setting)
    assert result.returncode != 0
    assert not outputs


@pytest.mark.parametrize(
    ("versions", "platforms"),
    [([], PLATFORMS), (["3.14"], PLATFORMS), (VERSIONS, []), (["3.13\ninvalid"], PLATFORMS)],
)
def test_invalid_matrices_fail_planning(consumer, versions, platforms):
    """Empty matrices or an unsupported primary version cannot produce a green empty suite."""
    result, outputs = run_planner(consumer, versions=versions, platforms=platforms)
    assert result.returncode != 0
    assert not outputs


def test_missing_primary_uses_first_classifier(consumer):
    """Consumers without .python-version use the first declared classifier."""
    (consumer / ".python-version").unlink()
    result, plan = run_planner(consumer, "lean")
    assert result.returncode == 0, result.stderr
    assert plan["primary"] == VERSIONS[0]


def test_pr_detection_uses_every_commit(consumer):
    """A final docs-only commit cannot hide earlier application changes in the same PR."""
    base = git(consumer, "rev-parse", "HEAD")
    (consumer / "app.py").write_text("value = 2\n")
    git(consumer, "add", ".")
    git(consumer, "commit", "-qm", "Application change")
    (consumer / "README.md").write_text("# Documentation\n")
    git(consumer, "add", ".")
    git(consumer, "commit", "-qm", "Documentation")
    result, plan = run_planner(consumer, "lean", event={"pull_request": {"base": {"sha": base}}})
    assert result.returncode == 0, result.stderr
    assert plan["run_tests"] == "true"


@pytest.mark.parametrize("primary", ["3.14", "3.13.1\n3.14", "pypy3.13", ""])
def test_primary_version_is_validated(consumer, primary):
    """An unsupported or ambiguous primary interpreter must not silently alter the test matrix."""
    (consumer / ".python-version").write_text(primary)
    result, plan = run_planner(consumer, "lean", versions=["3.12", "3.13"])
    assert result.returncode != 0
    assert not plan


def test_unknown_profile_keys_fail_planning(consumer):
    """Misspelled configuration keys must not silently fall back to a default profile."""
    with (consumer / "pyproject.toml").open("a") as stream:
        stream.write('\n[tool.rhiza.ci]\nprofiel = "lean"\n')
    result, plan = run_planner(consumer)
    assert result.returncode != 0
    assert not plan

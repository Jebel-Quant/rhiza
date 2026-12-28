"""The roll-up ``CI gate`` and the job wiring it depends on, run against real plans."""

from __future__ import annotations

import json
import os
import subprocess  # nosec B404 - executes checked-in workflow scripts and fixture git commands
import sys

import pytest
import yaml

from tests.ci_planner import JOBS, PLAN, QUALITY, ROOT, WORKFLOW, git, run_planner

_GATE = next(s for s in JOBS["ci-gate"]["steps"] if s.get("name", "").startswith("Verify"))


def _gate(plan, changes=None):
    """Execute the shipped roll-up gate with simulated GitHub job results."""
    required = set(json.loads(plan["required_jobs"]))
    results = {name: {"result": "success" if name in required else "skipped"} for name in JOBS if name != "ci-gate"}
    results["generate-matrix"]["outputs"] = plan
    for name, value in (changes or {}).items():
        results[name]["result"] = value
    return subprocess.run(
        [sys.executable, "-c", _GATE["run"]],
        env={**os.environ, "RESULTS": json.dumps(results)},
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("profile", ["lean", "standard", "comprehensive"])
def test_gate_accepts_only_planned_success_and_intentional_skips(consumer, profile):
    """Intentional profile skips pass; every planned job must complete successfully."""
    result, plan = run_planner(consumer, profile)
    assert result.returncode == 0, result.stderr
    assert _gate(plan).returncode == 0
    for name in json.loads(plan["required_jobs"]):
        for status in ["failure", "cancelled", "skipped"]:
            gate = _gate(plan, {name: status})
            assert gate.returncode != 0, (name, status, gate.stdout, gate.stderr)
    if profile == "lean":
        assert _gate(plan, {"security": "failure"}).returncode != 0


# The gate and job wiring, one property per test (#1807): this was one C-rated function, in
# which the first wrong condition hid every later one.
_QUALITY_TASKS = ["fmt", "deps", "typecheck", "rhiza-test", "docs-coverage", "security", "license", "dist-check"]
_PLANNED = "needs.generate-matrix.outputs"
_CONDITIONS = {
    "test": f"{_PLANNED}.run_tests == 'true'",
    "lowest-deps": f"{_PLANNED}.run_lowest == 'true'",
    "minimal-deps": f"{_PLANNED}.run_minimal == 'true'",
    "typecheck": f"{_PLANNED}.consolidated != 'true' && {_PLANNED}.run_tests == 'true'",
    "quality": f"{_PLANNED}.consolidated == 'true'",
}
_STUB = yaml.safe_load((ROOT / "bundles/github-tests/.github/workflows/rhiza_ci.yml").read_text())
_DEFAULT_BRANCH_ONLY_PUSH = (
    "github.event_name != 'push' || github.ref == format('refs/heads/{0}', github.event.repository.default_branch)"
)
_FULL_VALIDATION = "${{ inputs.full-validation || false }}"


def _run_commands(job):
    """Return the commands of a job's ``Run ...`` steps, in order."""
    named = [s for s in job["steps"] if s.get("name", "").startswith("Run ")]
    return [s["run"] for s in named if "run" in s]


def test_gate_covers_every_job():
    """The gate needs every other job, so no branch of the plan escapes the roll-up."""
    assert set(JOBS["ci-gate"]["needs"]) == set(JOBS) - {"ci-gate"}


def test_consolidated_quality_runs_the_existing_security_gates():
    """Lean runs the same pinned checks as the split jobs, after authenticated setup, and none may fail open."""
    quality = JOBS["quality"]
    # Every gate fails closed on a skip, except dist-check: an unpackaged project builds nothing (#1848).
    assert _run_commands(quality) == [
        f'uvx "$RHIZA_TASK" {task}' + ("" if task == "dist-check" else " --strict") for task in _QUALITY_TASKS
    ]
    assert not any(s.get("continue-on-error") for s in quality["steps"])


@pytest.mark.parametrize("name", sorted(QUALITY))
def test_split_quality_jobs_yield_to_the_consolidated_job(name):
    """Each split quality job follows the plan and stands down when Lean consolidates them."""
    assert JOBS[name]["needs"] == "generate-matrix"
    assert JOBS[name]["if"] == f"{_PLANNED}.consolidated != 'true'"


@pytest.mark.parametrize(("name", "condition"), _CONDITIONS.items())
def test_planned_jobs_run_on_their_plan_output(name, condition):
    """Test, lowest-deps, typecheck and the consolidated quality job each run on their plan output."""
    assert JOBS[name]["if"] == condition


def test_test_matrix_comes_from_the_plan():
    """The test job's Python versions and platforms are the planned ones."""
    matrix = JOBS["test"]["strategy"]["matrix"]
    assert "test_matrix" in matrix["python-version"]
    assert "test_os" in matrix["os"]


@pytest.mark.parametrize("workflow", [_STUB, WORKFLOW], ids=["stub", "reusable"])
def test_consumer_triggers_preserve_feature_branch_prs_and_manual_full_validation(workflow):
    """Consumers schedule compatibility checks and offer full validation without filtering PR targets."""
    triggers = workflow.get("on", workflow.get(True))
    assert triggers["pull_request"] is None
    assert triggers["schedule"]
    assert triggers["workflow_dispatch"]["inputs"]["full-validation"]["type"] == "boolean"


def test_consumer_suppresses_branch_pushes():
    """Only default-branch pushes run, in the stub and in every entry job of the reusable workflow."""
    assert _STUB["jobs"]["ci"]["if"] == _DEFAULT_BRANCH_ONLY_PUSH
    assert JOBS["generate-matrix"]["if"] == _DEFAULT_BRANCH_ONLY_PUSH
    assert JOBS["ci-gate"]["if"] == f"always() && ({_DEFAULT_BRANCH_ONLY_PUSH})"


def test_a_branch_push_reports_no_gate_check():
    """No branch push may report a skipped gate, which satisfies the required check (#2001).

    A skipped job still creates a check run under its own name. The live workflow holds the
    gate itself, so its trigger must not fire at all. The stub cannot name a consumer's default
    branch, so it fires and skips the caller job, which reports as ``ci`` and never reaches
    the required ``ci / CI gate``.
    """
    live = WORKFLOW.get("on", WORKFLOW.get(True))
    assert live["push"] == {"branches": ["main"]}
    stub = _STUB.get("on", _STUB.get(True))
    assert stub["push"] is None
    assert _STUB["jobs"]["ci"]["if"] == _DEFAULT_BRANCH_ONLY_PUSH


def test_manual_full_validation_reaches_the_planner():
    """The stub forwards the dispatch input and the planner reads it, defaulting to false."""
    assert _STUB["jobs"]["ci"]["with"]["full-validation"] == _FULL_VALIDATION
    assert PLAN["env"]["FULL_VALIDATION"] == _FULL_VALIDATION


@pytest.mark.parametrize("profile", ["lean", "standard", "comprehensive"])
def test_gate_accepts_documentation_plan(consumer, profile):
    """Omitting application tests on verified docs-only diffs still produces a valid gate."""
    base = git(consumer, "rev-parse", "HEAD")
    (consumer / "README.md").write_text("# Documentation\n")
    git(consumer, "add", ".")
    git(consumer, "commit", "-qm", "Documentation")
    result, plan = run_planner(consumer, profile, event={"pull_request": {"base": {"sha": base}}})
    assert result.returncode == 0, result.stderr
    assert plan["run_tests"] == "false"
    assert _gate(plan).returncode == 0


def test_gate_rejects_empty_plan(consumer):
    """A missing required-job list cannot be mistaken for a successful empty run."""
    result, plan = run_planner(consumer)
    assert result.returncode == 0, result.stderr
    plan["required_jobs"] = "[]"
    assert _gate(plan, {"generate-matrix": "success"}).returncode != 0

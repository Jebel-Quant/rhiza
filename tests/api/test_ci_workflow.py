"""Tests for the rhiza_ci.yml workflow configuration."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest
import yaml

from tests.registry import pin as registry_pin
from tests.registry import require as require_registry
from tests.registry import resolves

MULTI_OS_MATRIX = 'RHIZA_CI_OS_MATRIX=["ubuntu-latest","windows-latest"]'
WORKFLOW_PATH = Path(".github") / "workflows" / "rhiza_ci.yml"

# ci-os-matrix relies on `printf` from a POSIX shell; MinGW make on Windows
# doesn't reproduce the same stdout, and JSON quoting in make variable
# assignments is incompatible with cmd.exe expansion.
_skip_on_windows = pytest.mark.skipif(
    sys.platform == "win32", reason="ci-os-matrix requires a POSIX shell (not available on Windows)"
)


# The two `make -f .rhiza/rhiza.mk ci-os-matrix` tests lived here. That recipe retired with
# `rhiza.mk`; the value now comes from `uvx rhiza-task ci-os-matrix`, which is what the workflow
# has called since #1546 and what the test below asserts. rhiza-task tests the resolution itself
# (including the empty-string-means-unset rule the per-caller matrix depends on), so re-testing it
# through a make wrapper that no longer exists would be testing nothing.


def test_ci_generate_matrix_reads_the_os_matrix_from_the_cli(root):
    """The OS matrix must come from a pinned rhiza-task, not from a make file path.

    This step used to run ``make -f .rhiza/rhiza.mk -s ci-os-matrix``, which put a
    *file path* into the reusable contract: a consumer that has replaced the synced make
    layer with the ``rhiza-task`` CLI then has to keep a stub at exactly that path, whose
    only caller is this step. Both readers take the value from ``.rhiza/.env``, so the
    switch changes nothing for a repo still on the make layer.

    The pin is asserted too. An unpinned ``uvx rhiza-task ci-os-matrix`` would let the
    matrix a build runs on move under a workflow that is itself called at a tag.
    """
    with (root / WORKFLOW_PATH).open(encoding="utf-8") as fh:
        workflow = yaml.safe_load(fh)

    steps = workflow["jobs"]["generate-matrix"]["steps"]
    os_step = next(step for step in steps if step.get("id") == "os")

    assert re.search(r"uvx rhiza-task@\d+\.\d+\.\d+ ci-os-matrix", os_step["run"]), (
        f"the OS matrix step must call a pinned rhiza-task, got: {os_step['run']!r}"
    )
    assert ".rhiza/rhiza.mk" not in os_step["run"], (
        "naming .rhiza/rhiza.mk here forces every migrated consumer to keep a stub at that path for this one step"
    )
    assert any("astral-sh/setup-uv@" in step.get("uses", "") for step in steps), (
        "generate-matrix installs no uv, so `uvx` would not be on PATH"
    )


def test_ci_security_job_runs_security_scans(root):
    """CI security job must run the security scans through the rhiza-task CLI."""
    with (root / WORKFLOW_PATH).open(encoding="utf-8") as fh:
        workflow = yaml.safe_load(fh)

    security_job = workflow["jobs"]["security"]
    run_steps = [step.get("run", "") for step in security_job.get("steps", [])]

    assert any('uvx "$RHIZA_TASK" security' in run for run in run_steps)


def test_ci_lowest_deps_job_reaches_pytest_through_the_task_graph(root):
    """The floors job must delegate to ``test-lowest`` rather than calling ``uv`` itself.

    This is #1666, and the assertion is about the *route* rather than the resolution flags.
    The job used to run ``uv sync --resolution lowest-direct`` and then
    ``uv run ... pytest`` directly, which reaches the suite without passing through
    ``install`` -- and therefore without ``setup``, the single insertion point a
    repository's ``local-setup.sh`` hangs off. A project whose tests need a native binary
    got a green ``test`` and a red job here on the same commit, blaming a dependency floor
    for a tool that was never installed.

    So a bare ``uv`` call is what this forbids. Asserting only the presence of
    ``test-lowest`` would still pass on a job that ran both, which is the state that
    reintroduces the bug while looking fixed.
    """
    with (root / WORKFLOW_PATH).open(encoding="utf-8") as fh:
        workflow = yaml.safe_load(fh)

    run_steps = [step.get("run", "") for step in workflow["jobs"]["lowest-deps"].get("steps", [])]

    assert any('uvx "$RHIZA_TASK" test-lowest' in run for run in run_steps), (
        "the floors job must delegate to rhiza-task's `test-lowest`"
    )
    assert not any(re.search(r"(?<![-\w])uv (sync|run)\b", run) for run in run_steps), (
        "a bare `uv sync`/`uv run` here bypasses `install`, and `setup` with it -- see #1666"
    )


def test_ci_minimal_deps_job_runs_the_import_test_through_the_task_graph(root):
    """The core-dependency job delegates to ``test-minimal``, never to a bare ``uv`` (#1904).

    The same route rule as ``lowest-deps``: a hand-written ``uv run --isolated
    --no-default-groups`` would bypass ``setup``, and with it a repository's
    ``local-setup.sh`` (#1666).
    """
    with (root / WORKFLOW_PATH).open(encoding="utf-8") as fh:
        workflow = yaml.safe_load(fh)

    run_steps = [step.get("run", "") for step in workflow["jobs"]["minimal-deps"].get("steps", [])]

    assert 'uvx "$RHIZA_TASK" test-minimal --strict' in run_steps
    assert not any(re.search(r"(?<![-\w])uv (sync|run)\b", run) for run in run_steps), (
        "a bare `uv sync`/`uv run` here bypasses `setup` -- see #1666"
    )


def test_the_pinned_cli_carries_test_minimal():
    """The ``minimal-deps`` job calls a task the pinned rhiza-task must have.

    ``test-minimal`` arrived in rhiza-task after 1.15.0. Until the pin moves past that, the
    job would fail every consumer's ``CI gate`` with an unknown-task error, so this holds the
    branch red with the reason instead of leaving the dependency to a PR note.
    """
    registry = require_registry()
    assert resolves(registry, "python", "test-minimal"), (
        f"{registry_pin()} has no `test-minimal` task, which `rhiza_ci.yml`'s `minimal-deps` job "
        f"runs. Release rhiza-task with it (Jebel-Quant/rhiza#1904), then bump every RHIZA_TASK pin."
    )


def test_ci_jobs_define_timeout_budgets(root):
    """CI jobs must define explicit timeout budgets."""
    with (root / WORKFLOW_PATH).open(encoding="utf-8") as fh:
        workflow = yaml.safe_load(fh)

    jobs = workflow["jobs"]
    expected = {
        "generate-matrix": 5,
        "test": 20,
        "lowest-deps": 20,
        "minimal-deps": 10,
        "typecheck": 5,
        "deptry": 5,
        "pre-commit": 5,
        "docs-coverage": 10,
        "security": 10,
        "license": 10,
        "rhiza-test": 5,
        "ci-gate": 5,
    }

    for job_name, timeout in expected.items():
        assert jobs[job_name]["timeout-minutes"] == timeout


def _gates_named_by_all() -> list[str]:
    """Return the gate names ``all`` depends on, from the rhiza-task registry.

    Read through :mod:`tests.registry`, the fourth caller of what used to be three copies of
    the same subprocess (#1583). Only this repo's layer is consulted: ``rust:all`` and
    ``go:all`` name a slightly different set, and asserting a Rust gate runs in a Python
    repo's CI would be nonsense.

    The ``assert gates`` below is the control this function already had, and it is why the
    #1580 breakage surfaced here as a red test rather than as a shrinking gate list. It stays
    even though :func:`tests.registry.load` now anchors on ``python:all`` too: that check says
    the key exists, this one says it has prerequisites, and an ``all`` that named nothing would
    make every assertion downstream vacuous.

    Returns:
        The prerequisite gate names, in declaration order.
    """
    registry = require_registry()
    gates = registry["python:all"]
    assert gates, "the registry reports no prerequisites for `all`, so this guard would be inert"
    return gates


def test_every_gate_named_by_make_all_runs_in_ci(root):
    """Each target `make all` names must be invoked by some CI job.

    `make all` is the local aggregate, and a target that only ever runs there is a gate
    in name only: it constrains one developer's habits, not the repo. `rhiza-test` was
    exactly that (#1523) — it ran the rhiza checks, including the doctests
    `RHIZA_DOCTEST_FOLDERS` scopes (#1517), and no workflow ever invoked it.

    Derived from `all`'s own prerequisite list rather than a hand-written set, so adding
    a gate to `all` without wiring it into CI fails here instead of passing silently. That
    list used to be the `all:` line in `python.mk`; since this repo moved to the rhiza-task
    shim it comes from the CLI's task registry instead, which is the same derivation against
    the new source of truth.
    """
    gates = _gates_named_by_all()

    workflows = (root / ".github" / "workflows").glob("*.yml")
    invoked = "\n".join(wf.read_text(encoding="utf-8") for wf in workflows)

    # Either interface counts: the gates run through `uvx "$RHIZA_TASK" <gate>` since
    # v1.4.0 retired the make layer, while the mother-repo-only `e2e` is a real Make rule
    # in this repo's own Makefile. What must hold is that some workflow invokes the gate.
    missing = [gate for gate in gates if f'uvx "$RHIZA_TASK" {gate}' not in invoked and f"make {gate}" not in invoked]
    assert not missing, (
        f"these targets are named by `make all` but no .github/workflows job runs them: "
        f"{missing}. A gate that runs only locally cannot block a pull request (#1523)."
    )


def test_ci_gate_rolls_up_rhiza_test(root):
    """The roll-up gate must depend on rhiza-test, which is what makes it *required*.

    Branch protection requires the "CI gate" context and not the per-job names, so a job
    absent from `needs` reports its own check run and blocks nothing. Adding rhiza-test
    to the roll-up is what gave it teeth without a seventh required context — which would
    have meant editing the ruleset, its bundle copy, and the sync test pinning the
    `ci / ` prefix between them.
    """
    with (root / WORKFLOW_PATH).open(encoding="utf-8") as fh:
        workflow = yaml.safe_load(fh)

    gate = workflow["jobs"]["ci-gate"]
    assert "rhiza-test" in gate["needs"], (
        f"ci-gate needs {gate['needs']}, which omits rhiza-test — so a failing "
        f"rhiza-test would not block the PR (#1523)."
    )

    verify = next(s for s in gate["steps"] if s.get("name", "").startswith("Verify"))
    assert verify["env"]["RESULTS"] == "${{ toJSON(needs) }}"
    assert 'results[name]["result"] != "success"' in verify["run"]


def test_ci_cache_keys_match_audit_policy(root):
    """CI cache keys must follow the documented shared key format."""
    with (root / WORKFLOW_PATH).open(encoding="utf-8") as fh:
        workflow = yaml.safe_load(fh)

    test_steps = workflow["jobs"]["test"]["steps"]
    uv_cache_step = next(step for step in test_steps if step.get("name") == "Cache uv artifacts")
    assert uv_cache_step["with"]["key"] == "${{ runner.os }}-uv-${{ hashFiles('uv.lock') }}"

    # The job id stays `pre-commit` and its display name stays "Pre-commit hooks": that
    # name was a required status check until #1744 reduced the ruleset file to `CI gate`,
    # and a live ruleset not yet re-applied still names it -- renaming it would leave
    # those PRs waiting on a context that never reports.
    # What the hook runner is called is a detail of the recipe; what the check is called
    # is a contract with branch protection.
    pre_commit_steps = workflow["jobs"]["pre-commit"]["steps"]
    prek_cache_step = next(step for step in pre_commit_steps if step.get("name") == "Cache prek environments")
    assert prek_cache_step["with"]["path"] == "~/.cache/prek", (
        "prek caches under ~/.cache/prek, not pre-commit's directory"
    )
    assert prek_cache_step["with"]["key"] == "${{ runner.os }}-prek-${{ hashFiles('.pre-commit-config.yaml') }}", (
        "the key still hashes .pre-commit-config.yaml — prek reads the same file"
    )


def test_ci_test_job_runs_make_under_bash(root):
    """CI test job must run the test gate under bash for Windows compatibility."""
    with (root / WORKFLOW_PATH).open(encoding="utf-8") as fh:
        workflow = yaml.safe_load(fh)

    run_tests_step = next(step for step in workflow["jobs"]["test"]["steps"] if step.get("name") == "Run tests")
    assert run_tests_step["shell"] == "bash"
    assert 'uvx "$RHIZA_TASK" test' in run_tests_step["run"]


def test_ci_typecheck_job_documents_ty_and_mypy(root):
    """CI typecheck job must advertise the ty+mypy cross-check."""
    with (root / WORKFLOW_PATH).open(encoding="utf-8") as fh:
        workflow = yaml.safe_load(fh)

    typecheck_steps = workflow["jobs"]["typecheck"]["steps"]
    typecheck_step = next(step for step in typecheck_steps if step.get("run") == 'uvx "$RHIZA_TASK" typecheck --strict')
    assert "ty and mypy" in typecheck_step["name"]


def test_ci_workflow_header_documents_classifier_driven_matrix(root):
    """CI workflow header must document that Python classifiers drive the matrix."""
    content = (root / WORKFLOW_PATH).read_text(encoding="utf-8")
    assert "Programming Language :: Python :: 3.x" in content
    assert "Adding/removing classifiers updates CI Python coverage automatically" in content


def test_ci_workflow_generate_matrix_uses_baipp_classifier_output(root):
    """CI matrix generation must use BAIPP classifier output instead of rhiza-tools."""
    with (root / WORKFLOW_PATH).open(encoding="utf-8") as fh:
        workflow = yaml.safe_load(fh)

    generate_matrix = workflow["jobs"]["generate-matrix"]
    steps = generate_matrix["steps"]
    versions_step = next(step for step in steps if step.get("id") == "versions")
    versions_output_step = next(step for step in steps if step.get("id") == "versions-output")

    assert "hynek/build-and-inspect-python-package@" in versions_step["uses"]
    assert "supported_python_classifiers_json_array" in versions_output_step["env"]["VERSIONS"]
    assert generate_matrix["outputs"]["matrix"] == "${{ steps.versions-output.outputs.list }}"
    assert "make -f .rhiza/rhiza.mk -s version-matrix" not in versions_output_step["run"]


# Gates that execute the consumer's own code, rather than reading its source as text.
# `docs-coverage` is not one of them despite the name: the pattern requires the space,
# so `"$RHIZA_TASK" docs-coverage` does not match `"$RHIZA_TASK" coverage`.
_RUNS_PROJECT_CODE = re.compile(
    r'"\$RHIZA_TASK" (test|rhiza-test|coverage|benchmark|stress|hypothesis-test)\b|\bpytest\b'
)


def _checkout(job):
    """Return a job's ``actions/checkout`` step, or None when it never checks the repository out."""
    return next((s for s in job.get("steps") or [] if "actions/checkout" in str(s.get("uses", ""))), None)


def _runs_project_code(job):
    """Whether any step of a job runs a gate that executes the consumer's code."""
    return any(_RUNS_PROJECT_CODE.search(step.get("run") or "") for step in job.get("steps") or [])


@pytest.fixture
def code_jobs(root):
    """The live CI jobs that execute the consumer's code, derived from what each job runs."""
    with (root / WORKFLOW_PATH).open(encoding="utf-8") as fh:
        workflow = yaml.safe_load(fh)
    return {name: job for name, job in workflow["jobs"].items() if _runs_project_code(job)}


def test_ci_jobs_that_run_project_code_check_the_repository_out(code_jobs):
    """Any CI job that executes the consumer's code must check the repository out at all."""
    for name, job in code_jobs.items():
        assert _checkout(job) is not None, f"{name} runs project code but never checks the repository out"


def test_ci_jobs_that_run_project_code_check_out_lfs(code_jobs):
    """Any CI job that executes the consumer's code must fetch its LFS content.

    A checkout without `lfs: true` writes the pointer file — a few lines of text naming
    an oid — where the payload belongs. Nothing fails at checkout; it fails later, inside
    whatever opens the file, as a corrupt-content error about the consumer's data rather
    than about the checkout. Jebel-Quant/trends#256 hit exactly that: `rhiza-test` runs
    README validation, which executes the ```python fences, and a fence reading the demo
    parquet that ships with the repo died on

        polars: parquet: File out of specification: The file must end with PAR1

    while `test` — same repo, same file, `lfs: true` since long before — passed. `rhiza-test`
    was new in #1523, and the job was written from the static-analysis jobs beside it.

    Derived from what each job runs rather than a hand-kept list of job names, so a future
    job wired to a code-running gate fails here instead of shipping the same bug. The
    static jobs (typecheck, deps, fmt, security, license, docs-coverage) read the tree as
    text and are deliberately left alone: LFS content costs bandwidth and a smudge on every
    file, and none of them open the data.
    """
    options = {name: (_checkout(job) or {}).get("with") for name, job in code_jobs.items()}
    offenders = {name: given for name, given in options.items() if (given or {}).get("lfs") is not True}

    assert not offenders, (
        f"these jobs execute the consumer's code but check out without `lfs: true`, so an "
        f"LFS-tracked fixture reaches the reader as a pointer file: {sorted(offenders)}. "
        f"The failure surfaces as corrupt data, not as a checkout problem "
        f"(Jebel-Quant/trends#256)."
    )

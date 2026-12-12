"""The reusable CI and weekly workflows in every language layer (#1847).

``rhiza_ci.yml`` was Python's alone: its planner read Python classifiers and
``.python-version``, every gate job ran without a Rust or Go toolchain, and the weekly
workflow ran ``uv sync --upgrade`` and a pip-audit of ``uv.lock``. On a Rust or Go
consumer the first run failed in planning. Now the planner is told the layer -- asked of
the same rhiza-task pin the gates run through -- and the jobs install that layer's
toolchain.

The planner is executed here, lifted out of the YAML, as ``test_ci_profiles.py`` does for
Python consumers; the wiring is asserted on the parsed workflow, where YAML aliases have
already been expanded into the steps each job really runs.
"""

from __future__ import annotations

import json
import os
import subprocess  # nosec B404 - executes the checked-in planner against fixture projects
import sys
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]
_CI = yaml.safe_load((_ROOT / ".github/workflows/rhiza_ci.yml").read_text(encoding="utf-8"))
_WEEKLY = yaml.safe_load((_ROOT / ".github/workflows/rhiza_weekly.yml").read_text(encoding="utf-8"))
_BOOK = yaml.safe_load((_ROOT / ".github/workflows/rhiza_book.yml").read_text(encoding="utf-8"))
_JOBS = _CI["jobs"]
_PLAN = next(s for s in _JOBS["generate-matrix"]["steps"] if s.get("id") == "plan")

_LAYER = "needs.generate-matrix.outputs.layer"
_TOOLCHAINS = {
    "Install the Rust toolchain": f"{_LAYER} == 'rust'",
    "Install the cargo subcommands": f"{_LAYER} == 'rust'",
    "Install Go": f"{_LAYER} == 'go'",
}
# Every job that runs a rhiza-task gate. lowest-deps is Python's alone and never planned
# for another layer.
_GATE_JOBS = [
    "test",
    "typecheck",
    "deptry",
    "rhiza-test",
    "pre-commit",
    "docs-coverage",
    "security",
    "dist-check",
    "license",
    "quality",
]


def _plan(project: Path, layer: str, event_name: str = "pull_request", full: bool = False):
    """Run the shipped planner in ``project`` for one layer.

    Args:
        project: The consumer checkout.
        layer: What the detection step reported.
        event_name: The triggering event.
        full: The ``full-validation`` input.

    Returns:
        The completed process and the outputs it wrote.
    """
    event = project.parent / f"{project.name}-event.json"
    event.write_text("{}")
    output = project.parent / f"{project.name}-output.txt"
    output.write_text("")
    result = subprocess.run(  # nosec B603 - fixed interpreter running a checked-in script
        [sys.executable, "-c", _PLAN["run"]],
        cwd=project,
        env={
            **os.environ,
            "GITHUB_EVENT_PATH": str(event),
            "GITHUB_EVENT_NAME": event_name,
            "GITHUB_OUTPUT": str(output),
            "FULL_VALIDATION": str(full).lower(),
            "LAYER": layer,
            # The metadata steps are skipped outside Python, and a skipped step's output
            # reaches the planner as an empty string.
            "VERSIONS": '["3.12", "3.13"]' if layer == "python" else "",
            "PLATFORMS": '["ubuntu-latest"]',
            "TEST_RUNNER": "",
            "QUALITY_RUNNER": "",
        },
        capture_output=True,
        text=True,
        check=False,
    )
    outputs = dict(line.split("=", 1) for line in output.read_text().splitlines())
    return result, outputs


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """A bare consumer checkout: no pyproject.toml, no .python-version."""
    folder = tmp_path / "consumer"
    folder.mkdir()
    return folder


class TestPlanner:
    """What the planner decides for each layer."""

    @pytest.mark.parametrize("layer", ["rust", "go"])
    @pytest.mark.parametrize(("event_name", "full"), [("pull_request", False), ("schedule", False), ("push", True)])
    def test_a_toolchain_layer_plans_one_entry_and_no_lowest_deps(self, project, layer, event_name, full):
        """One toolchain rather than a matrix of interpreters, and no test-lowest, ever.

        Args:
            project: The consumer checkout.
            layer: The layer under test.
            event_name: The triggering event.
            full: The ``full-validation`` input.
        """
        result, plan = _plan(project, layer, event_name, full)
        assert result.returncode == 0, result.stderr
        assert plan["layer"] == layer
        assert plan["primary"] == layer
        assert json.loads(plan["test_matrix"]) == [layer]
        assert json.loads(plan["typecheck_matrix"]) == [layer]
        assert plan["run_lowest"] == "false"
        assert plan["run_minimal"] == "false"
        assert not {"lowest-deps", "minimal-deps"} & set(json.loads(plan["required_jobs"]))

    @pytest.mark.parametrize("layer", ["rust", "go"])
    def test_a_toolchain_layer_keeps_every_quality_gate(self, project, layer):
        """Leaving Python changes which engine runs a gate, never which gates run.

        Args:
            project: The consumer checkout.
            layer: The layer under test.
        """
        result, plan = _plan(project, layer)
        assert result.returncode == 0, result.stderr
        required = set(json.loads(plan["required_jobs"]))
        assert {"test", "typecheck", "deptry", "rhiza-test", "pre-commit", "docs-coverage", "security"} <= required
        assert {"license", "dist-check"} <= required

    def test_a_rust_profile_comes_from_rhiza_toml(self, project):
        """rhiza.toml is where a project without a pyproject.toml keeps its settings."""
        (project / "rhiza.toml").write_text('[tool.rhiza.ci]\nprofile = "lean"\n')
        result, plan = _plan(project, "rust")
        assert result.returncode == 0, result.stderr
        assert plan["profile"] == "lean"
        assert plan["consolidated"] == "true"

    def test_python_still_plans_its_classifier_matrix(self, project):
        """The Python path is unchanged; typecheck runs the classifiers, as before."""
        (project / "pyproject.toml").write_text('[project]\nname = "a"\n')
        (project / ".python-version").write_text("3.13\n")
        result, plan = _plan(project, "python")
        assert result.returncode == 0, result.stderr
        assert plan["layer"] == "python"
        assert plan["primary"] == "3.13"
        assert json.loads(plan["typecheck_matrix"]) == ["3.12", "3.13"]
        assert plan["run_lowest"] == "true"
        assert plan["run_minimal"] == "true"
        assert "minimal-deps" in json.loads(plan["required_jobs"])

    @pytest.mark.parametrize("layer", ["", "python rust", "java"])
    def test_anything_but_one_layer_fails_planning(self, project, layer):
        """Guessing would run one language's gates against another's code.

        Args:
            project: The consumer checkout.
            layer: What the detection step reported.
        """
        result, outputs = _plan(project, layer)
        assert result.returncode != 0
        assert "Expected exactly one language layer" in result.stderr
        assert not outputs


class TestDetection:
    """The planner's layer comes from rhiza-task, before anything Python-specific runs."""

    def test_the_layer_is_asked_of_the_pinned_cli(self):
        """The same pin every gate runs through, so the two cannot disagree."""
        steps = _JOBS["generate-matrix"]["steps"]
        detect = next(s for s in steps if s.get("id") == "layer")
        assert detect["run"] == 'echo "layer=$(uvx "$RHIZA_TASK" print layers)" >> "$GITHUB_OUTPUT"'
        assert _PLAN["env"]["LAYER"] == "${{ steps.layer.outputs.layer }}"
        assert _JOBS["generate-matrix"]["outputs"]["layer"] == "${{ steps.layer.outputs.layer }}"

    @pytest.mark.parametrize("step_id", ["versions", "versions-output"])
    def test_the_python_metadata_build_is_python_only(self, step_id):
        """build-and-inspect-python-package fails on a project with no Python package.

        Args:
            step_id: The metadata step.
        """
        steps = _JOBS["generate-matrix"]["steps"]
        ids = [s.get("id") for s in steps]
        step = steps[ids.index(step_id)]
        assert step["if"] == "steps.layer.outputs.layer == 'python'"
        assert ids.index("layer") < ids.index(step_id)


class TestToolchains:
    """Each gate job installs its layer's toolchain before running a gate."""

    @pytest.mark.parametrize("job", _GATE_JOBS)
    @pytest.mark.parametrize(("name", "condition"), _TOOLCHAINS.items())
    def test_every_gate_job_installs_the_toolchain_for_its_layer_only(self, job, name, condition):
        """A Python run must not install cargo or go, and a Rust run must not lack cargo.

        Args:
            job: The gate job.
            name: The toolchain step.
            condition: The layer it belongs to.
        """
        found = [s for s in _JOBS[job]["steps"] if s.get("name") == name]
        assert len(found) == 1, f"{job} has {len(found)} '{name}' steps"
        assert found[0]["if"] == condition

    @pytest.mark.parametrize("job", _GATE_JOBS)
    def test_toolchains_come_before_the_first_gate(self, job):
        """A gate run before its toolchain would fail with `cargo: command not found`.

        Args:
            job: The gate job.
        """
        steps = _JOBS[job]["steps"]
        names = [s.get("name") for s in steps]
        first_gate = next(i for i, s in enumerate(steps) if '"$RHIZA_TASK"' in s.get("run", ""))
        for name in _TOOLCHAINS:
            assert names.index(name) < first_gate

    @pytest.mark.parametrize("job", ["lowest-deps", "minimal-deps"])
    def test_a_python_only_job_installs_no_toolchain(self, job):
        """test-lowest and test-minimal are Python's, and the planner never schedules them elsewhere.

        Args:
            job: A job only the Python layer plans.
        """
        names = {s.get("name") for s in _JOBS[job]["steps"]}
        assert not names & set(_TOOLCHAINS)

    @pytest.mark.parametrize("job", ["test", "typecheck", "quality"])
    def test_uv_is_given_a_python_version_only_for_python(self, job):
        """``python-version: rust`` would ask uv for an interpreter called rust.

        Args:
            job: A job that pins uv's interpreter.
        """
        versions = [
            s["with"]["python-version"]
            for s in _JOBS[job]["steps"]
            if "setup-uv" in s.get("uses", "") and "python-version" in s.get("with", {})
        ]
        assert versions
        assert all(v.startswith(f"${{{{ {_LAYER} == 'python' && ") and v.endswith("|| '' }}") for v in versions)

    def test_licenses_md_is_generated_only_for_python(self):
        """pip-licenses lists a Python environment; the other layers have none."""
        step = next(s for s in _JOBS["license"]["steps"] if s.get("name") == "Generate LICENSES.md")
        assert step["if"] == f"{_LAYER} == 'python'"


class TestWeekly:
    """The weekly workflow's Python-only jobs wait for the layer."""

    def test_the_layer_job_asks_the_pinned_cli(self):
        """Same question, same pin as CI."""
        job = _WEEKLY["jobs"]["layer"]
        detect = next(s for s in job["steps"] if s.get("id") == "layer")
        assert detect["run"] == 'echo "layer=$(uvx "$RHIZA_TASK" print layers)" >> "$GITHUB_OUTPUT"'
        assert job["outputs"]["layer"] == "${{ steps.layer.outputs.layer }}"

    @pytest.mark.parametrize("job", ["dep-compat-test", "advisories"])
    def test_python_only_jobs_run_only_for_python(self, job):
        """``uv sync --upgrade`` and a pip-audit of uv.lock fail without a pyproject.toml.

        Args:
            job: The Python-only job.
        """
        assert _WEEKLY["jobs"][job]["needs"] == "layer"
        assert _WEEKLY["jobs"][job]["if"] == "needs.layer.outputs.layer == 'python'"

    @pytest.mark.parametrize("job", ["semgrep", "link-check"])
    def test_language_neutral_jobs_do_not_wait_for_the_layer(self, job):
        """Semgrep and the README link check apply to every project.

        Args:
            job: A language-neutral job.
        """
        assert "layer" not in str(_WEEKLY["jobs"][job].get("needs", ""))


class TestBook:
    """The book build installs the layer's toolchain instead of syncing a venv (#1857)."""

    _STEPS = _BOOK["jobs"]["build"]["steps"]
    _NAMES = [step.get("name") for step in _STEPS]
    _BOOK_LAYER = "steps.layer.outputs.layer"

    def _named(self, name: str) -> dict:
        """Return the build job's step called ``name``.

        Args:
            name: The step's ``name:``.

        Returns:
            The step.
        """
        return self._STEPS[self._NAMES.index(name)]

    def test_the_layer_is_asked_of_the_pinned_cli(self):
        """Same question, same pin as CI."""
        detect = next(s for s in self._STEPS if s.get("id") == "layer")
        assert detect["run"] == 'echo "layer=$(uvx "$RHIZA_TASK" print layers)" >> "$GITHUB_OUTPUT"'

    def test_the_venv_is_synced_only_for_python(self):
        """``uv sync --frozen`` fails outright on a project with no pyproject.toml."""
        sync = next(s for s in self._STEPS if "uv sync" in s.get("run", ""))
        assert sync["if"] == f"{self._BOOK_LAYER} == 'python'"

    @pytest.mark.parametrize(
        ("name", "layer"),
        [("Install the Rust toolchain", "rust"), ("Install the cargo subcommands", "rust"), ("Install Go", "go")],
    )
    def test_the_toolchain_is_installed_for_its_layer_before_the_build(self, name, layer):
        """``book`` runs ``test`` first, which needs cargo nextest or go.

        Args:
            name: The toolchain step.
            layer: The layer it belongs to.
        """
        step = self._named(name)
        assert step["if"] == f"{self._BOOK_LAYER} == '{layer}'"
        assert self._NAMES.index("Detect the language layer") < self._NAMES.index(name)
        assert self._NAMES.index(name) < self._NAMES.index("Make the book")

    def test_nextest_is_among_the_cargo_subcommands(self):
        """Rust's ``test`` is ``cargo nextest``; without it the prerequisite fails."""
        assert "cargo-nextest" in self._named("Install the cargo subcommands")["with"]["tool"].split(",")

"""Run the steps of the two shipped GitHub release workflows, shared by the release tests.

Used by ``tests/api/test_release_*.py``. The publisher guards are rhiza-task tasks (#1980),
so a step that calls the CLI runs it for real, at the workflow's own pin.
"""

from __future__ import annotations

import functools
import os
import re
import subprocess  # nosec B404 - executes repository-owned workflow scripts in fixture projects
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RELEASE_WORKFLOWS = (
    ".github/workflows/rhiza_release.yml",
    "bundles/github/.github/workflows/rhiza_release.yml",
)


@functools.cache
def _cli_unavailable(pin):
    """Return why the pinned CLI cannot run here, or an empty string when it can."""
    probe = subprocess.run(["uvx", pin, "--help"], capture_output=True, text=True, check=False)
    return probe.stderr[-400:] if probe.returncode else ""


def require_cli(pin):
    """Skip a local offline run; in CI an unrunnable pin fails, or the guards go untested in green."""
    reason = _cli_unavailable(pin)
    if reason and os.environ.get("CI"):
        pytest.fail(f"could not run {pin}:\n{reason}")
    if reason:
        pytest.skip(f"could not run {pin} (offline?):\n{reason}")


def find_step(workflow, job, name):
    """Return a named workflow step."""
    return next(step for step in workflow["jobs"][job]["steps"] if step.get("name") == name)


def run_step(step, directory, **environment):
    """Run the actual shell with Actions' fail-fast flags and isolated outputs."""
    if '"$RHIZA_TASK"' in step["run"]:
        require_cli(os.environ["RHIZA_TASK"])
    output = directory / "github-output"
    output.write_text("")
    result = subprocess.run(
        ["bash", "--noprofile", "--norc", "-e", "-o", "pipefail", "-c", step["run"]],
        cwd=directory,
        env={**os.environ, "GITHUB_OUTPUT": str(output), **environment},
        capture_output=True,
        text=True,
        check=False,
    )
    return result, output.read_text()


def parse_outputs(text):
    """Parse the single-line outputs used by publisher decisions."""
    return dict(line.split("=", 1) for line in text.splitlines())


def plan_release(workflow, directory, *, mode="", buildable="true", private=False, action="action.yml", **environment):
    """Prepare project metadata and execute the publisher configuration guard."""
    classifier = '"Private :: Do Not Upload"' if private else ""
    (directory / "pyproject.toml").write_text(f'[project]\nname="demo"\nclassifiers=[{classifier}]\n')
    if action:
        target = directory / ".github/actions/release-publish" / action
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("runs:\n  using: composite\n  steps:\n    - shell: bash\n      run: exit 1\n")
    result, output = run_step(
        find_step(workflow, "pypi", "Validate publisher configuration"),
        directory,
        RELEASE_PUBLISHER=mode,
        BUILDABLE=buildable,
        TAG="v1.2.3-rc.1",
        PYPI_REPOSITORY_URL="",
        PYPI_TOKEN="",
        **environment,
    )
    return result, parse_outputs(output)


def condition_holds(expression, values, *, cancelled=False):
    """Evaluate the workflow's conjunction/disjunction grammar without Python eval."""
    expression = expression.removeprefix("${{").removesuffix("}}").strip()
    expression = expression.replace("!cancelled()", str(not cancelled).lower())
    for key, value in sorted(values.items(), key=lambda item: -len(item[0])):
        expression = expression.replace(key, repr(value))
    terms = []
    for disjunction in expression.split("||"):
        conjunction = []
        for atom in disjunction.split("&&"):
            atom = atom.strip()
            if atom in {"true", "false"}:
                conjunction.append(atom == "true")
                continue
            match = re.fullmatch(r"'([^']*)'\s*(==|!=)\s*'([^']*)'", atom)
            assert match is not None, f"Unsupported expression: {atom}"
            left, operator, right = match.groups()
            conjunction.append((left == right) if operator == "==" else (left != right))
        terms.append(all(conjunction))
    return any(terms)

"""The CI planner of ``rhiza_ci.yml``, lifted out of the YAML and run against a consumer project.

Shared by the tests of its presets, of the roll-up gate and of the runner selection.
"""

from __future__ import annotations

import json
import os
import subprocess  # nosec B404 - executes checked-in workflow scripts and fixture git commands
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = yaml.safe_load((ROOT / ".github/workflows/rhiza_ci.yml").read_text())
JOBS = WORKFLOW["jobs"]
PLAN = next(s for s in JOBS["generate-matrix"]["steps"] if s.get("id") == "plan")
VERSIONS = ["3.12", "3.13", "3.14"]
PLATFORMS = ["ubuntu-latest", "macos-latest"]
QUALITY = {"deptry", "rhiza-test", "pre-commit", "docs-coverage", "security", "license", "dist-check"}


def git(folder, *args):
    """Run Git in a disposable consumer repository."""
    return subprocess.check_output(["git", "-C", str(folder), *args], text=True).strip()


def init_consumer(folder):
    """Commit an application and primary Python version into ``folder``."""
    (folder / "pyproject.toml").write_text('[project]\nname = "consumer"\nversion = "0.1.0"\n')
    (folder / ".python-version").write_text("3.13.2\n")
    (folder / "app.py").write_text("value = 1\n")
    git(folder, "init", "-b", "main")
    git(folder, "config", "user.name", "CI test")
    git(folder, "config", "user.email", "ci@example.invalid")
    git(folder, "add", ".")
    git(folder, "commit", "-qm", "Initial project")
    return folder


def run_planner(
    consumer,
    profile=None,
    event_name="pull_request",
    event=None,
    full=False,
    versions=None,
    platforms=None,
    runners=None,
    layer="python",
):
    """Execute the actual workflow Python step, returning its machine-readable outputs."""
    if profile is not None:
        with (consumer / "pyproject.toml").open("a") as stream:
            stream.write(f"\n[tool.rhiza.ci]\nprofile = {json.dumps(profile)}\n")
    # Runner files live outside the checkout so Git diff cannot accidentally include them.
    event_file = consumer.parent / f"{consumer.name}-event.json"
    output_file = consumer.parent / f"{consumer.name}-output.txt"
    event_file.write_text(json.dumps(event or {}))
    output_file.write_text("")
    result = subprocess.run(
        [sys.executable, "-c", PLAN["run"]],
        cwd=consumer,
        env={
            **os.environ,
            "GITHUB_EVENT_PATH": str(event_file),
            "GITHUB_EVENT_NAME": event_name,
            "GITHUB_OUTPUT": str(output_file),
            "FULL_VALIDATION": str(full).lower(),
            "LAYER": layer,
            "VERSIONS": json.dumps(VERSIONS if versions is None else versions),
            "PLATFORMS": json.dumps(PLATFORMS if platforms is None else platforms),
            "TEST_RUNNER": "",
            "QUALITY_RUNNER": "",
            **(runners or {}),
        },
        capture_output=True,
        text=True,
        check=False,
    )
    outputs = dict(line.split("=", 1) for line in output_file.read_text().splitlines())
    return result, outputs

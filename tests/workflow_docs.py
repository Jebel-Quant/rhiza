"""Helpers for tests that read the live workflows as parsed YAML."""

from __future__ import annotations

from pathlib import Path

import yaml


def load_workflow(path: Path) -> dict:
    """Load a workflow YAML file and return the parsed document."""
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def all_steps(doc: dict) -> list[dict]:
    """Return every step of every job in a parsed workflow, in document order."""
    return [step for job in doc["jobs"].values() for step in job.get("steps") or ()]


def step_runs(steps: list[dict]) -> list[str]:
    """Return each step's ``run`` script, or the empty string for a ``uses`` step."""
    return [step.get("run") or "" for step in steps]


def indices_containing(runs: list[str], fragment: str) -> list[int]:
    """Return the positions of the scripts that contain ``fragment``."""
    return [index for index, run in enumerate(runs) if fragment in run]

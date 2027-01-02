"""The GitHub design review may post its comment, and may run nothing else (#2037).

The prompt asked for a pull request comment while ``--allowedTools`` named no command that
posts one. The action starts in auto mode unless told otherwise, where a safety review decides
on every command the list does not cover: posting depended on that review, and the list that
was meant to keep the job read-only was not a limit at all.
"""

from __future__ import annotations

import shlex
from pathlib import Path

import pytest
import yaml

_WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "rhiza_quality_review.yml"
_READ_ONLY = {"Read", "Grep", "Glob", "Bash(git diff *)", "Bash(git log *)", "Bash(git show *)", "Bash(git status)"}


@pytest.fixture(scope="module")
def review() -> dict[str, str]:
    """Return the inputs of the step that runs the Claude action."""
    steps = yaml.safe_load(_WORKFLOW.read_text(encoding="utf-8"))["jobs"]["quality-review"]["steps"]
    (inputs,) = [s["with"] for s in steps if s.get("uses", "").startswith("anthropics/claude-code-action@")]
    return inputs


def _flag(review: dict[str, str], name: str) -> str:
    """Return the value that follows a flag in the step's ``claude_args``."""
    args = shlex.split(review["claude_args"])
    return args[args.index(name) + 1]


def test_the_tool_list_is_strict(review: dict[str, str]) -> None:
    """Mode ``default`` denies whatever no rule covers, since nobody is there to ask."""
    assert _flag(review, "--permission-mode") == "default"


def test_only_reading_and_commenting_are_allowed(review: dict[str, str]) -> None:
    """The comment command is allowed, and it is the only one that writes."""
    assert set(_flag(review, "--allowedTools").split(",")) == _READ_ONLY | {"Bash(gh pr comment *)"}


def test_the_prompt_names_the_pull_request(review: dict[str, str]) -> None:
    """The checkout is a detached merge commit, from which ``gh`` cannot find the pull request."""
    command = "gh pr comment ${{ github.event.pull_request.number }} --repo ${{ github.repository }}"
    assert command in review["prompt"]


def test_the_job_may_write_the_comment() -> None:
    """The workflow token needs the permission the command uses."""
    jobs = yaml.safe_load(_WORKFLOW.read_text(encoding="utf-8"))["jobs"]
    assert jobs["quality-review"]["permissions"]["pull-requests"] == "write"

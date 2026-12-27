"""Every CI gate runs with ``--strict``, so a skipped gate cannot report green (#1848).

rhiza-task's guards skip a gate when its folder is missing, holds nothing to measure, or
its tool is absent, and a skip exits 0. Without ``--strict`` that skip passed, and ``CI
gate`` rolled it up as green: a run that measured nothing, the failure HISTORY.md lists
most often. ``--strict`` turns every skip -- the gate's and its prerequisites' -- into a
failure.

The exemptions are the cases where nothing to measure is a legitimate answer for some
consumers, each with its reason. An exemption nothing uses any more fails, so the list
cannot outlive its reasons.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]

# The workflows merge gates run in: the live reusable GitHub one, GitLab's bundled
# templates, and the workflow only this repository runs. GitLab's quality jobs gate merge
# requests too; the first version of this list left them out, so their
# deps/fmt/docs-coverage still passed on a skip.
_CI_WORKFLOWS = (
    ".github/workflows/rhiza_ci.yml",
    "bundles/gitlab-tests/.gitlab/workflows/rhiza_ci.yml",
    "bundles/gitlab/.gitlab/workflows/rhiza_quality.yml",
    # The mother repo's own gates, which consumers never run (#1977).
    ".github/workflows/rhiza_e2e.yml",
)

# Tasks invoked without --strict, and why.
_EXEMPT = {
    # A query, not a gate: it reports the language layer and measures nothing.
    "print": "answers a question; there is no skip to promote",
    # An application, or this repository, has no [build-system] and builds nothing. The
    # release runs it with --strict, gated on there being something to build.
    "dist-check": "an unpackaged project legitimately builds nothing",
}

# Everything after the pin up to the end of the shell word list: the task and its flags.
_INVOCATION = re.compile(r'uvx "\$RHIZA_TASK" ([a-z][a-z-]*)([^\n"]*)')


def _invocations() -> list[tuple[str, str, str]]:
    """Return every ``uvx "$RHIZA_TASK"`` call in the CI workflows.

    Returns:
        ``(workflow, task, rest of the line)`` for each call.
    """
    found = []
    for workflow in _CI_WORKFLOWS:
        text = (_ROOT / workflow).read_text(encoding="utf-8")
        found.extend((workflow, task, rest) for task, rest in _INVOCATION.findall(text))
    return found


_CALLS = _invocations()


def test_the_scan_finds_the_gates():
    """A scan that matched nothing would pass every assertion below."""
    tasks = {task for _, task, _ in _CALLS}
    assert {"test", "typecheck", "deps", "fmt", "docs-coverage", "security", "license"} <= tasks
    for workflow in _CI_WORKFLOWS:
        assert any(w == workflow for w, _, _ in _CALLS), f"no rhiza-task call found in {workflow}"


@pytest.mark.parametrize(("workflow", "task", "rest"), _CALLS, ids=lambda v: str(v).strip())
def test_every_gate_is_strict(workflow, task, rest):
    """A gate that skips must fail the run, unless skipping is a legitimate answer.

    Args:
        workflow: The workflow file.
        task: The rhiza-task task.
        rest: The flags that follow it.
    """
    strict = "--strict" in rest.split()
    if task in _EXEMPT:
        assert not strict, f"{workflow}: {task} is exempt ({_EXEMPT[task]}) but runs --strict; drop the exemption"
    else:
        assert strict, f"{workflow}: `{task}` runs without --strict, so a skip would report green"


@pytest.mark.parametrize("task", sorted(_EXEMPT))
def test_every_exemption_is_still_used(task):
    """An exemption for a call that no longer exists would let a future one slip through.

    Args:
        task: An exempt task.
    """
    assert any(t == task for _, t, _ in _CALLS), f"{task} is exempt but no CI workflow calls it"

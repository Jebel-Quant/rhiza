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

# The release workflows run `dist-check` with --strict, gated on there being something to
# build, which contradicts its exemption below. Their own tests cover those calls.
_NOT_SCANNED = "rhiza_release.yml"

# Tasks invoked without --strict, and why.
_EXEMPT = {
    # A query, not a gate: it reports the language layer and measures nothing.
    "print": "answers a question; there is no skip to promote",
    # An application, or this repository, has no [build-system] and builds nothing. The
    # release runs it with --strict, gated on there being something to build.
    "dist-check": "an unpackaged project legitimately builds nothing",
    # --strict reaches the prerequisites, and `book` needs benchmark, stress, hypothesis-test
    # and paper, which most projects lack. Its own skip, no root mkdocs.yml, is refused by a
    # step before it, and `CI gate` runs `test` strictly.
    "book": "a project without benchmarks, stress tests or a paper still has a book",
    # Its other skip, no built book, cannot follow a `book` step that passed.
    "book-nav": "mkdocs.yml may omit `nav`, and mkdocs then generates it (docs/guides/BOOK.md)",
    # The workflow ships in github-tests, the benchmarks folder in the opt-in `benchmarks`.
    "benchmark": "a project without a benchmarks folder has nothing to run",
}

# Everything after the pin up to the end of the shell word list: the task and its flags. The
# second form is the Makefile front door, which GitLab's book job calls and which cannot pass
# a flag on.
_INVOCATION = re.compile(r'(?:uvx "\$RHIZA_TASK"|^\s*(?:- )?make) ([a-z][a-z-]*)([^\n"]*)', re.MULTILINE)


def _invocations() -> list[tuple[str, str, str]]:
    """Return every rhiza-task call in the live GitHub and the bundled GitLab workflows.

    Discovered rather than listed: the hand-kept list left out the weekly, book and
    benchmark workflows, so nothing reported their missing ``--strict`` (#1990).

    Returns:
        ``(workflow, task, rest of the line)`` for each call.
    """
    found = []
    paths = [*_ROOT.glob(".github/workflows/*.yml"), *_ROOT.glob("bundles/*/.gitlab/workflows/*.yml")]
    for path in sorted(paths):
        if path.name == _NOT_SCANNED:
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        code = "\n".join(line for line in lines if not line.lstrip().startswith("#"))
        workflow = path.relative_to(_ROOT).as_posix()
        found.extend((workflow, task, rest) for task, rest in _INVOCATION.findall(code))
    return found


_CALLS = _invocations()


def test_the_scan_finds_the_gates():
    """A scan that matched nothing would pass every assertion below."""
    tasks = {task for _, task, _ in _CALLS}
    assert {"test", "typecheck", "deps", "fmt", "docs-coverage", "security", "license"} <= tasks
    expected = {
        ".github/workflows/rhiza_benchmark.yml",
        ".github/workflows/rhiza_book.yml",
        ".github/workflows/rhiza_ci.yml",
        ".github/workflows/rhiza_e2e.yml",
        ".github/workflows/rhiza_paper.yml",
        ".github/workflows/rhiza_weekly.yml",
        "bundles/gitlab-book/.gitlab/workflows/rhiza_book.yml",
        "bundles/gitlab-tests/.gitlab/workflows/rhiza_ci.yml",
        "bundles/gitlab/.gitlab/workflows/rhiza_paper.yml",
        "bundles/gitlab/.gitlab/workflows/rhiza_quality.yml",
        "bundles/gitlab/.gitlab/workflows/rhiza_weekly.yml",
    }
    missing = expected - {workflow for workflow, _, _ in _CALLS}
    assert not missing, f"no rhiza-task call found in {sorted(missing)}"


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

"""Keep the scripts inlined in workflows short enough to review (#2074).

A reusable workflow runs in the consumer's checkout, so its scripts cannot move to a file in
this repository, and no gate scoped by folder reads them: the CI planner had grown to 192
lines at complexity 53 before anything noticed (#2000). A script over the limit is split
into steps, or listed below with the reason it stays whole.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.workflow_docs import load_workflow

_ROOT = Path(__file__).resolve().parents[2]
_MAX_LINES = 40

# (workflow, job, step name) -> why the script stays in one piece.
_EXEMPT = {
    (".github/workflows/rhiza_ci.yml", "generate-matrix", "Plan CI profile"): (
        "one Python program of small functions; test_ci_planner_static.py holds it to the "
        "complexity ceiling and to mypy --strict"
    ),
    (
        ".github/workflows/rhiza_ci.yml",
        "lowest-deps",
        "Check the pytest floor required by the synced configuration",
    ): "one Python program, which test_pytest_floor_guard.py executes",
    (".github/workflows/rhiza_sync.yml", "sync", "Bump the ref, sync and stage template-owned files"): (
        "one sequence sharing its exit code, conflict flag and staged count; test_sync_workflow.py executes it"
    ),
}


def _script_lengths() -> dict[tuple[str, str, str], int]:
    """Return the line count of every ``run:`` script, live and bundle-shipped.

    Two scripts of one job that share a name, or have none, keep the longer count, so
    neither can hide behind the other.
    """
    lengths: dict[tuple[str, str, str], int] = {}
    for pattern in (".github/workflows/*.yml", "bundles/*/.github/workflows/*.yml"):
        for path in _ROOT.glob(pattern):
            for job_name, job in load_workflow(path)["jobs"].items():
                for step in job.get("steps") or ():
                    key = (path.relative_to(_ROOT).as_posix(), job_name, step.get("name", "<unnamed>"))
                    lengths[key] = max(lengths.get(key, 0), len(step.get("run", "").splitlines()))
    return lengths


_LENGTHS = _script_lengths()


def test_no_inline_script_exceeds_the_limit() -> None:
    """A longer script is split into steps, or exempted with a reason."""
    too_long = {key: count for key, count in _LENGTHS.items() if count > _MAX_LINES and key not in _EXEMPT}
    assert not too_long, f"scripts over {_MAX_LINES} lines: {too_long}"


@pytest.mark.parametrize("key", _EXEMPT, ids=lambda key: key[2])
def test_every_exemption_is_still_needed(key: tuple[str, str, str]) -> None:
    """An entry whose script was renamed, removed or shortened would excuse the next one."""
    assert _EXEMPT[key].strip(), f"{key} gives no reason"
    assert _LENGTHS.get(key, 0) > _MAX_LINES, f"{key} is gone or within {_MAX_LINES} lines: drop its exemption"


def test_the_scan_reads_the_scripts() -> None:
    """Positive control: a scan that read nothing would find nothing too long."""
    assert _LENGTHS[(".github/workflows/rhiza_ci.yml", "generate-matrix", "Plan CI profile")] > 100
    assert any(name.startswith("bundles/") for name, _, _ in _LENGTHS)

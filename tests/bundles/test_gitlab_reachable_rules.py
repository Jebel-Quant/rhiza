"""A GitLab job's trigger works only if `.gitlab-ci.yml` includes its file then (#2058).

The weekly checks and Renovate had rules for a pipeline started by hand, but their files were
included on schedules only, so nobody could start them. The weekly file was also included for
merge requests, where none of its jobs ran.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

_BUNDLES = Path(__file__).resolve().parents[2] / "bundles"
_SOURCE = re.compile(r'\$CI_PIPELINE_SOURCE == "(\w+)"')
_INCLUDES = {
    include["local"]: include["rules"]
    for include in yaml.safe_load((_BUNDLES / "gitlab/.gitlab-ci.yml").read_text(encoding="utf-8"))["include"]
}


def _covers(rules: list[dict[str, Any]], source: str) -> bool:
    """Return whether a rule lets a pipeline started by *source* through.

    A rule on the branch covers a schedule or a manual start, which run on one. A merge
    request pipeline has no `$CI_COMMIT_BRANCH`, so only a rule naming it counts.
    """
    for rule in rules:
        condition = rule.get("if", "")
        on_branch = "$CI_COMMIT_BRANCH" in condition and source != "merge_request_event"
        if rule.get("when") != "never" and (not condition or source in _SOURCE.findall(condition) or on_branch):
            return True
    return False


def _jobs(path: str) -> dict[str, dict[str, Any]]:
    """Return the jobs of the bundle file synced to *path*."""
    (source,) = _BUNDLES.glob(f"*/{path}")
    content = yaml.safe_load(source.read_text(encoding="utf-8"))
    return {name: job for name, job in content.items() if isinstance(job, dict) and "script" in job}


def _sources(rules: list[dict[str, Any]]) -> set[str]:
    """Return the pipeline sources *rules* name."""
    return {source for rule in rules for source in _SOURCE.findall(rule.get("if", ""))}


_TRIGGERS = [
    (path, name, source)
    for path in _INCLUDES
    for name, job in _jobs(path).items()
    for source in sorted(_sources(job.get("rules", [])))
]


def test_the_scan_finds_the_manual_triggers():
    """A scan that found no trigger would pass the test below."""
    manual = {name for _, name, source in _TRIGGERS if source == "web"}
    assert manual == {"weekly:semgrep", "weekly:advisories", "renovate"}


def test_a_schedule_only_include_does_not_cover_a_manual_start():
    """The rules as they were before the fix."""
    rules = [{"if": '$CI_PIPELINE_SOURCE == "schedule"', "when": "always"}, {"when": "never"}]
    assert _covers(rules, "schedule")
    assert not _covers(rules, "web")


@pytest.mark.parametrize(("path", "job", "source"), _TRIGGERS)
def test_the_file_is_included_when_its_job_could_run(path, job, source):
    """Otherwise the job's rule is never evaluated."""
    assert _covers(_INCLUDES[path], source), f"{job} waits for a {source} pipeline, which never includes {path}"


@pytest.mark.parametrize("path", _INCLUDES)
def test_a_file_is_not_included_where_none_of_its_jobs_runs(path):
    """Such an include does nothing but suggest that something runs."""
    jobs = _jobs(path).values()
    idle = [s for s in _sources(_INCLUDES[path]) if not any(_covers(job.get("rules") or [{}], s) for job in jobs)]
    assert idle == []

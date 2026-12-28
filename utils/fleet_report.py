"""Report the state of every downstream repository that syncs from rhiza (#1849).

Rhiza's value is in its consumers, and until this report nothing showed their state. For
each consumer it answers four questions:

* which template ref it is on, and how many rhiza releases it is behind;
* whether a sync pull request (``chore: update rhiza to ...``) is open, and since when;
* whether the ``CI gate`` check is green on its default branch;
* which profiles and bundles it selects, counted across the whole fleet.

Consumers are **discovered by code search** for ``.rhiza/template.yml`` files naming
``jebel-quant/rhiza``, not by listing our own organisations: they live under many owners.
GitLab consumers and repositories the token cannot see are out of reach, and the report
says how many it found so a shrinking fleet is visible.

The report is **report-only**: a stale or red consumer is information, never a failure.
What does fail is the report measuring nothing: no consumers found, or an API error while
inspecting one. Every row is still printed first, so one bad repository does not hide the
rest.

It runs in ``.github/workflows/rhiza_fleet.yml``, which is mother-repo only and belongs to
no bundle. All GitHub access goes through the ``gh`` CLI, injected as a callable so the
tests run without a network.

Example:
    Write the Markdown report to stdout and the raw rows to ``fleet.json``::

        $ uv run python utils/fleet_report.py --json fleet.json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess  # nosec B404  # runs the gh CLI with fixed arguments
import sys
import time
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml  # type: ignore[import-untyped]

#: The template repository consumers point at.
TEMPLATE_REPO = "jebel-quant/rhiza"

#: Where a consumer declares and records its sync.
TEMPLATE_YML = ".rhiza/template.yml"
TEMPLATE_LOCK = ".rhiza/template.lock"

#: The code-search query that discovers consumers.
SEARCH_QUERY = f'"{TEMPLATE_REPO}" path:.rhiza filename:template.yml'

#: Title prefix of the pull requests ``/rhiza:update`` opens. Branch names have varied
#: (``rhiza/sync-v1.14.3``, ``rhiza_v1.14.3_20261201``); the title has not.
SYNC_PR_PREFIX = "chore: update rhiza to"

#: The aggregate check every rhiza CI workflow ends in. Consumers run it through a ``ci``
#: job, so their check run is named ``ci / CI gate``; the suffix matches both.
CI_GATE = "CI gate"

_VERSION = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")

#: Runs ``gh`` with the given arguments and returns its stdout.
Gh = Callable[[Sequence[str]], str]


class GhError(RuntimeError):
    """A ``gh`` call failed."""


class NotFoundError(GhError):
    """A ``gh api`` call answered HTTP 404."""


class RateLimitedError(GhError):
    """A ``gh api`` call was rate limited (HTTP 429, or 403 naming a rate limit).

    Attributes:
        retry_after: Seconds GitHub asked the caller to wait, when it said; else None.
    """

    def __init__(self, message: str, retry_after: float | None) -> None:
        """Record the message and the wait GitHub asked for."""
        super().__init__(message)
        self.retry_after = retry_after


_TRY_AGAIN = re.compile(r"try again in ([\d.]+)s")

#: The longest single wait honoured, and the total a run may spend waiting. The workflow
#: token's code-search quota is small and shared, so the very first search of a run can be
#: told to wait (#1851). GitHub has answered both one fixed 731s back-off, twice in a row
#: (#1871), and a string of short ones that a count of three retries ran out on: so the
#: limit is time, not attempts. A longer single wait than the cap fails at once.
MAX_WAIT = 900.0
BUDGET = 1800.0


def classify(message: str) -> GhError:
    """Return the error a failed ``gh`` call's stderr describes.

    Examples:
        >>> type(classify("gh: Not Found (HTTP 404)")).__name__
        'NotFoundError'
        >>> error = classify("gh: try again in 74.6s (HTTP 429)")
        >>> type(error).__name__, error.retry_after
        ('RateLimitedError', 74.6)
        >>> classify("gh: API rate limit exceeded (HTTP 403)").retry_after is None
        True
        >>> type(classify("gh: Bad credentials (HTTP 401)")).__name__
        'GhError'
    """
    if "HTTP 404" in message:
        return NotFoundError(message)
    if "HTTP 429" in message or ("HTTP 403" in message and "rate limit" in message.lower()):
        wait = _TRY_AGAIN.search(message)
        return RateLimitedError(message, float(wait.group(1)) if wait else None)
    return GhError(message)


def patient(gh: Gh, sleep: Callable[[float], None], budget: float = BUDGET, max_wait: float = MAX_WAIT) -> Gh:
    """Wrap *gh* so a rate-limited call waits as GitHub asks and tries again.

    Args:
        gh: The ``gh`` runner to wrap.
        sleep: Called with the seconds to wait; ``time.sleep`` in production.
        budget: Seconds of waiting the wrapper may spend, over all its calls together;
            a wait that would overspend it is raised instead.
        max_wait: The longest single wait honoured; a longer one is raised at once.

    Returns:
        A ``gh`` runner with the same contract.
    """
    left = [budget]

    def call(args: Sequence[str]) -> str:
        """Run one call, retrying while it is rate limited and the budget lasts."""
        while True:
            try:
                return gh(args)
            except RateLimitedError as error:
                wait = (60.0 if error.retry_after is None else error.retry_after) + 5
                if wait > max_wait + 5 or wait > left[0]:
                    raise
                left[0] -= wait
                print(f"rate limited; waiting {wait:.0f}s ({left[0]:.0f}s of waiting left)")
                sleep(wait)

    return call


def run_gh(args: Sequence[str]) -> str:  # pragma: no cover - the one real network seam
    """Run the ``gh`` CLI and return its stdout.

    Args:
        args: Arguments after ``gh``.

    Returns:
        The command's standard output.

    Raises:
        GhError: On failure, as :func:`classify` refines it.
    """
    gh = shutil.which("gh")
    if gh is None:
        message = "gh CLI not found on PATH"
        raise GhError(message)
    result = subprocess.run(  # noqa: S603  # nosec B603  # resolved gh path, fixed args, no shell
        [gh, *args], capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        message = f"gh {' '.join(args)}: {result.stderr.strip()}"
        raise classify(message)
    return result.stdout


def parse_version(ref: str | None) -> tuple[int, int, int] | None:
    """Return a release ref as a comparable tuple, or None when it is not a release.

    Args:
        ref: A tag such as ``v1.14.3``, or a branch or SHA.

    Returns:
        ``(major, minor, patch)``, or None.

    Examples:
        >>> parse_version("v1.14.3")
        (1, 14, 3)
        >>> parse_version("1.2.0")
        (1, 2, 0)
        >>> parse_version("main") is None
        True
        >>> parse_version(None) is None
        True
    """
    match = _VERSION.match(ref or "")
    if match is None:
        return None
    major, minor, patch = (int(part) for part in match.groups())
    return major, minor, patch


def releases_behind(ref: str | None, releases: Sequence[tuple[int, int, int]]) -> int | None:
    """Count the releases newer than *ref*.

    Args:
        ref: The consumer's synced ref.
        releases: Every rhiza release version.

    Returns:
        The number of releases newer than *ref*, or None when *ref* is not a release, so
        a consumer tracking a branch is not reported as up to date.

    Examples:
        >>> releases = [(1, 14, 3), (1, 14, 2), (1, 13, 0)]
        >>> releases_behind("v1.14.3", releases)
        0
        >>> releases_behind("v1.13.0", releases)
        2
        >>> releases_behind("main", releases) is None
        True
    """
    current = parse_version(ref)
    if current is None:
        return None
    return sum(1 for release in releases if release > current)


@dataclass
class Consumer:
    """What the report knows about one downstream repository.

    Attributes:
        repo: ``owner/name``.
        ref: The ref the last sync recorded in ``template.lock``, falling back to the one
            ``template.yml`` asks for when there is no lock yet.
        behind: Releases newer than ``ref``; None when ``ref`` is not a release.
        profiles: Profiles selected in ``template.yml``.
        templates: Bundles selected individually in ``template.yml``.
        sync_pr: ``#number`` of the open sync pull request, if any.
        sync_pr_opened: Its creation date (``YYYY-MM-DD``).
        ci: Conclusion of the ``CI gate`` check on the default branch, ``pending`` while it
            runs, or ``none`` when the branch has no such check.
        error: Why the consumer could not be inspected; empty on success.
    """

    repo: str
    ref: str | None = None
    behind: int | None = None
    profiles: list[str] = field(default_factory=list)
    templates: list[str] = field(default_factory=list)
    sync_pr: str = ""
    sync_pr_opened: str = ""
    ci: str = ""
    error: str = ""


def _json(gh: Gh, endpoint: str, *, paginate: bool = False, **params: str) -> Any:
    """Call ``gh api`` and decode the JSON answer.

    *params* travel as ``-f key=value``, which gh URL-encodes into the query string of a
    GET. With *paginate*, ``--slurp`` makes gh return every page as one JSON array of pages.
    """
    args = ["api", "-X", "GET", endpoint]
    for key, value in params.items():
        args += ["-f", f"{key}={value}"]
    if paginate:
        args += ["--paginate", "--slurp"]
    return json.loads(gh(args))


def _raw_file(gh: Gh, repo: str, path: str) -> str | None:
    """Return a file's text from *repo*'s default branch, or None when it is absent."""
    try:
        return gh(["api", f"repos/{repo}/contents/{path}", "-H", "Accept: application/vnd.github.raw"])
    except NotFoundError:
        return None


def discover(gh: Gh) -> list[str]:
    """Find the consumers: repositories whose ``.rhiza/template.yml`` names rhiza.

    Args:
        gh: The ``gh`` runner.

    Returns:
        Sorted, de-duplicated ``owner/name`` strings, rhiza itself excluded.

    Examples:
        >>> pages = [{"items": [
        ...     {"path": ".rhiza/template.yml", "repository": {"full_name": "b/two"}},
        ...     {"path": ".rhiza/template.yml", "repository": {"full_name": "a/one"}},
        ...     {"path": "docs/template.yml", "repository": {"full_name": "c/docs"}},
        ...     {"path": ".rhiza/template.yml", "repository": {"full_name": "Jebel-Quant/rhiza"}},
        ... ]}]
        >>> discover(lambda args: json.dumps(pages))
        ['a/one', 'b/two']
    """
    pages = _json(gh, "search/code", paginate=True, q=SEARCH_QUERY, per_page="100")
    found = {
        item["repository"]["full_name"]
        for page in pages
        for item in page.get("items", [])
        if item.get("path") == TEMPLATE_YML
    }
    return sorted(repo for repo in found if repo.lower() != TEMPLATE_REPO)


def releases(gh: Gh) -> list[tuple[int, int, int]]:
    """Return every rhiza release version, newest first.

    Args:
        gh: The ``gh`` runner.

    Returns:
        Versions parsed from rhiza's tags; tags that are not releases are dropped.

    Examples:
        >>> pages = [[{"name": "v1.2.0"}, {"name": "v1.10.0"}, {"name": "nightly"}]]
        >>> releases(lambda args: json.dumps(pages))
        [(1, 10, 0), (1, 2, 0)]
    """
    pages = _json(gh, f"repos/{TEMPLATE_REPO}/tags", paginate=True, per_page="100")
    versions = (parse_version(tag["name"]) for page in pages for tag in page)
    return sorted((v for v in versions if v is not None), reverse=True)


def _ci_state(runs: Sequence[dict[str, Any]]) -> str:
    """Return the state of the ``CI gate`` check among *runs*.

    Examples:
        >>> _ci_state([{"name": "ci / CI gate", "status": "completed", "conclusion": "success"}])
        'success'
        >>> _ci_state([{"name": "CI gate", "status": "in_progress", "conclusion": None}])
        'pending'
        >>> _ci_state([{"name": "lint", "status": "completed", "conclusion": "failure"}])
        'none'
    """
    gates = [run for run in runs if str(run.get("name", "")).endswith(CI_GATE)]
    if not gates:
        return "none"
    gate = gates[0]
    if gate.get("status") != "completed":
        return "pending"
    return str(gate.get("conclusion"))


def _read_selection(gh: Gh, consumer: Consumer, known: Sequence[tuple[int, int, int]]) -> None:
    """Fill in a consumer's synced ref, its distance behind, and what it selects.

    Args:
        gh: The ``gh`` runner.
        consumer: The row to fill in; ``consumer.repo`` names the repository.
        known: Every rhiza release, for :func:`releases_behind`.
    """
    repo = consumer.repo
    declared = yaml.safe_load(_raw_file(gh, repo, TEMPLATE_YML) or "") or {}
    lock_text = _raw_file(gh, repo, TEMPLATE_LOCK)
    locked = yaml.safe_load(lock_text) if lock_text else {}
    consumer.ref = str(locked.get("ref") or declared.get("ref") or "") or None
    consumer.behind = releases_behind(consumer.ref, known)
    consumer.profiles = list(declared.get("profiles") or [])
    consumer.templates = list(declared.get("templates") or [])


def _read_sync_pr(gh: Gh, consumer: Consumer) -> None:
    """Record a consumer's oldest open sync pull request, if it has one.

    Args:
        gh: The ``gh`` runner.
        consumer: The row to fill in; ``consumer.repo`` names the repository.
    """
    pages = _json(gh, f"repos/{consumer.repo}/pulls", paginate=True, state="open", per_page="100")
    sync = [pr for page in pages for pr in page if str(pr.get("title", "")).startswith(SYNC_PR_PREFIX)]
    if sync:
        oldest = min(sync, key=lambda pr: str(pr["created_at"]))
        consumer.sync_pr = f"#{oldest['number']}"
        consumer.sync_pr_opened = str(oldest["created_at"])[:10]


def inspect(gh: Gh, repo: str, known: Sequence[tuple[int, int, int]]) -> Consumer:
    """Collect one consumer's state.

    Args:
        gh: The ``gh`` runner.
        repo: ``owner/name``.
        known: Every rhiza release, for :func:`releases_behind`.

    Returns:
        The consumer's row. An API failure is recorded in :attr:`Consumer.error` rather
        than raised, so one bad repository does not hide the rest of the report.
    """
    consumer = Consumer(repo)
    try:
        _read_selection(gh, consumer, known)
        _read_sync_pr(gh, consumer)
        branch = _json(gh, f"repos/{repo}")["default_branch"]
        pages = _json(gh, f"repos/{repo}/commits/{branch}/check-runs", paginate=True, per_page="100")
        consumer.ci = _ci_state([run for page in pages for run in page["check_runs"]])
    except (GhError, yaml.YAMLError, KeyError, TypeError, AttributeError, ValueError) as exc:
        consumer.error = f"{type(exc).__name__}: {exc}"
    return consumer


def bundle_usage(consumers: Sequence[Consumer]) -> Counter[str]:
    """Count how many consumers select each profile and bundle.

    Examples:
        >>> rows = [Consumer("a/a", profiles=["github-project"], templates=["legal"]),
        ...         Consumer("b/b", profiles=["github-project"])]
        >>> sorted(bundle_usage(rows).items())
        [('github-project', 2), ('legal', 1)]
    """
    return Counter(name for c in consumers for name in {*c.profiles, *c.templates})


def _row(c: Consumer) -> str:
    """Render one consumer as a row of the report's table.

    Args:
        c: The consumer.

    Returns:
        The Markdown table row.
    """
    if c.error:
        return f"| {c.repo} | error | | | | {c.error} |"
    behind = "?" if c.behind is None else str(c.behind)
    sync = f"{c.sync_pr} (since {c.sync_pr_opened})" if c.sync_pr else ""
    selected = ", ".join([*c.profiles, *c.templates])
    return f"| {c.repo} | {c.ref or 'unpinned'} | {behind} | {sync} | {c.ci} | {selected} |"


def render(consumers: Sequence[Consumer], latest: tuple[int, int, int] | None, today: str) -> str:
    """Render the report as Markdown.

    Args:
        consumers: One row per consumer.
        latest: The newest rhiza release, or None when there is none.
        today: The report date, ``YYYY-MM-DD``.

    Returns:
        The Markdown report.
    """
    newest = "v{}.{}.{}".format(*latest) if latest else "none"
    current = sum(1 for c in consumers if c.behind == 0)
    lines = [
        f"# Rhiza fleet report ({today})",
        "",
        f"{len(consumers)} consumers found; latest release {newest}; {current} on it.",
        "",
        "| repository | ref | behind | open sync PR | CI gate | profiles / bundles |",
        "| --- | --- | ---: | --- | --- | --- |",
    ]
    lines += [_row(c) for c in sorted(consumers, key=lambda c: (c.behind is None, -(c.behind or 0), c.repo.lower()))]
    lines += ["", "## Bundle usage", "", "| profile / bundle | consumers |", "| --- | ---: |"]
    lines += [
        f"| {name} | {count} |"
        for name, count in sorted(bundle_usage(consumers).items(), key=lambda kv: (-kv[1], kv[0]))
    ]
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None, gh: Gh = run_gh, sleep: Callable[[float], None] = time.sleep) -> int:
    """Build the report, print it, and append it to the job summary when there is one.

    Args:
        argv: Command-line arguments; ``--json PATH`` also writes the raw rows.
        gh: The ``gh`` runner.
        sleep: How to wait out a rate limit; see :func:`patient`.

    Returns:
        0 when every consumer was inspected; 1 when none was found or any inspection
        failed. A stale or red consumer never fails the report.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", type=Path, help="also write the rows as JSON to this path")
    args = parser.parse_args(argv)

    gh = patient(gh, sleep)
    repos = discover(gh)
    if not repos:
        print(f"::error::code search found no consumers for {SEARCH_QUERY!r}; the report would measure nothing")
        return 1
    known = releases(gh)
    consumers = [inspect(gh, repo, known) for repo in repos]

    report = render(consumers, known[0] if known else None, datetime.now(UTC).date().isoformat())
    print(report)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write(report)
    if args.json:
        args.json.write_text(json.dumps([asdict(c) for c in consumers], indent=2) + "\n", encoding="utf-8")

    failed = [c.repo for c in consumers if c.error]
    if failed:
        print(f"::error::could not inspect {len(failed)} consumer(s): {', '.join(failed)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

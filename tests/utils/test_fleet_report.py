"""Tests for ``utils/fleet_report.py``, the downstream fleet report (#1849).

Every test runs the module against a fake ``gh`` that answers from a dictionary of API
endpoints, so nothing touches the network. The property guarded hardest is the one this
repository has been burnt by most: the report must not pass by measuring nothing, so no
consumers found and an API error both fail, while a stale or red consumer never does.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def fleet() -> ModuleType:
    """Load ``utils/fleet_report.py`` as an importable module."""
    spec = importlib.util.spec_from_file_location("fleet_report", _ROOT / "utils" / "fleet_report.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_TEMPLATE_YML = """\
repository: jebel-quant/rhiza
ref: "v1.14.3"
profiles:
  - github-project
templates:
  - github-paper
"""

_LOCK = "repo: jebel-quant/rhiza\nref: v1.14.2\nfiles: []\n"


def _consumer_api(repo: str, *, lock: str | None = _LOCK, pulls: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Return the endpoints one healthy consumer answers."""
    api: dict[str, Any] = {
        f"repos/{repo}/contents/.rhiza/template.yml": _TEMPLATE_YML,
        f"repos/{repo}/pulls": [pulls or []],
        f"repos/{repo}": {"default_branch": "main"},
        f"repos/{repo}/commits/main/check-runs": [
            {"check_runs": [{"name": "ci / CI gate", "status": "completed", "conclusion": "success"}]}
        ],
    }
    if lock is not None:
        api[f"repos/{repo}/contents/.rhiza/template.lock"] = lock
    return api


def _fake_gh(fleet: ModuleType, api: dict[str, Any]):  # type: ignore[no-untyped-def]
    """Return a ``gh`` runner answering from *api*, keyed by endpoint.

    A string value is returned as is (a raw file); anything else is JSON-encoded. An
    endpoint not in *api* answers 404, and an :class:`Exception` value is raised.
    """

    def gh(args: Sequence[str]) -> str:
        """Answer one ``gh api`` call."""
        endpoint = next(arg for arg in args[1:] if not arg.startswith("-") and arg != "GET")
        if endpoint not in api:
            raise fleet.NotFoundError(endpoint)
        answer = api[endpoint]
        if isinstance(answer, Exception):
            raise answer
        return answer if isinstance(answer, str) else json.dumps(answer)

    return gh


def _fleet_api(fleet: ModuleType, repos: list[str], **extra: Any) -> dict[str, Any]:
    """Return a full API: search finding *repos*, rhiza's tags, and each consumer."""
    api: dict[str, Any] = {
        "search/code": [{"items": [{"path": ".rhiza/template.yml", "repository": {"full_name": r}} for r in repos]}],
        "repos/jebel-quant/rhiza/tags": [[{"name": "v1.14.3"}, {"name": "v1.14.2"}, {"name": "v1.13.0"}]],
    }
    for repo in repos:
        api.update(_consumer_api(repo))
    api.update(extra)
    return api


class TestInspect:
    """One consumer's row."""

    def test_the_lock_ref_wins_over_the_declared_one(self, fleet: ModuleType) -> None:
        """The lock records what was synced; template.yml only what is asked for."""
        gh = _fake_gh(fleet, _consumer_api("a/one"))
        row = fleet.inspect(gh, "a/one", [(1, 14, 3), (1, 14, 2)])
        assert row.error == ""
        assert row.ref == "v1.14.2"
        assert row.behind == 1
        assert row.profiles == ["github-project"]
        assert row.templates == ["github-paper"]
        assert row.ci == "success"

    def test_without_a_lock_the_declared_ref_is_used(self, fleet: ModuleType) -> None:
        """A consumer that has not synced yet still reports the ref it asks for."""
        gh = _fake_gh(fleet, _consumer_api("a/one", lock=None))
        row = fleet.inspect(gh, "a/one", [(1, 14, 3)])
        assert row.ref == "v1.14.3"
        assert row.behind == 0

    def test_the_oldest_open_sync_pr_is_reported(self, fleet: ModuleType) -> None:
        """Only pull requests titled like /rhiza:update's count, and the oldest is the stuck one."""
        pulls = [
            {"number": 9, "title": "chore: update rhiza to v1.14.3", "created_at": "2026-12-01T10:00:00Z"},
            {"number": 7, "title": "chore: update rhiza to v1.14.2", "created_at": "2026-11-20T10:00:00Z"},
            {"number": 8, "title": "fix: something else", "created_at": "2026-11-01T10:00:00Z"},
        ]
        gh = _fake_gh(fleet, _consumer_api("a/one", pulls=pulls))
        row = fleet.inspect(gh, "a/one", [])
        assert (row.sync_pr, row.sync_pr_opened) == ("#7", "2026-11-20")

    def test_a_ci_gate_beyond_the_first_page_is_found(self, fleet: ModuleType) -> None:
        """A commit with over 100 check runs must not read as having no gate (#2005)."""
        api = _consumer_api("a/one")
        lint = {"name": "lint", "status": "completed", "conclusion": "success"}
        gate = {"name": "ci / CI gate", "status": "completed", "conclusion": "failure"}
        api["repos/a/one/commits/main/check-runs"] = [{"check_runs": [lint] * 100}, {"check_runs": [gate]}]
        answer = _fake_gh(fleet, api)
        calls: list[Sequence[str]] = []

        def gh(args: Sequence[str]) -> str:
            """Answer from *api*, recording the arguments."""
            calls.append(args)
            return answer(args)

        assert fleet.inspect(gh, "a/one", []).ci == "failure"
        request = next(args for args in calls if "repos/a/one/commits/main/check-runs" in args)
        assert "--paginate" in request

    def test_an_api_error_is_recorded_not_raised(self, fleet: ModuleType) -> None:
        """One unreachable consumer must not hide the rest of the report."""
        api = _consumer_api("a/one")
        api["repos/a/one"] = fleet.GhError("gh api repos/a/one: HTTP 500")
        row = fleet.inspect(_fake_gh(fleet, api), "a/one", [])
        assert "HTTP 500" in row.error


class TestCiState:
    """The CI gate column."""

    def test_no_gate_check_reads_none(self, fleet: ModuleType) -> None:
        """A branch without a CI gate check is reported, not guessed at."""
        assert fleet._ci_state([]) == "none"

    def test_a_failed_gate_is_reported_verbatim(self, fleet: ModuleType) -> None:
        """The conclusion is passed through, whatever it is."""
        runs = [{"name": "CI gate", "status": "completed", "conclusion": "failure"}]
        assert fleet._ci_state(runs) == "failure"


def _first_cells(report: str, repos: set[str]) -> list[str]:
    """Return, in order, the first table cell of every report line that names one of ``repos``."""
    cells = (line.split("|")[1].strip() for line in report.splitlines() if "|" in line)
    return [cell for cell in cells if cell in repos]


class TestRender:
    """The Markdown report."""

    @pytest.fixture
    def rows(self, fleet: ModuleType) -> list:
        """One current, one stale, one unpinned and one errored consumer."""
        return [
            fleet.Consumer("a/current", ref="v1.14.3", behind=0, profiles=["github-project"], ci="success"),
            fleet.Consumer("b/stale", ref="v1.10.0", behind=5, ci="failure", sync_pr="#3", sync_pr_opened="2026-11-01"),
            fleet.Consumer("c/legacy"),
            fleet.Consumer("d/broken", error="GhError: HTTP 500"),
        ]

    def test_rows_sort_most_behind_first(self, fleet: ModuleType, rows: list) -> None:
        """The consumers that need attention come first."""
        report = fleet.render(rows, (1, 14, 3), "2026-12-02")
        assert _first_cells(report, {row.repo for row in rows}) == ["b/stale", "a/current", "c/legacy", "d/broken"]

    def test_summary_sync_pr_unpinned_errors_and_profiles_show(self, fleet: ModuleType, rows: list) -> None:
        """Every column a maintainer acts on reaches the report."""
        report = fleet.render(rows, (1, 14, 3), "2026-12-02")
        assert "4 consumers found; latest release v1.14.3; 1 on it." in report
        assert "| #3 (since 2026-11-01) |" in report
        assert "| c/legacy | unpinned | ? |" in report
        assert "| d/broken | error |" in report
        assert "| github-project | 1 |" in report

    def test_no_release_reads_none(self, fleet: ModuleType) -> None:
        """A template repository with no release tags still renders."""
        assert "latest release none" in fleet.render([], None, "2026-12-02")


class TestMain:
    """Exit status: report-only, but never green having measured nothing."""

    def test_a_healthy_fleet_passes_and_writes_summary_and_json(
        self, fleet: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Both consumers land in the job summary and the JSON rows."""
        summary = tmp_path / "summary.md"
        monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
        out = tmp_path / "fleet.json"
        gh = _fake_gh(fleet, _fleet_api(fleet, ["a/one", "b/two"]))
        assert fleet.main(["--json", str(out)], gh=gh) == 0
        assert "| a/one |" in summary.read_text(encoding="utf-8")
        assert [row["repo"] for row in json.loads(out.read_text(encoding="utf-8"))] == ["a/one", "b/two"]

    def test_a_stale_and_red_consumer_does_not_fail(self, fleet: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
        """Report-only: being behind or red is information, not a failure."""
        monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
        api = _fleet_api(fleet, ["a/one"])
        api["repos/a/one/commits/main/check-runs"] = [
            {"check_runs": [{"name": "ci / CI gate", "status": "completed", "conclusion": "failure"}]}
        ]
        assert fleet.main([], gh=_fake_gh(fleet, api)) == 0

    def test_no_consumers_found_fails(self, fleet: ModuleType, capsys: pytest.CaptureFixture[str]) -> None:
        """An empty search is the report measuring nothing."""
        assert fleet.main([], gh=_fake_gh(fleet, _fleet_api(fleet, []))) == 1
        assert "::error::" in capsys.readouterr().out

    def test_an_inspection_error_fails_after_printing_every_row(
        self, fleet: ModuleType, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The healthy consumer is still reported before the job goes red."""
        monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
        api = _fleet_api(fleet, ["a/one", "b/two"])
        api["repos/b/two"] = fleet.GhError("HTTP 502")
        assert fleet.main([], gh=_fake_gh(fleet, api)) == 1
        out = capsys.readouterr().out
        assert "| a/one |" in out
        assert "could not inspect 1 consumer(s): b/two" in out


class TestWorkflow:
    """The workflow that runs the report is the mother repo's alone."""

    _WORKFLOW = _ROOT / ".github" / "workflows" / "rhiza_fleet.yml"

    def test_no_bundle_ships_it(self) -> None:
        """Consumers must never receive the fleet report."""
        assert self._WORKFLOW.exists()
        assert not list((_ROOT / "bundles").rglob("rhiza_fleet.yml"))

    def test_it_runs_the_module_and_only_here(self) -> None:
        """The job is guarded to this repository and invokes this module."""
        import yaml

        jobs = yaml.safe_load(self._WORKFLOW.read_text(encoding="utf-8"))["jobs"]
        assert list(jobs) == ["fleet"]
        job = jobs["fleet"]
        assert job["if"] == "github.repository == 'jebel-quant/rhiza'"
        assert "continue-on-error" not in job
        runs = " ".join(step.get("run", "") for step in job["steps"])
        assert "utils/fleet_report.py" in runs


class TestRateLimit:
    """A rate-limited call waits as GitHub asks; it never turns into a silent pass (#1851)."""

    @staticmethod
    def _flaky(fleet: ModuleType, failures: int, retry_after: float | None = 30.0):  # type: ignore[no-untyped-def]
        """Return a ``gh`` that is rate limited *failures* times, then answers, and its call log."""
        calls: list[Sequence[str]] = []

        def gh(args: Sequence[str]) -> str:
            """Fail with a rate limit until *failures* calls have been made."""
            calls.append(args)
            if len(calls) <= failures:
                message = "HTTP 429"
                raise fleet.RateLimitedError(message, retry_after)
            return "ok"

        return gh, calls

    def test_waits_what_github_asks_and_retries(self, fleet: ModuleType) -> None:
        """The wait is GitHub's hint plus a margin, once per failure."""
        gh, calls = self._flaky(fleet, failures=2)
        waits: list[float] = []
        assert fleet.patient(gh, waits.append)(["api", "search/code"]) == "ok"
        assert len(calls) == 3
        assert waits == [35.0, 35.0]

    def test_a_missing_hint_waits_a_minute(self, fleet: ModuleType) -> None:
        """A 403 rate limit gives no hint; a minute is waited instead."""
        gh, _ = self._flaky(fleet, failures=1, retry_after=None)
        waits: list[float] = []
        fleet.patient(gh, waits.append)(["api"])
        assert waits == [65.0]

    def test_gives_up_when_the_budget_is_spent(self, fleet: ModuleType) -> None:
        """A limit that never lifts fails the run rather than looping."""
        gh, calls = self._flaky(fleet, failures=99)
        with pytest.raises(fleet.RateLimitedError):
            fleet.patient(gh, lambda _: None, budget=100.0)(["api"])
        assert len(calls) == 3  # two 35s waits fit in 100s; a third would not

    def test_many_short_waits_are_not_cut_off_by_a_count(self, fleet: ModuleType) -> None:
        """#1871: four short back-offs in a row exhausted three retries; time is the limit now."""
        gh, calls = self._flaky(fleet, failures=6, retry_after=10.0)
        assert fleet.patient(gh, lambda _: None)(["api"]) == "ok"
        assert len(calls) == 7

    def test_the_budget_is_shared_by_every_call(self, fleet: ModuleType) -> None:
        """The job timeout bounds the run, not one call, so neither may the budget."""
        calls: list[Sequence[str]] = []

        def gh(args: Sequence[str]) -> str:
            """Rate limit the first attempt of every call."""
            calls.append(args)
            if len(calls) % 2:
                message = "HTTP 429"
                raise fleet.RateLimitedError(message, 30.0)
            return "ok"

        wrapped = fleet.patient(gh, lambda _: None, budget=50.0)
        assert wrapped(["api", "first"]) == "ok"  # one 35s wait; 15s left
        with pytest.raises(fleet.RateLimitedError):
            wrapped(["api", "second"])

    def test_one_long_wait_that_fits_the_budget_is_honoured(self, fleet: ModuleType) -> None:
        """#2030: GitHub asked for 1027s, which a cap on each wait refused with time to spare."""
        gh, calls = self._flaky(fleet, failures=1, retry_after=1027.0)
        waits: list[float] = []
        assert fleet.patient(gh, waits.append)(["api"]) == "ok"
        assert waits == [1032.0]
        assert len(calls) == 2

    def test_a_wait_longer_than_the_budget_fails_at_once(self, fleet: ModuleType) -> None:
        """An hour-long reset would outlive the job's timeout; fail now and say why."""
        gh, calls = self._flaky(fleet, failures=1, retry_after=3600.0)
        with pytest.raises(fleet.RateLimitedError):
            fleet.patient(gh, lambda _: None)(["api"])
        assert len(calls) == 1

    def test_main_retries_a_rate_limited_search(
        self, fleet: ModuleType, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """The #1851 failure: the first search of the run is rate limited, the retry succeeds."""
        monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
        answer = _fake_gh(fleet, _fleet_api(fleet, ["a/one"]))
        limited = {"done": False}

        def gh(args: Sequence[str]) -> str:
            """Rate limit the first search call only."""
            if "search/code" in args and not limited["done"]:
                limited["done"] = True
                message = "try again in 74.6s (HTTP 429)"
                raise fleet.RateLimitedError(message, 74.6)
            return answer(args)

        waits: list[float] = []
        assert fleet.main([], gh=gh, sleep=waits.append) == 0
        assert waits == [pytest.approx(79.6)]
        assert "| a/one |" in capsys.readouterr().out

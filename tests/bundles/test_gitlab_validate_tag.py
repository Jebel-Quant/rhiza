"""GitLab's release tag guard runs, and its checks hold (#1864).

Until #1864 the guard was a job named ``.release_validate_tag``. A leading dot makes a
GitLab job a hidden template that never runs, and ``release:build`` needed it with
``optional: true``, so every GitLab release went out with none of these checks:

- the release does not already exist (asked of the Releases API);
- the tag is newer than every released version (#1126);
- the tag is on a commit some branch contains (#1454).

The API check had a second fault of its own: it sent the job token as ``PRIVATE-TOKEN``,
which the Releases API reads as a personal access token and answers with 404 -- the very
answer the check took to mean "no such release". ``release:draft`` and
``release:finalize`` sent it the same way, without ``--fail``, so they went green having
created nothing.

The guard's shell runs here for real, against throwaway repositories, with a fake
``curl`` answering whichever status a test names. Its messages are asserted, not just its
exit code, because they are what an operator reads.
"""

from __future__ import annotations

import os
import shutil
import subprocess  # nosec B404 - building throwaway git repos for the guard to inspect
import sys
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]
_RELEASE = _ROOT / "bundles/gitlab/.gitlab/workflows/rhiza_release.yml"
_GIT = shutil.which("git") or "/usr/bin/git"
_BASH = shutil.which("bash") or "/bin/bash"
_IDENTITY = {
    "GIT_AUTHOR_NAME": "rhiza-test",
    "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "rhiza-test",
    "GIT_COMMITTER_EMAIL": "test@example.com",
}

# Logs its headers and prints $FAKE_STATUS where curl's `-w "%{http_code}"` would.
_FAKE_CURL = """#!/bin/sh
for arg in "$@"; do echo "$arg" >> "$FAKE_LOG"; done
printf '%s' "$FAKE_STATUS"
"""


def _jobs() -> dict:
    """Parse the GitLab release pipeline.

    Returns:
        Its top-level keys: jobs and settings.
    """
    return yaml.safe_load(_RELEASE.read_text(encoding="utf-8"))


def _git(cwd: Path, *args: str) -> str:
    """Run git with a fixed identity.

    Args:
        cwd: Where to run it.
        *args: git's arguments.

    Returns:
        Its standard output.
    """
    return subprocess.run(  # nosec B603 - fixed git subcommands in temp repos
        [_GIT, "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args],
        cwd=cwd,
        env={**os.environ, **_IDENTITY},
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def _commit(repo: Path, message: str) -> None:
    """Make an empty commit.

    Args:
        repo: The repository.
        message: Its subject.
    """
    _git(repo, "commit", "--allow-empty", "-q", "-m", message)


@pytest.fixture
def origin(tmp_path: Path) -> Path:
    """A project with v1.0.0 and v1.1.0 released on main.

    Args:
        tmp_path: pytest's temporary directory.

    Returns:
        The origin repository.
    """
    repo = tmp_path / "origin"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    for version in ("1.0.0", "1.1.0"):
        _commit(repo, f"release {version}")
        _git(repo, "tag", f"v{version}")
    return repo


def _validate(tmp_path: Path, origin: Path, tag: str, status: str = "404") -> subprocess.CompletedProcess[str]:
    """Clone *origin* as GitLab would and run the guard's script for *tag*.

    Args:
        tmp_path: pytest's temporary directory.
        origin: The repository to clone.
        tag: CI_COMMIT_TAG; must exist in *origin*.
        status: What the fake Releases API answers.

    Returns:
        The completed process, with ``curl_args``: every argument curl was given.
    """
    checkout = tmp_path / "checkout"
    _git(tmp_path, "clone", "-q", str(origin), str(checkout))
    _git(checkout, "checkout", "-q", tag)
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    (fake_bin / "curl").write_text(_FAKE_CURL)
    (fake_bin / "curl").chmod(0o755)
    # The job's alpine image has python3 with packaging; this interpreter has both. A
    # wrapper, not a symlink: a symlinked venv interpreter no longer finds its venv.
    (fake_bin / "python3").write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
    (fake_bin / "python3").chmod(0o755)
    log = tmp_path / "curl.log"
    # Every entry but the first, which installs the image's packages, joined as GitLab does.
    script = "\n".join(_jobs()["release:validate-tag"]["script"][1:])
    # GitLab runs a job's script with errexit and pipefail; without them a crashed check
    # would fall through to the next line, which no pipeline does.
    result = subprocess.run(  # nosec B603 - bash running the checked-in job script
        [_BASH, "-eo", "pipefail", "-c", script],
        cwd=checkout,
        env={
            **os.environ,
            **_IDENTITY,
            "PATH": f"{fake_bin}{os.pathsep}{os.environ['PATH']}",
            "CI_COMMIT_TAG": tag,
            "CI_DEFAULT_BRANCH": "main",
            "CI_API_V4_URL": "https://gitlab.example/api/v4",
            "CI_PROJECT_ID": "42",
            "CI_JOB_TOKEN": "job-token",
            "FAKE_STATUS": status,
            "FAKE_LOG": str(log),
        },
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    result.curl_args = log.read_text().splitlines() if log.exists() else []  # type: ignore[attr-defined]
    return result


class TestTheGuardRuns:
    """The wiring that makes the guard a job at all."""

    def test_no_gitlab_job_is_hidden_and_needed(self):
        """A dotted job never runs; needing one means depending on nothing (#1864)."""
        needed = {
            (need["job"] if isinstance(need, dict) else need)
            for job in _jobs().values()
            if isinstance(job, dict)
            for need in job.get("needs", [])
        }
        assert not {name for name in needed if name.startswith(".")}

    def test_the_build_needs_the_guard_unconditionally(self):
        """`optional: true` is what let the build run with the guard missing."""
        needs = _jobs()["release:build"]["needs"]
        assert {"job": "release:validate-tag"} in needs

    def test_no_dotenv_report_nothing_writes(self):
        """`release.env` was declared and never written."""
        assert "artifacts" not in _jobs()["release:validate-tag"]

    @pytest.mark.parametrize("job", ["release:validate-tag", "release:draft", "release:finalize"])
    def test_the_job_token_goes_in_job_token(self, job):
        """The Releases API answers 404 to a job token sent as PRIVATE-TOKEN."""
        script = "\n".join(_jobs()[job]["script"])
        assert '--header "JOB-TOKEN: $CI_JOB_TOKEN"' in script
        assert '--header "PRIVATE-TOKEN' not in script

    @pytest.mark.parametrize("job", ["release:draft", "release:finalize"])
    def test_a_failed_api_call_fails_the_job(self, job):
        """Without --fail, curl exits 0 on a 404 and the job reports a release it never made."""
        assert "--fail-with-body" in "\n".join(_jobs()[job]["script"])


class TestTheGuard:
    """The guard's own shell, against real repositories."""

    def test_a_new_tag_on_main_passes(self, tmp_path, origin):
        """The ordinary release."""
        _commit(origin, "release 1.2.0")
        _git(origin, "tag", "v1.2.0")
        result = _validate(tmp_path, origin, "v1.2.0")
        assert result.returncode == 0, result.stdout + result.stderr
        assert "Tag validation passed" in result.stdout
        assert "JOB-TOKEN: job-token" in result.curl_args

    def test_an_existing_release_is_refused(self, tmp_path, origin):
        """The API says the release exists."""
        _commit(origin, "release 1.2.0")
        _git(origin, "tag", "v1.2.0")
        result = _validate(tmp_path, origin, "v1.2.0", status="200")
        assert result.returncode == 1
        assert "already exists" in result.stdout

    @pytest.mark.parametrize("status", ["401", "500", "000"])
    def test_an_api_answer_that_means_nothing_stops_the_release(self, tmp_path, origin, status):
        """The bug: a 404 for bad auth read as "no such release". Only 200 and 404 count."""
        _commit(origin, "release 1.2.0")
        _git(origin, "tag", "v1.2.0")
        result = _validate(tmp_path, origin, "v1.2.0", status=status)
        assert result.returncode == 1
        assert f"answered '{status}'" in result.stdout

    def test_a_tag_not_newer_than_the_latest_is_refused(self, tmp_path, origin):
        """#1126: a stale branch tagging an older version."""
        _commit(origin, "release 1.0.5")
        _git(origin, "tag", "v1.0.5")
        result = _validate(tmp_path, origin, "v1.0.5")
        assert result.returncode == 1
        assert "not newer than the latest released version v1.1.0" in result.stdout

    def test_a_tag_no_branch_contains_is_refused(self, tmp_path, origin):
        """#1454: the pre-squash commit of a squash-merged release branch."""
        _git(origin, "checkout", "-q", "-b", "release-branch")
        _commit(origin, "release 1.2.0")
        _git(origin, "tag", "v1.2.0")
        _git(origin, "checkout", "-q", "main")
        _git(origin, "branch", "-q", "-D", "release-branch")
        result = _validate(tmp_path, origin, "v1.2.0")
        assert result.returncode == 1
        assert "which no branch contains" in result.stdout

"""The GitLab Claude review job fetches the branch it reviews against and posts its review.

Fetching (#2014):

The job ran ``git fetch --depth=0``, which git rejects, so it stopped before the review.
``allow_failure: true`` kept the pipeline green. The job's own fetch command runs here against
a real repository, set up the way a merge request job finds it: only the merge request's
branch has been fetched.

Posting (#2031): the job fell back to ``CI_JOB_TOKEN``, which GitLab lets read notes but not
create them. The posting step runs here with a stand-in for ``curl``.
"""

from __future__ import annotations

import os
import shutil
import subprocess  # nosec B404 - runs the shipped job's git command in a temporary repository
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]
_WORKFLOW = _ROOT / "bundles/gitlab-quality-review/.gitlab/workflows/rhiza_quality_review.yml"
_BASH = shutil.which("bash")
_GIT = shutil.which("git") or "/usr/bin/git"

pytestmark = pytest.mark.skipif(_BASH is None, reason="bash not available")


def _git(folder: Path, *args: str) -> str:
    """Run git in *folder* and return its output.

    Args:
        folder: The repository.
        *args: git's arguments.

    Returns:
        Its standard output, stripped.
    """
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    return subprocess.check_output([_GIT, *identity, *args], cwd=folder, text=True).strip()  # nosec B603


def _commit(folder: Path, name: str) -> None:
    """Commit one new file.

    Args:
        folder: The repository.
        name: The file to add.
    """
    (folder / name).write_text(name, encoding="utf-8")
    _git(folder, "add", name)
    _git(folder, "commit", "-qm", f"add {name}")


@pytest.fixture
def job_checkout(tmp_path: Path) -> Path:
    """Return a checkout holding only the merge request's branch.

    Args:
        tmp_path: pytest's temporary directory.

    Returns:
        The checkout, whose ``origin`` also has a newer ``main``.
    """
    origin, checkout = tmp_path / "origin", tmp_path / "checkout"
    origin.mkdir()
    checkout.mkdir()
    _git(origin, "init", "-q", "-b", "main")
    _commit(origin, "base")
    _git(origin, "checkout", "-q", "-b", "feature")
    _commit(origin, "feature")
    _git(origin, "checkout", "-q", "main")
    _commit(origin, "newer")
    _git(checkout, "init", "-q", "-b", "main")
    _git(checkout, "remote", "add", "origin", str(origin))
    _git(checkout, "fetch", "-q", "origin", "+refs/heads/feature:refs/remotes/origin/feature")
    _git(checkout, "checkout", "-q", "--detach", "origin/feature")
    return checkout


def test_the_job_fetches_the_target_branch_and_can_diff_against_it(job_checkout: Path) -> None:
    """The shipped fetch works, and the diff the review reads shows the merge request alone.

    Args:
        job_checkout: The checkout the command runs in.
    """
    script = yaml.safe_load(_WORKFLOW.read_text(encoding="utf-8"))["quality-review:claude"]["script"]
    (fetch,) = [line for line in script if line.startswith("git fetch")]
    result = subprocess.run(  # nosec B603
        [str(_BASH), "-c", fetch],
        cwd=job_checkout,
        env={**os.environ, "CI_MERGE_REQUEST_TARGET_BRANCH_NAME": "main"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert _git(job_checkout, "diff", "--name-only", "origin/main...HEAD") == "feature"


def _post(folder: Path, variables: dict[str, str]) -> tuple[str, list[str]]:
    """Run the job's posting step with a ``curl`` that records its arguments.

    Args:
        folder: Where the step runs.
        variables: CI/CD variables set beside the ones GitLab always provides. ``CURL_EXIT``
            is the stand-in's exit code.

    Returns:
        The step's output, and the arguments ``curl`` was called with.
    """
    curl, log = folder / "bin" / "curl", folder / "curl-args"
    curl.parent.mkdir()
    curl.write_text(f"#!/bin/sh\nprintf '%s\\n' \"$@\" > '{log}'\nexit ${{CURL_EXIT:-0}}\n", encoding="utf-8")
    curl.chmod(0o755)
    script = yaml.safe_load(_WORKFLOW.read_text(encoding="utf-8"))["quality-review:claude"]["script"]
    (step,) = [line for line in script if "/notes" in line]
    result = subprocess.run(  # nosec B603
        [str(_BASH), "-eo", "pipefail", "-c", step],
        cwd=folder,
        env={
            "PATH": f"{curl.parent}:/usr/bin:/bin",
            "CI_JOB_TOKEN": "job-token",
            "CI_API_V4_URL": "https://gitlab.example/api/v4",
            "CI_PROJECT_ID": "7",
            "CI_MERGE_REQUEST_IID": "3",
            **variables,
        },
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout, log.read_text(encoding="utf-8").splitlines() if log.exists() else []


def test_the_review_is_posted_with_the_configured_token(tmp_path: Path) -> None:
    """The access token goes in the header, and the note lands on this merge request."""
    output, arguments = _post(tmp_path, {"CLAUDE_REVIEW_GITLAB_TOKEN": "api-token"})
    assert "PRIVATE-TOKEN: api-token" in arguments
    assert arguments[-1] == "https://gitlab.example/api/v4/projects/7/merge_requests/3/notes"
    assert "Posted the review" in output


def test_a_refused_note_is_reported(tmp_path: Path) -> None:
    """A token GitLab refuses leaves a warning that names the scope it needs."""
    output, _ = _post(tmp_path, {"CLAUDE_REVIEW_GITLAB_TOKEN": "api-token", "CURL_EXIT": "22"})
    assert "WARNING: could not post" in output
    assert "'api' scope" in output


def test_without_the_token_nothing_is_posted_and_the_log_says_why(tmp_path: Path) -> None:
    """The job token is not tried, and the log names the variable to set."""
    output, arguments = _post(tmp_path, {})
    assert arguments == []
    assert "CLAUDE_REVIEW_GITLAB_TOKEN is not set" in output
    assert "'api' scope" in output

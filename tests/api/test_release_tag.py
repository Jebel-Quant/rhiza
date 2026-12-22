"""Merging a release pull request must tag it once, and nothing else may publish anything.

``rhiza_tag.yml`` creates the tag that ``/rhiza:release`` used to push after waiting for the
merge. A wrong tag is effectively permanent, so these tests run both halves for real: the
decision in ``release_tag.py`` against throwaway repositories, and the workflow's own shell
against a fake ``gh`` that records what it was asked to do.
"""

from __future__ import annotations

import importlib.util
import os
import runpy
import shutil
import subprocess  # nosec B404 - fixed argument vectors against throwaway repositories
import sys
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT = _ROOT / "bundles/github/.rhiza/scripts/release_tag.py"
_LIVE = _ROOT / ".github/workflows/rhiza_tag.yml"
_STUB = _ROOT / "bundles/github/.github/workflows/rhiza_tag.yml"
_RELEASES = [_ROOT / p / "workflows/rhiza_release.yml" for p in (".github", "bundles/github/.github")]
_GIT = shutil.which("git") or "/usr/bin/git"
_BASH = shutil.which("bash")

_SPEC = importlib.util.spec_from_file_location("release_tag", _SCRIPT)
assert _SPEC is not None
assert _SPEC.loader is not None
release_tag = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(release_tag)

_CHANGELOG = "# Changelog\n\n## [1.3.0] - 2026-12-22\n\n- x\n\n## [1.2.0] - 2026-12-01\n"


def _load(path: Path) -> dict:
    """Parse a workflow file."""
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _triggers(path: Path) -> dict:
    """Return a workflow's ``on:`` block; PyYAML reads the bare key as ``True``."""
    return _load(path)[True]


class TestDecision:
    """Which commits are releases that still need a tag."""

    @pytest.mark.parametrize("subject", ["chore: release v1.3.0", "chore: release v1.3.0 (#42)"])
    def test_a_merged_release_is_tagged(self, subject):
        """Rebase merges keep the title as is; squash merges append the PR number."""
        assert release_tag.pending_tag(subject, _CHANGELOG, ["v1.2.0"]) == "v1.3.0"

    def test_the_first_release_needs_no_earlier_tag(self):
        """A repository with no tags, or none that is a version, can release."""
        assert release_tag.pending_tag("chore: release v1.3.0", _CHANGELOG, ["nightly"]) == "v1.3.0"

    @pytest.mark.parametrize(
        "subject",
        [
            "docs: tidy the changelog (#41)",
            'Revert "chore: release v1.3.0 (#42)" (#43)',
            "chore: release v1.3.0 notes",
            "chore: release 1.3.0",
            "Merge pull request #42 from org/rhiza_release_v1.3.0",
        ],
    )
    def test_any_other_commit_is_ignored(self, subject):
        """A changelog edit must never publish a release."""
        assert release_tag.pending_tag(subject, _CHANGELOG, ["v1.2.0"]) is None

    def test_an_existing_tag_is_left_alone(self):
        """A tag pushed by hand has already started its release."""
        assert release_tag.pending_tag("chore: release v1.3.0", _CHANGELOG, ["v1.2.0", "v1.3.0"]) is None

    @pytest.mark.parametrize(
        ("subject", "changelog", "tags", "message"),
        [
            ("chore: release v1.4.0", _CHANGELOG, [], "newest version in CHANGELOG.md is 1.3.0"),
            ("chore: release v1.3.0", "", [], "newest version in CHANGELOG.md is none"),
            ("chore: release v1.3.0", _CHANGELOG, ["v1.10.0"], "not newer than the latest tag, v1.10.0"),
            ("chore: release v1.3.0-nonsense", _CHANGELOG, [], "not a valid version"),
        ],
    )
    def test_a_contradictory_release_is_refused(self, subject, changelog, tags, message):
        """A commit that claims to be a release must fail loudly, not be skipped."""
        with pytest.raises(release_tag.ReleaseTagError, match=message):
            release_tag.pending_tag(subject, changelog, tags)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A repository whose only commit is a release, entered as the current directory."""
    for key, value in {"AUTHOR": "t", "COMMITTER": "t"}.items():
        monkeypatch.setenv(f"GIT_{key}_NAME", value)
        monkeypatch.setenv(f"GIT_{key}_EMAIL", "t@example.com")
    work = tmp_path / "work"
    work.mkdir()
    (work / "CHANGELOG.md").write_text(_CHANGELOG, encoding="utf-8")
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "chore: release v1.3.0 (#42)"]):
        subprocess.run([_GIT, *args], cwd=work, check=True)  # nosec B603
    monkeypatch.chdir(work)
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "output"))
    return work


class TestCommandLine:
    """The script as the workflow runs it."""

    def test_it_reports_the_tag_and_then_nothing_once_tagged(self, repo, tmp_path):
        """A re-run after the tag exists must not start a second release."""
        assert release_tag.main() == 0
        assert (tmp_path / "output").read_text() == "tag=v1.3.0\n"
        subprocess.run([_GIT, "tag", "v1.3.0"], cwd=repo, check=True)  # nosec B603
        (tmp_path / "output").unlink()
        assert release_tag.main() == 0
        assert (tmp_path / "output").read_text() == "tag=\n"

    def test_a_missing_changelog_is_an_error(self, repo, tmp_path, capsys, monkeypatch):
        """The refusal reaches the log as an annotation, and no output is written."""
        (repo / "CHANGELOG.md").unlink()
        monkeypatch.setattr(sys, "argv", [str(_SCRIPT)])
        with pytest.raises(SystemExit, match="1"):
            runpy.run_path(str(_SCRIPT), run_name="__main__")
        assert "::error::" in capsys.readouterr().out
        assert not (tmp_path / "output").exists()


# Records each call; REFS_FAIL and DISPATCH_FAIL make those calls fail, and EXISTING is the
# commit an already existing tag points at.
_FAKE_GH = """#!/usr/bin/env bash
echo "$*" >> "$GH_LOG"
case "$*" in
  *git/tags*) echo objectsha ;;
  *git/refs*) [ -z "$REFS_FAIL" ] ;;
  *commits/v*) echo "$EXISTING" ;;
  "workflow run"*) [ -z "$DISPATCH_FAIL" ] ;;
  *) exit 99 ;;
esac
"""


@pytest.mark.skipif(_BASH is None or sys.platform == "win32", reason="the step runs on ubuntu-latest only")
class TestTagStep:
    """The step that creates the tag and starts the release."""

    @staticmethod
    def _run(tmp_path: Path, **env: str) -> tuple[subprocess.CompletedProcess[str], list[str]]:
        """Run the step's shell against the fake ``gh`` and return its result and calls."""
        fake = tmp_path / "gh"
        fake.write_text(_FAKE_GH, encoding="utf-8")
        fake.chmod(0o755)
        log = tmp_path / "log"
        step = next(s for s in _load(_LIVE)["jobs"]["tag"]["steps"] if "git/refs" in s.get("run", ""))
        assert step["if"] == "steps.release.outputs.tag != ''"
        base = {"GH_LOG": str(log), "GH_REPO": "o/r", "TAG": "v1.3.0", "SHA": "abc", "REFS_FAIL": "", "EXISTING": ""}
        path = f"{tmp_path}{os.pathsep}{os.environ['PATH']}"
        result = subprocess.run(  # nosec B603
            [_BASH or "bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", step["run"]],
            env={**os.environ, "DISPATCH_FAIL": "", **base, "PATH": path, **env},
            capture_output=True,
            text=True,
            check=False,
        )
        return result, log.read_text().splitlines()

    def test_it_tags_the_commit_and_starts_the_release_on_the_tag(self, tmp_path):
        """The tag is annotated, like every earlier one, and is the ref the release runs on."""
        result, calls = self._run(tmp_path)
        assert result.returncode == 0, result.stderr
        assert "object=abc" in calls[0]
        assert "ref=refs/tags/v1.3.0 -f sha=objectsha" in calls[1]
        assert calls[2:] == ["workflow run rhiza_release.yml --ref v1.3.0"]

    def test_losing_a_race_to_a_hand_pushed_tag_is_not_a_failure(self, tmp_path):
        """The push started the release already, so a second one must not be dispatched."""
        result, calls = self._run(tmp_path, REFS_FAIL="1", EXISTING="abc")
        assert result.returncode == 0, result.stdout
        assert not any(call.startswith("workflow run") for call in calls)

    def test_a_tag_on_another_commit_fails(self, tmp_path):
        """The name is taken by something else, so this release cannot go out under it."""
        result, calls = self._run(tmp_path, REFS_FAIL="1", EXISTING="other")
        assert result.returncode == 1
        assert "::error::" in result.stdout
        assert not any(call.startswith("workflow run") for call in calls)

    def test_a_failed_start_says_how_to_finish(self, tmp_path):
        """The tag exists by then, so re-running this workflow would do nothing."""
        result, _ = self._run(tmp_path, DISPATCH_FAIL="1")
        assert result.returncode == 1
        assert "Run the (RHIZA) RELEASE workflow on the tag v1.3.0" in result.stdout


class TestWiring:
    """The workflow, its stub and the release workflow agree."""

    def test_both_run_on_a_changelog_push_to_the_default_branch(self):
        """The stub decides when a consumer's releases happen."""
        expected = {"branches": ["main", "master"], "paths": ["CHANGELOG.md"]}
        assert _triggers(_LIVE)["push"] == _triggers(_STUB)["push"] == expected

    def test_the_stub_grants_what_the_job_needs(self):
        """A called workflow cannot hold a permission its caller did not grant."""
        needed = _load(_LIVE)["jobs"]["tag"]["permissions"]
        assert needed == {"contents": "write", "actions": "write"}
        assert _load(_STUB)["jobs"]["tag"]["permissions"] == needed

    @pytest.mark.parametrize("path", _RELEASES, ids=["live", "bundle"])
    def test_the_release_workflow_can_be_started(self, path):
        """``gh workflow run`` fails on a workflow without ``workflow_dispatch``."""
        assert "workflow_dispatch" in _triggers(path)

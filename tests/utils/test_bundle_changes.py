"""Per-bundle change lists between two releases (#1850).

Each test builds a small throwaway repository with known commits and tags, so the
acceptance criteria of #1850 are checked against commits whose effect is known:

- given two tags and a bundle selection, exactly the relevant commits come back;
- the rendered body for a consumer selecting N bundles names no other bundle.
"""

from __future__ import annotations

import json
import subprocess  # nosec B404 - builds a fixture git repository
from pathlib import Path

import pytest
import yaml

from utils import bundle_changes
from utils.bundle_changes import BundleChanges, Commit, SelectionError, changes, main, resolve, to_markdown

_CONFIG = {
    "bundles": {
        "core": {},
        "rust-core": {"requires": ["core"]},
        "github": {"requires": ["core"]},
        "github-tests": {"requires": ["core", "github"]},
        "gitlab": {"requires": ["core"]},
    },
    "profiles": {"rust-local": {"bundles": ["core", "rust-core"]}},
}


def _git(repo: Path, *args: str) -> None:
    """Run git in the fixture repository.

    Args:
        repo: The repository.
        *args: git's arguments.
    """
    subprocess.run(  # nosec B603 B607 - fixed git subcommands in a temp repo
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args],
        cwd=repo,
        check=True,
        capture_output=True,
    )


def _commit(repo: Path, message: str, files: dict[str, str]) -> None:
    """Write files and commit them.

    Args:
        repo: The repository.
        message: The commit subject.
        files: Repo-relative path to content.
    """
    for path, content in files.items():
        target = repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
    _git(repo, "add", "-A")
    _git(repo, "commit", "--no-verify", "-q", "-m", message)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A rhiza-shaped repository with v1 and v2 tags and one commit per kind of change.

    Args:
        tmp_path: pytest's temporary directory.

    Returns:
        The repository.
    """
    _git(tmp_path, "init", "-q", "-b", "main")
    stub = "jobs:\n  ci:\n    uses: jebel-quant/rhiza/.github/workflows/rhiza_ci.yml@v1\n"
    _commit(
        tmp_path,
        "initial",
        {
            ".rhiza/template-bundles.yml": yaml.safe_dump(_CONFIG),
            "bundles/core/Makefile": "a\n",
            "bundles/rust-core/deny.toml": "a\n",
            "bundles/github/.github/CONFIG.md": "a\n",
            "bundles/github-tests/.github/workflows/rhiza_ci.yml": stub,
            "bundles/gitlab/.gitlab-ci.yml": "a\n",
            ".github/workflows/rhiza_ci.yml": "a\n",
            "utils/tool.py": "a\n",
        },
    )
    _git(tmp_path, "tag", "v1")
    _commit(tmp_path, "fix(core): shim", {"bundles/core/Makefile": "b\n"})
    _commit(tmp_path, "fix(rust-core): deny", {"bundles/rust-core/deny.toml": "b\n"})
    _commit(tmp_path, "fix(ci): reusable workflow", {".github/workflows/rhiza_ci.yml": "b\n"})
    _commit(tmp_path, "fix(gitlab): pipeline", {"bundles/gitlab/.gitlab-ci.yml": "b\n"})
    _commit(tmp_path, "chore: mother repo only", {"utils/tool.py": "b\n"})
    _commit(
        tmp_path,
        "chore: release v2",
        {"bundles/github-tests/.github/workflows/rhiza_ci.yml": stub.replace("@v1", "@v2")},
    )
    _git(tmp_path, "tag", "v2")
    return tmp_path


def _subjects(entries: list[BundleChanges]) -> dict[str, list[str]]:
    """Return each bundle's commit subjects, oldest last as git lists them.

    Args:
        entries: The change list.

    Returns:
        Bundle to subjects.
    """
    return {e.bundle: [c.subject for c in e.commits] for e in entries}


class TestChanges:
    """Exactly the commits that reach the selection, and nothing else."""

    def test_a_rust_local_consumer_sees_only_its_bundles(self, repo):
        """No GitHub, no GitLab, no mother-repo-only commits."""
        assert _subjects(changes(repo, "v1", "v2", ["rust-local"])) == {
            "core": ["fix(core): shim"],
            "rust-core": ["fix(rust-core): deny"],
        }

    def test_a_reusable_workflow_change_reaches_the_stub_bundle(self, repo):
        """github-tests' folder did not change, but the workflow its stub calls did."""
        entries = {e.bundle: e for e in changes(repo, "v1", "v2", ["github-tests"])}
        assert [c.subject for c in entries["github-tests"].commits] == ["fix(ci): reusable workflow"]
        assert ".github/workflows/rhiza_ci.yml" in entries["github-tests"].paths

    def test_release_commits_are_not_listed(self, repo):
        """They rewrite every stub's tag and say nothing about any bundle."""
        listed = [s for subjects in _subjects(changes(repo, "v1", "v2", ["github-tests"])).values() for s in subjects]
        assert "chore: release v2" not in listed

    def test_requires_is_followed(self, repo):
        """Selecting github-tests delivers core and github too, as a sync does."""
        assert set(_subjects(changes(repo, "v1", "v2", ["github-tests"]))) == {"core", "github-tests"}

    def test_no_changes_means_no_entries(self, repo):
        """Between a tag and itself there is nothing to report."""
        assert changes(repo, "v2", "v2", ["rust-local"]) == []

    def test_a_release_without_the_config_knows_no_bundles(self, repo):
        """A ref that predates template-bundles.yml reads as an empty config, not a crash."""
        assert bundle_changes._show(repo, "v1", "no/such/file") is None
        with pytest.raises(SelectionError):
            resolve({}, ["core"])


class TestResolve:
    """Profiles and bundles resolve as a sync resolves them."""

    def test_an_unknown_name_is_an_error(self):
        """A typo must not silently produce an empty, reassuring list."""
        with pytest.raises(SelectionError, match="neither a profile nor a bundle"):
            resolve(_CONFIG, ["no-such-profile"])

    @pytest.mark.parametrize(
        "config",
        [
            {"bundles": {"a": {"requires": ["ghost"]}}},
            {"bundles": {"a": {}}, "profiles": {"p": {"bundles": ["a", "ghost"]}}},
        ],
        ids=["requires", "profile"],
    )
    def test_a_dangling_reference_is_an_error(self, config):
        """A closure that dropped an unknown name would deliver less than it claims."""
        with pytest.raises(SelectionError, match="'ghost' is required but is not a bundle"):
            resolve(config, ["p" if "profiles" in config else "a"])


class TestRender:
    """The markdown body names only the bundles the consumer selected."""

    def test_the_body_mentions_no_other_bundle(self, repo):
        """#1850's acceptance: a consumer selecting N bundles reads about those N."""
        body = to_markdown(changes(repo, "v1", "v2", ["rust-local"]), "v1", "v2")
        headings = [line.removeprefix("### ") for line in body.splitlines() if line.startswith("### ")]
        assert headings == ["core", "rust-core"]
        for other in ("github", "gitlab"):
            assert other not in body

    def test_nothing_to_report_says_so(self):
        """An empty section would read like a rendering bug."""
        assert to_markdown([], "v1", "v2").endswith("No changes to the selected bundles.")

    def test_commit_lines_carry_subject_and_sha(self):
        """The line format the sync PR body uses."""
        body = to_markdown([BundleChanges("core", [], [Commit("abc1234", "fix: x")])], "v1", "v2")
        assert "- fix: x (abc1234)" in body


class TestCli:
    """The command line, as `/rhiza:update` or a person would call it."""

    def test_template_yml_and_json(self, repo, tmp_path, capsys):
        """A consumer's template.yml is the selection; --json is machine-readable."""
        template = tmp_path / "template.yml"
        template.write_text(yaml.safe_dump({"profiles": ["rust-local"], "templates": []}))
        assert main(["v1", "v2", "--repo", str(repo), "--template", str(template), "--json"]) == 0
        payload = json.loads(capsys.readouterr().out)
        assert payload["from"] == "v1"
        assert [b["bundle"] for b in payload["bundles"]] == ["core", "rust-core"]
        assert payload["bundles"][0]["commits"][0]["subject"] == "fix(core): shim"

    def test_markdown_is_the_default(self, repo, capsys):
        """Without --json the output is the PR-body section."""
        assert main(["v1", "v2", "--repo", str(repo), "--select", "gitlab"]) == 0
        out = capsys.readouterr().out
        assert out.startswith("## Template changes v1 → v2")
        assert "### gitlab" in out

    def test_an_unknown_name_exits_nonzero(self, repo, capsys):
        """The error names the bad selection."""
        assert main(["v1", "v2", "--repo", str(repo), "--select", "nope"]) == 1
        assert "'nope' is neither" in capsys.readouterr().err

    def test_an_unknown_tag_exits_nonzero(self, repo, capsys):
        """Git's own complaint is passed on rather than a traceback."""
        assert main(["v1", "v9", "--repo", str(repo), "--select", "core"]) == 1
        assert "git failed" in capsys.readouterr().err

    def test_a_selection_is_required(self, repo):
        """No selection would mean every bundle, which is the changelog again."""
        with pytest.raises(SystemExit):
            main(["v1", "v2", "--repo", str(repo)])

    def test_the_default_repo_is_this_checkout(self):
        """Run from anywhere, it reads the rhiza checkout it lives in."""
        assert (bundle_changes._ROOT / ".rhiza" / "template-bundles.yml").is_file()

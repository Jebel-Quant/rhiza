"""The paper workflow: what it delegates, and how it publishes the PDF."""

from __future__ import annotations

import os
import re
import subprocess  # nosec B404 - runs the workflow's own compile step
from pathlib import Path

import pytest
import yaml

from tests.workflow_docs import all_steps, indices_containing, load_workflow, step_runs

_PAPER_PUSH = "git push origin paper"
_PAPER_COMPILE = 'uvx "$RHIZA_TASK" paper --strict'


def _commit(repo: Path, name: str, when: int) -> None:
    """Commit a new version of the file *name* in *repo*, dated *when* (Unix time)."""
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{when}\n", encoding="utf-8")
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
    env = {**os.environ, "GIT_AUTHOR_DATE": f"{when} +0000", "GIT_COMMITTER_DATE": f"{when} +0000"}
    subprocess.run(["git", "add", name], cwd=repo, check=True)  # nosec B603 B607
    subprocess.run(["git", *identity, "commit", "-qm", name], cwd=repo, env=env, check=True)  # nosec B603 B607


def _compile_epoch(script: str, repo: Path, bin_dir: Path) -> str:
    """Run the compile step in *repo* and return the timestamp the compiler was given."""
    bin_dir.mkdir(exist_ok=True)
    seen = bin_dir / "epoch"
    uvx = bin_dir / "uvx"
    uvx.write_text(f'#!/bin/sh\nprintf %s "$SOURCE_DATE_EPOCH" > "{seen}"\n', encoding="utf-8")
    uvx.chmod(0o755)
    env = {
        **os.environ,
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "FOLDER": "docs/paper",
        "RHIZA_TASK": "rhiza-task",
    }
    subprocess.run(["bash", "-e", "-c", script], cwd=repo, env=env, check=True, capture_output=True)  # nosec B603 B607
    return seen.read_text(encoding="utf-8")


class TestPaperWorkflow:
    """The paper workflow delegates the compile and publishes the PDF on the `paper` branch.

    **Delegation.** The workflow used to carry its own LaTeX driver: an apt install of four
    guessed ``texlive-*`` packages, a root-document choice that preferred one downstream
    repository's filename, and a ``latexmk`` invocation with its own flag set. All three
    already existed in the pinned CLI's ``paper`` task -- the one ``make paper`` runs
    locally and the one ``book`` takes as a prerequisite -- so the workflow was a second,
    silently diverging definition of how this repository builds a paper. It had in fact
    already diverged: the task drives tectonic, not latexmk. What is left here is putting
    the engine on the runner and publishing the output.

    **The branch.** ``refs/heads/paper`` cannot coexist with a ``paper/<topic>`` branch,
    because git refs are paths -- the collision behind #1494, which retired the push. The
    publish is back by request, so the collision is handled rather than avoided: a preflight
    step names the offending ref and fails, instead of leaving a push error that names
    neither branch. The PDF also reaches consumers as a run artifact and, through the book,
    as a site asset; the branch is the stable path that needs neither a build nor an
    unexpired run.
    """

    @pytest.fixture
    def paper_workflow_text(self, workflows_dir: Path) -> str:
        """Return the paper workflow's raw text, or skip when it is not synced."""
        path = workflows_dir / "rhiza_paper.yml"
        if not path.exists():
            pytest.skip("rhiza_paper.yml not found")
        return path.read_text(encoding="utf-8")

    def test_the_compile_is_the_tasks_and_nothing_elses(self, paper_workflow_text: str) -> None:
        """The workflow must reach the CLI, under `--strict`, and drive no engine itself.

        `--strict` is half the assertion and the less obvious half. The task guards on
        tectonic being installed and on the folder existing, and a failed guard is a *skip*
        that exits 0 -- so without the flag a runner that never got the engine would report
        `skipped  paper` and a green tick, for a workflow whose only purpose is that a PDF
        got built. That is the shape of #1505, #1511, #1516 and #1535.
        """
        assert 'uvx "$RHIZA_TASK" paper --strict' in paper_workflow_text, (
            'the paper workflow does not compile through `uvx "$RHIZA_TASK" paper --strict`. '
            "The task owns the engine, the flags and the choice of root document; a second "
            "copy here diverges silently, as the retired latexmk recipe did."
        )
        assert "latexmk" not in paper_workflow_text, (
            "the paper workflow names latexmk. The pinned task drives tectonic, so this is "
            "either a second engine or a stale one -- either way the compile belongs to the task."
        )

    def test_the_workflow_names_no_root_document(self, paper_workflow_text: str) -> None:
        """No `<name>.tex` literal: choosing the root document is the task's job.

        The retired recipe preferred `basanos.tex`, one downstream repository's paper, in a
        template every consumer syncs; the GitLab twin preferred `rhiza.tex`, this one's.
        `main_document` in the task tries `main.tex`, then `paper.tex`, then alphabetical
        order -- and a workflow that names a file at all is a third rule competing with it.

        Globs are not filenames, so `*.tex` and `docs/paper/**/*.tex` pass: they say *any
        document*, which is the opposite of a preference.
        """
        named = re.findall(r"\b\w[\w-]*\.tex\b", paper_workflow_text)
        assert not named, (
            f"the paper workflow names {sorted(set(named))}. Which document is the root is "
            f"decided by the task (main.tex, then paper.tex, then alphabetical); a filename "
            f"here is a competing rule, and in the retired recipes it was somebody else's."
        )

    def test_the_pdf_is_published_on_the_paper_branch(self, paper_workflow_text: str) -> None:
        """The publish must actually push, to `paper`, and never from a pull request.

        Asserted against the text rather than the parsed document because a `run:` block is
        an opaque string to a YAML loader -- the thing being asserted is a shell command, so
        the shell is what has to be read.

        A pull request from a fork has no write token and no business rewriting the branch,
        so the step carrying the push must be gated on the event. The gate is checked on the
        step, not the job: the compile and the artifact upload must keep running on PRs.
        """
        assert re.search(r"^\s*git push origin paper\b", paper_workflow_text, re.MULTILINE), (
            "the paper workflow no longer pushes the PDF to the `paper` branch. That branch "
            "is the stable path a reader can link without building the book or catching an "
            "unexpired run artifact."
        )

        doc = yaml.safe_load(paper_workflow_text)
        steps = [s for job in doc["jobs"].values() for s in job.get("steps", [])]
        pushing = [s for s in steps if "git push origin paper" in (s.get("run") or "")]
        assert len(pushing) == 1, f"expected exactly one pushing step, found {len(pushing)}"
        assert "github.event_name != 'pull_request'" in (pushing[0].get("if") or ""), (
            "the step that pushes to `paper` is not gated on the event. A pull request run "
            "would try to rewrite the branch, and a fork's run has no token to do it with."
        )

    @pytest.fixture
    def paper_runs(self, paper_workflow_text: str) -> list[str]:
        """Return the ``run`` script of every step in the paper workflow, in order."""
        return step_runs(all_steps(yaml.safe_load(paper_workflow_text)))

    @pytest.fixture
    def paper_publish_run(self, paper_runs: list[str]) -> str:
        """Return the script of the step that pushes to the ``paper`` branch."""
        return next(run for run in paper_runs if _PAPER_PUSH in run)

    @pytest.fixture
    def paper_readme_step(self, paper_workflow_text: str) -> dict:
        """Return the step that writes the branch's README; its prose is in ``env``."""
        steps = all_steps(yaml.safe_load(paper_workflow_text))
        writing = [step for step in steps if "> README.md" in (step.get("run") or "")]
        assert len(writing) == 1, (
            f"expected one step writing the `paper` branch's README, found {len(writing)}. Without it the "
            "branch is a bare PDF with nothing saying what wrote it or that edits do not survive."
        )
        return writing[0]

    def test_the_paper_workflow_checks_for_a_colliding_ref(self, paper_runs: list[str]) -> None:
        """Some step must look for a `paper/<topic>` ref before the publish (#1494).

        Git refs are paths, so `refs/heads/paper` cannot be created while
        `refs/heads/paper/overview` exists, and git's own message on that failure names
        neither branch.
        """
        assert indices_containing(paper_runs, "git ls-remote --heads origin 'paper/*'"), (
            "no step checks for a colliding `paper/*` ref before pushing. Without it the "
            "failure is git's, and it names neither the branch it wanted nor the one in the "
            "way (#1494)."
        )

    def test_the_push_is_preceded_by_a_collision_check(self, paper_runs: list[str]) -> None:
        """A `paper/<topic>` ref must be diagnosed before the push, not by it.

        This is the whole of #1494 as a step: git refs are paths, so `refs/heads/paper`
        cannot be created while `refs/heads/paper/overview` exists. Git's own message on
        that failure names neither branch, which is why the check is here rather than left
        to the push -- and why it must come *first*, ordered by position in the step list.

        It deliberately sits after the artifact upload, so a repository in that state still
        collects its PDF while it decides which branch to rename.
        """
        checking = indices_containing(paper_runs, "git ls-remote --heads origin 'paper/*'")
        pushing = indices_containing(paper_runs, _PAPER_PUSH)
        assert checking, "no step checks for a colliding `paper/*` ref before pushing (#1494)."
        assert pushing, "no step pushes to the `paper` branch, so nothing here is being guarded"
        assert max(checking) < min(pushing), (
            "the collision check does not run before the push, so the push fails first and the diagnosis never prints."
        )

    def test_the_branch_explains_itself(self, paper_readme_step: dict, paper_publish_run: str) -> None:
        """The publish must write a README, not just a PDF.

        A branch holding one binary and no prose is a puzzle for whoever finds it: it looks
        abandoned, it looks hand-committed, and nothing on it says where the file came from or
        that editing it is pointless. Generated rather than committed once by hand, because a
        hand-written one would be overwritten by the next run anyway -- which is the main
        thing it has to say about itself.
        """
        prose = "".join(paper_readme_step["env"].values())
        assert "written by a machine" in prose
        assert "Do not edit it" in prose
        assert all(f'"${name}"' in paper_readme_step["run"] for name in paper_readme_step["env"]), (
            "some of the README's prose is never written to it"
        )
        assert "git add ./*.pdf README.md" in paper_publish_run, (
            "the README is written but not staged, so the branch never receives it."
        )

    def test_the_readme_is_written_on_the_branch_and_before_the_push(self, paper_runs: list[str]) -> None:
        """The steps share only the working tree, so their order is what connects them."""
        order = [
            indices_containing(paper_runs, fragment)
            for fragment in ("git checkout -f --orphan paper", "> README.md", _PAPER_PUSH)
        ]
        assert all(len(found) == 1 for found in order), f"each publish step must appear once, found {order}"
        assert order == sorted(order), "the publish steps are out of order"

    def test_every_publish_step_skips_pull_requests(self, paper_workflow_text: str) -> None:
        """Split steps each carry the gate; one without it would rewrite a pull request's checkout."""
        steps = all_steps(yaml.safe_load(paper_workflow_text))
        first = next(i for i, step in enumerate(steps) if "--orphan paper" in (step.get("run") or ""))
        assert len({step.get("if") for step in steps[first:]}) == 1
        assert "github.event_name != 'pull_request'" in steps[first]["if"]

    def test_the_branch_readme_carries_no_per_run_value(self, paper_readme_step: dict) -> None:
        """A timestamp or run id in the README would commit on every push.

        The step commits only when `git diff --staged` reports a change, which is what keeps a
        rebuild of an unchanged paper from adding an empty commit. A README carrying the run
        number, the date or the source SHA differs on *every* run, so that test would never
        hold again and the branch would grow a commit per push whether or not the document
        moved.

        Provenance is not lost by that -- it goes in the commit message, which is written only
        when there is something to commit. This test asserts the README half;
        :meth:`test_the_commit_message_carries_the_provenance` asserts the other.
        """
        readme_region = "\n".join([paper_readme_step["run"], *paper_readme_step["env"].values()])
        volatile = [
            token
            for token in ("github.sha", "github.run_id", "github.run_number", "GITHUB_SHA", "$(date")
            if token in readme_region
        ]
        assert not volatile, (
            f"the generated README embeds {volatile}, which differs on every run. The commit "
            f"guard would never hold again and the branch would collect a commit per push "
            f"even when the paper had not changed."
        )

    def test_the_commit_message_carries_the_provenance(self, paper_publish_run: str) -> None:
        """The source commit goes in the commit message, since the README must not carry it.

        The other half of :meth:`test_the_branch_readme_carries_no_per_run_value`: the
        message is written only when there is something to commit, so a per-run value there
        costs nothing.
        """
        commit_line = next(line for line in paper_publish_run.splitlines() if "git commit -m" in line)
        assert "GITHUB_SHA" in commit_line or "github.sha" in commit_line, (
            "the commit message names no source commit, so nothing on the branch says which "
            "revision the PDF was built from -- and the README deliberately does not carry it."
        )

    def test_the_compile_is_reproducible(self, paper_workflow_text: str) -> None:
        """The compile must pin `SOURCE_DATE_EPOCH`, or the publish commits on every run.

        Measured rather than reasoned about: two tectonic runs over an unchanged document
        produce different bytes, differing only in the PDF ``/ID`` field, which derives from
        the build time. With ``SOURCE_DATE_EPOCH`` set to the same value the output is
        byte-identical.

        That makes this the other half of
        :meth:`test_the_branch_readme_carries_no_per_run_value`. Keeping per-run values out of
        the README is pointless while the PDF beside it changes every run: the
        ``git diff --staged`` guard never holds, every publish commits, and the branch history
        records runs rather than revisions. Both halves are needed for either to mean
        anything -- which is why this assertion lives next to that one.
        """
        assert "SOURCE_DATE_EPOCH" in paper_workflow_text, (
            "the paper workflow does not pin SOURCE_DATE_EPOCH, so tectonic stamps each build "
            "with its own time and the published PDF differs on every run. The commit guard "
            "below then never holds and the `paper` branch collects a commit per publish."
        )

    def test_only_a_change_to_the_paper_moves_its_timestamp(self, paper_runs: list[str], tmp_path: Path) -> None:
        """A commit elsewhere must leave the PDF, and so the `paper` branch, alone (#2080).

        The timestamp was the newest commit's, so 36 of 40 publishes committed a PDF built
        from an unchanged paper. The real step runs here, with a stand-in for the compiler.
        """
        (script,) = [run for run in paper_runs if _PAPER_COMPILE in run]
        repo, bin_dir = tmp_path / "repo", tmp_path / "bin"
        subprocess.run(["git", "init", "-q", str(repo)], check=True)  # nosec B603 B607

        _commit(repo, "docs/paper/main.tex", 1_700_000_000)
        _commit(repo, "code.py", 1_700_001_000)
        assert _compile_epoch(script, repo, bin_dir) == "1700000000"

        _commit(repo, "docs/paper/main.tex", 1_700_002_000)
        assert _compile_epoch(script, repo, bin_dir) == "1700002000"

    def test_the_paper_checkout_has_the_history_the_timestamp_needs(self, paper_workflow_text: str) -> None:
        """In a shallow clone, the last commit touching any path is always the newest one."""
        steps = yaml.safe_load(paper_workflow_text)["jobs"]["build-pdf"]["steps"]
        (checkout,) = [step for step in steps if step.get("uses", "").startswith("actions/checkout@")]
        assert checkout["with"].get("fetch-depth") == 0

    def test_the_paper_workflow_gets_the_write_scope_it_needs(self, workflows_dir: Path) -> None:
        """`contents: write` must be granted, and by the job rather than the workflow.

        The token needs write access to push the branch, and only the pushing job does. The
        workflow-level default stays `read` so a future job added here starts without it --
        least privilege being a property of the default, not of the grant.
        """
        path = workflows_dir / "rhiza_paper.yml"
        if not path.exists():
            pytest.skip("rhiza_paper.yml not found")
        doc = load_workflow(path)

        assert (doc.get("permissions") or {}).get("contents") == "read", (
            "the paper workflow's top-level `permissions` should stay `contents: read`; the "
            "write scope belongs to the job that pushes."
        )
        writers = [
            name
            for name, job in (doc.get("jobs") or {}).items()
            if (job.get("permissions") or {}).get("contents") == "write"
        ]
        assert writers, (
            "no job in the paper workflow is granted `contents: write`, so the push to the "
            "`paper` branch cannot succeed -- it would fail on every default-branch run."
        )

    def test_the_github_paper_stub_grants_the_write_scope(self, root: Path) -> None:
        """The stub is the half a consumer syncs, and it caps the reusable workflow.

        A called workflow cannot hold more permission than its caller grants, so a stub left
        at `contents: read` turns the publish into a red push in every consumer while the
        live workflow looks correct. The two travel together: the same release that ships
        this stub rewrites its `@vX.Y.Z` ref (`[[tool.bumpversion.files]]` globs
        `bundles/**/.github/workflows/*.yml`), so nobody holds a read-only stub pointing at
        a version that pushes.
        """
        path = root / "bundles" / "github-paper" / ".github" / "workflows" / "rhiza_paper.yml"
        assert path.is_file(), "the github-paper bundle ships no rhiza_paper.yml stub"
        doc = load_workflow(path)

        jobs = doc.get("jobs") or {}
        assert jobs, "the github-paper stub declares no jobs"
        for name, job in jobs.items():
            scope = job.get("permissions") or {}
            assert scope.get("contents") == "write", (
                f"the github-paper stub does not grant `contents: write` to job '{name}'. The "
                f"reusable workflow it calls pushes the compiled PDF to the `paper` branch, and "
                f"a caller cannot grant less than the callee needs."
            )

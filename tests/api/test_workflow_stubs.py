"""Tests for GitHub workflow stubs injected by the github-* bundles.

Rhiza-specific: validates that rhiza's own workflow stubs reference
jebel-quant/rhiza and carry the expected structure. Lives in tests/,
the mother repo's own suite, so it does not sync to downstream projects.

Workflow stubs in downstream projects are thin wrappers that delegate
to the reusable canonical workflows in jebel-quant/rhiza.  These tests
verify that:

- Every injected .github/workflows/*.yml file is valid YAML
- Each workflow has a 'name' and 'on' field
- Workflows that use the reusable pattern reference jebel-quant/rhiza
- The CI workflow exposes expected job names
- The release workflow has proper trigger conditions
- The sync workflow runs on a schedule
"""

from __future__ import annotations

import re
import subprocess  # nosec B404 - runs the workflow's own guard script
from pathlib import Path

import pytest
import yaml


@pytest.fixture(scope="module")
def workflows_dir(root: Path) -> Path:
    """Return the path to .github/workflows/ or skip if absent."""
    d = root / ".github" / "workflows"
    if not d.is_dir():
        pytest.skip(".github/workflows/ not found — github bundle not synced")
    return d


# Names of compiler-generated workflows to exclude from stub checks. None
# currently exist; *.lock.yml files are filtered separately below. Kept as the
# exclusion hook for any future generated workflows.
_GENERATED_WORKFLOWS: set[str] = set()


@pytest.fixture(scope="module")
def workflow_files(workflows_dir: Path) -> list[Path]:
    """Return all hand-written .yml files in the workflows directory."""
    return sorted(
        path
        for path in workflows_dir.glob("*.yml")
        if not path.name.endswith(".lock.yml") and path.name not in _GENERATED_WORKFLOWS
    )


def _load_workflow(path: Path) -> dict:
    """Load a workflow YAML file and return the parsed document."""
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)


class TestWorkflowStructure:
    """Structural validation for all injected workflow files."""

    def test_all_workflows_are_valid_yaml(self, workflow_files: list[Path]) -> None:
        """Every .yml file in workflows/ must parse as valid YAML without error."""
        errors: list[str] = []
        for wf in workflow_files:
            try:
                with wf.open(encoding="utf-8") as fh:
                    yaml.safe_load(fh)
            except yaml.YAMLError as exc:
                errors.append(f"  {wf.name}: {exc}")
        if errors:
            pytest.fail("YAML errors in workflow files:\n" + "\n".join(errors))

    def test_all_workflows_have_name(self, workflow_files: list[Path]) -> None:
        """Every workflow must declare a 'name' field for legibility in GitHub UI."""
        missing: list[str] = []
        for wf in workflow_files:
            doc = _load_workflow(wf)
            if not isinstance(doc, dict) or "name" not in doc:
                missing.append(f"  {wf.name}")
        if missing:
            pytest.fail("Workflows missing 'name' field:\n" + "\n".join(missing))

    def test_all_workflows_have_on_trigger(self, workflow_files: list[Path]) -> None:
        """Every workflow must declare at least one trigger via the 'on' key.

        Note: pyyaml parses the bare YAML key 'on' as Python boolean True because
        'on' is a valid YAML boolean literal.  We check for both True and the string
        'on' to handle both the parsed representation and any future parser changes.
        """
        missing: list[str] = []
        for wf in workflow_files:
            doc = _load_workflow(wf)
            if not isinstance(doc, dict):
                missing.append(f"  {wf.name}")
                continue
            has_on = "on" in doc or True in doc
            if not has_on:
                missing.append(f"  {wf.name}")
        if missing:
            pytest.fail("Workflows missing 'on' trigger:\n" + "\n".join(missing))

    def test_all_workflows_have_jobs(self, workflow_files: list[Path]) -> None:
        """Every workflow must define at least one job."""
        missing: list[str] = []
        for wf in workflow_files:
            doc = _load_workflow(wf)
            if not isinstance(doc, dict):
                continue
            jobs = doc.get("jobs") or {}
            if not jobs:
                missing.append(f"  {wf.name}")
        if missing:
            pytest.fail("Workflows with no jobs defined:\n" + "\n".join(missing))

    def test_reusable_workflow_stubs_reference_jebel_quant(self, workflow_files: list[Path]) -> None:
        """Stub workflows that use the 'uses:' pattern must point to jebel-quant/rhiza."""
        violations: list[str] = []
        for wf in workflow_files:
            content = wf.read_text(encoding="utf-8")
            if "uses:" not in content:
                continue
            if "jebel-quant/rhiza" not in content:
                violations.append(f"  {wf.name}: uses: present but no jebel-quant/rhiza reference")
        if violations:
            pytest.fail("Stub workflows not delegating to jebel-quant/rhiza:\n" + "\n".join(violations))

    def test_no_workflow_is_empty(self, workflow_files: list[Path]) -> None:
        """No workflow file should be a null (empty) YAML document."""
        empty: list[str] = []
        for wf in workflow_files:
            doc = _load_workflow(wf)
            if doc is None:
                empty.append(f"  {wf.name}")
        if empty:
            pytest.fail("Empty workflow files (null YAML document):\n" + "\n".join(empty))


class TestCiWorkflow:
    """Tests specific to the CI workflow (rhiza_ci.yml)."""

    @pytest.fixture
    def ci_workflow(self, workflows_dir: Path) -> dict:
        """Load and return the CI workflow YAML."""
        ci_path = workflows_dir / "rhiza_ci.yml"
        if not ci_path.exists():
            pytest.skip("rhiza_ci.yml not found")
        return _load_workflow(ci_path)

    def _get_triggers(self, workflow_doc: dict) -> dict:
        """Extract the 'on' triggers from a workflow document.

        pyyaml parses 'on:' as the Python boolean True (YAML boolean literal).
        This helper retrieves the trigger mapping regardless of key type.
        """
        return workflow_doc.get(True, workflow_doc.get("on", {})) or {}

    def test_ci_workflow_has_push_trigger(self, ci_workflow: dict) -> None:
        """CI workflow must be triggered by push events."""
        triggers = self._get_triggers(ci_workflow)
        assert "push" in triggers or "push" in str(triggers), "CI workflow must be triggered on push"

    def test_ci_workflow_has_pull_request_trigger(self, ci_workflow: dict) -> None:
        """CI workflow must be triggered by pull_request events."""
        triggers = self._get_triggers(ci_workflow)
        assert "pull_request" in triggers or "pull_request" in str(triggers), (
            "CI workflow must be triggered on pull_request"
        )

    def test_ci_workflow_exposes_workflow_call(self, ci_workflow: dict) -> None:
        """CI workflow must support workflow_call for use as a reusable workflow."""
        triggers = self._get_triggers(ci_workflow)
        assert "workflow_call" in triggers or "workflow_call" in str(triggers), (
            "CI workflow must support workflow_call (reusable workflow pattern)"
        )

    def test_ci_workflow_has_permissions(self, ci_workflow: dict) -> None:
        """CI keeps explicit read-only scopes even under a more privileged caller."""
        expected = {"contents": "read", "actions": "read"}
        assert ci_workflow["permissions"] == expected
        for job in ci_workflow["jobs"].values():
            assert job["permissions"] == expected

    def test_ci_workflow_verifies_clean_working_tree_after_tests(self, ci_workflow: dict) -> None:
        """CI workflow should fail if tests leave tracked or untracked files behind."""
        steps = ci_workflow.get("jobs", {}).get("test", {}).get("steps", [])
        verify_step = next((step for step in steps if step.get("name") == "Verify clean working tree"), None)

        assert verify_step is not None, "CI workflow should verify that tests leave the working tree clean"
        assert (
            verify_step.get("if")
            == "matrix.python-version == needs.generate-matrix.outputs.primary && matrix.os == 'ubuntu-latest'"
        )

        run = verify_step.get("run", "")
        assert "git status --porcelain" in run, "clean-tree verification must detect untracked files"
        assert "git diff --exit-code" in run, "clean-tree verification must detect tracked modifications"
        assert "printf '%s\\n' \"$status\"" in run, "clean-tree verification should print dirty paths on failure"

    def test_ci_workflow_runs_clean_tree_check_after_tests(self, ci_workflow: dict) -> None:
        """The clean-tree verification should run after the test command completes."""
        steps = ci_workflow.get("jobs", {}).get("test", {}).get("steps", [])
        step_names = [step.get("name") for step in steps]

        assert step_names.index("Run tests") < step_names.index("Verify clean working tree")


def _get_workflow_triggers(workflow_doc: dict) -> dict:
    """Extract the 'on' triggers from a parsed workflow document.

    pyyaml parses 'on:' as Python boolean True (YAML boolean literal).
    This helper retrieves the trigger mapping regardless of key type.
    """
    return workflow_doc.get(True, workflow_doc.get("on", {})) or {}


class TestReleaseWorkflow:
    """Tests specific to the release workflow (rhiza_release.yml)."""

    @pytest.fixture
    def release_workflow(self, workflows_dir: Path) -> dict:
        """Load and return the release workflow YAML."""
        release_path = workflows_dir / "rhiza_release.yml"
        if not release_path.exists():
            pytest.skip("rhiza_release.yml not found")
        return _load_workflow(release_path)

    def test_release_workflow_has_push_tags_trigger(self, release_workflow: dict) -> None:
        """Release workflow must be triggered by tag pushes (v* pattern).

        The rhiza release workflow fires when a version tag is pushed — the standard
        GitHub Actions pattern for release automation.  Tags gate the release rather
        than workflow_dispatch, ensuring every published release is traceable to a tag.
        """
        triggers = _get_workflow_triggers(release_workflow)
        assert "push" in triggers or "push" in str(triggers), (
            "release workflow must be triggered by tag push (push: tags: [v*])"
        )

    def test_release_workflow_push_trigger_is_tag_scoped(self, release_workflow: dict) -> None:
        """Release workflow push trigger must be scoped to version tags, not all branches."""
        triggers = _get_workflow_triggers(release_workflow)
        push_config = triggers.get("push", {}) if isinstance(triggers, dict) else {}
        assert "tags" in str(push_config), (
            "release workflow push trigger should be scoped to tags (e.g. tags: ['v*']), not fire on every branch push"
        )


class TestWeeklyWorkflow:
    """Tests specific to the weekly checks workflow (rhiza_weekly.yml)."""

    @pytest.fixture
    def weekly_workflow(self, workflows_dir: Path) -> dict:
        """Load and return the weekly workflow YAML."""
        weekly_path = workflows_dir / "rhiza_weekly.yml"
        if not weekly_path.exists():
            pytest.skip("rhiza_weekly.yml not found")
        return _load_workflow(weekly_path)

    def test_weekly_workflow_has_schedule(self, weekly_workflow: dict) -> None:
        """Weekly workflow must run on a schedule to catch dependency drift."""
        triggers = _get_workflow_triggers(weekly_workflow)
        assert "schedule" in triggers or "schedule" in str(triggers), "weekly workflow should run on a schedule"

    def test_weekly_workflow_has_cron_expression(self, weekly_workflow: dict) -> None:
        """Weekly workflow schedule must define a cron expression."""
        triggers = _get_workflow_triggers(weekly_workflow)
        schedule_val = triggers.get("schedule") if isinstance(triggers, dict) else None
        if schedule_val is None:
            pytest.skip("schedule not structured as expected")
        # cron expressions typically appear as a list of dicts with 'cron' key
        cron_found = any(
            "cron" in str(item) for item in (schedule_val if isinstance(schedule_val, list) else [schedule_val])
        )
        assert cron_found, "weekly workflow schedule should define a cron expression"


class TestBenchmarkWorkflow:
    """Tests specific to the benchmark workflow (rhiza_benchmark.yml)."""

    @pytest.fixture
    def benchmark_workflow(self, workflows_dir: Path) -> dict:
        """Load and return the benchmark workflow YAML."""
        benchmark_path = workflows_dir / "rhiza_benchmark.yml"
        if not benchmark_path.exists():
            pytest.skip("rhiza_benchmark.yml not found")
        return _load_workflow(benchmark_path)

    def test_benchmark_workflow_pushes_to_main_only(self, benchmark_workflow: dict) -> None:
        """Benchmark workflow should run only on push to main."""
        triggers = _get_workflow_triggers(benchmark_workflow)
        push_config = triggers.get("push", {}) if isinstance(triggers, dict) else {}
        branches = push_config.get("branches", []) if isinstance(push_config, dict) else []
        assert branches == ["main"], "benchmark workflow push trigger should be scoped to main only"
        assert "pull_request" not in str(triggers), "benchmark workflow must not run on pull requests"

    def test_benchmark_workflow_supports_workflow_call(self, benchmark_workflow: dict) -> None:
        """Benchmark workflow should support workflow_call for reuse from stubs."""
        triggers = _get_workflow_triggers(benchmark_workflow)
        assert "workflow_call" in triggers or "workflow_call" in str(triggers), (
            "benchmark workflow must support workflow_call (reusable workflow pattern)"
        )


_PAPER_PUSH = "git push origin paper"
_LOCAL_BOOK_WORKFLOW = "./.github/workflows/rhiza_book.yml"


def _all_steps(doc: dict) -> list[dict]:
    """Return every step of every job in a parsed workflow, in document order."""
    return [step for job in doc["jobs"].values() for step in job.get("steps") or ()]


def _step_runs(steps: list[dict]) -> list[str]:
    """Return each step's ``run`` script, or the empty string for a ``uses`` step."""
    return [step.get("run") or "" for step in steps]


def _indices_containing(runs: list[str], fragment: str) -> list[int]:
    """Return the positions of the scripts that contain ``fragment``."""
    return [index for index, run in enumerate(runs) if fragment in run]


def _book_build_indices(runs: list[str]) -> list[int]:
    """Return the positions of the scripts that build the book (not merely check its nav)."""
    return [index for index, run in enumerate(runs) if 'uvx "$RHIZA_TASK" book' in run and "book-nav" not in run]


def _mkdocs_guard_indices(runs: list[str]) -> list[int]:
    """Return the positions of the scripts that fail when the root ``mkdocs.yml`` is missing."""
    return [index for index, run in enumerate(runs) if "mkdocs.yml" in run and "exit 1" in run]


def _building_job_runs(doc: dict) -> list[str]:
    """Return the step scripts of the first job that builds the book, failing when none does."""
    job_runs = [_step_runs(job.get("steps", [])) for job in doc["jobs"].values()]
    building = [runs for runs in job_runs if _book_build_indices(runs)]
    assert building, "no job in the book workflow builds the book"
    return building[0]


def _pages_upload_guards(doc: dict) -> list[str]:
    """Return the ``if:`` of every step that uploads a Pages artifact."""
    return [
        step.get("if") or "" for step in _all_steps(doc) if "actions/upload-pages-artifact" in (step.get("uses") or "")
    ]


def _triggers(doc: dict) -> dict:
    """Return a workflow's ``on:`` block; PyYAML parses the bare key as ``True``."""
    return doc.get("on") or doc.get(True) or {}


def _local_book_callers(doc: dict) -> list[dict]:
    """Return the jobs that call the local reusable book workflow."""
    return [job for job in (doc.get("jobs") or {}).values() if job.get("uses") == _LOCAL_BOOK_WORKFLOW]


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
        return _step_runs(_all_steps(yaml.safe_load(paper_workflow_text)))

    @pytest.fixture
    def paper_publish_run(self, paper_runs: list[str]) -> str:
        """Return the script of the step that pushes to the ``paper`` branch."""
        return next(run for run in paper_runs if _PAPER_PUSH in run)

    def test_the_paper_workflow_checks_for_a_colliding_ref(self, paper_runs: list[str]) -> None:
        """Some step must look for a `paper/<topic>` ref before the publish (#1494).

        Git refs are paths, so `refs/heads/paper` cannot be created while
        `refs/heads/paper/overview` exists, and git's own message on that failure names
        neither branch.
        """
        assert _indices_containing(paper_runs, "git ls-remote --heads origin 'paper/*'"), (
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
        checking = _indices_containing(paper_runs, "git ls-remote --heads origin 'paper/*'")
        pushing = _indices_containing(paper_runs, _PAPER_PUSH)
        assert checking, "no step checks for a colliding `paper/*` ref before pushing (#1494)."
        assert pushing, "no step pushes to the `paper` branch, so nothing here is being guarded"
        assert max(checking) < min(pushing), (
            "the collision check does not run before the push, so the push fails first and the diagnosis never prints."
        )

    def test_the_branch_explains_itself(self, paper_workflow_text: str) -> None:
        """The publish must write a README, not just a PDF.

        A branch holding one binary and no prose is a puzzle for whoever finds it: it looks
        abandoned, it looks hand-committed, and nothing on it says where the file came from or
        that editing it is pointless. Generated rather than committed once by hand, because a
        hand-written one would be overwritten by the next run anyway -- which is the main
        thing it has to say about itself.
        """
        doc = yaml.safe_load(paper_workflow_text)
        steps = [s for job in doc["jobs"].values() for s in job.get("steps", [])]
        pushing = next(s for s in steps if "git push origin paper" in (s.get("run") or ""))
        run = pushing["run"]

        assert "> README.md" in run, (
            "the publish step writes no README to the `paper` branch. The branch is then a "
            "bare PDF with nothing saying what wrote it or that edits do not survive."
        )
        assert "git add ./*.pdf README.md" in run, (
            "the README is written but not staged, so the branch never receives it."
        )

    def test_the_branch_readme_carries_no_per_run_value(self, paper_publish_run: str) -> None:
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
        readme_region = paper_publish_run.split("> README.md")[0].rsplit("\n{\n", 1)[-1]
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

    def test_the_paper_workflow_gets_the_write_scope_it_needs(self, workflows_dir: Path) -> None:
        """`contents: write` must be granted, and by the job rather than the workflow.

        The token needs write access to push the branch, and only the pushing job does. The
        workflow-level default stays `read` so a future job added here starts without it --
        least privilege being a property of the default, not of the grant.
        """
        path = workflows_dir / "rhiza_paper.yml"
        if not path.exists():
            pytest.skip("rhiza_paper.yml not found")
        doc = _load_workflow(path)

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
        doc = _load_workflow(path)

        jobs = doc.get("jobs") or {}
        assert jobs, "the github-paper stub declares no jobs"
        for name, job in jobs.items():
            scope = job.get("permissions") or {}
            assert scope.get("contents") == "write", (
                f"the github-paper stub does not grant `contents: write` to job '{name}'. The "
                f"reusable workflow it calls pushes the compiled PDF to the `paper` branch, and "
                f"a caller cannot grant less than the callee needs."
            )


class TestBookWorkflow:
    """The workflow that deploys the book must be able to build every asset its nav claims.

    This class exists because of a published 404. `book` takes `paper` as a prerequisite and
    the PDF needs no copy step -- tectonic writes it beside its source, inside `docs_dir`, so
    mkdocs sweeps it up as a site asset. But the workflow installed no engine, so the
    prerequisite reported `skipped  paper  tectonic not found`, `book` reported ok, and the
    site deployed with `- Paper: paper/rhiza.pdf` in its navigation and no such file. Green
    the whole way, on every run, for as long as nobody clicked the entry.

    Two halves, and neither is sufficient. Installing the engine makes the asset exist;
    `book-nav` is what notices when an asset does *not*, and it had been invoked by nothing
    at all -- upstream's own docstring says it is "named by rhiza_book.yml", which was the
    claim rather than the fact. zensical reports `No issues found` for a nav entry whose
    target is missing, so without that gate nothing anywhere asks the question.
    """

    @pytest.fixture
    def book_workflow_text(self, workflows_dir: Path) -> str:
        """Return the book workflow's raw text, or skip when it is not synced."""
        path = workflows_dir / "rhiza_book.yml"
        if not path.exists():
            pytest.skip("rhiza_book.yml not found")
        return path.read_text(encoding="utf-8")

    def test_the_book_workflow_installs_the_engine_the_paper_needs(self, book_workflow_text: str) -> None:
        """Without tectonic the `paper` prerequisite skips, and a skip publishes a 404.

        Asserted on the download rather than on the word: an `env:` pin with no step using it
        would satisfy a looser check and install nothing.
        """
        assert "TECTONIC_VERSION" in book_workflow_text, (
            "the book workflow pins no tectonic version, so `book`'s `paper` prerequisite "
            "cannot compile and the PDF the nav claims is never built."
        )
        assert "x86_64-unknown-linux-musl.tar.gz" in book_workflow_text, (
            "the book workflow names a tectonic version but never installs it. The `paper` "
            "prerequisite skips without the binary on PATH -- and a skipped prerequisite is "
            "exactly what deployed a 404 in the book's own nav."
        )

    @pytest.fixture
    def book_workflow(self, book_workflow_text: str) -> dict:
        """Return the parsed book workflow."""
        return yaml.safe_load(book_workflow_text)

    @pytest.fixture
    def building_job_runs(self, book_workflow: dict) -> list[str]:
        """Return the step scripts of the job that builds the book."""
        return _building_job_runs(book_workflow)

    def test_the_book_workflow_names_the_nav_gate(self, building_job_runs: list[str]) -> None:
        """`book-nav` must run in the job that builds.

        It is deliberately not a prerequisite of `book` -- a consumer that cannot compile its
        paper locally must still be able to build its book -- so the only place the check can
        live is the pipeline that deploys.
        """
        assert _indices_containing(building_job_runs, 'uvx "$RHIZA_TASK" book-nav'), (
            "the job that builds the book never runs `book-nav`, so a nav entry with no "
            "asset behind it deploys as a 404. zensical reports `No issues found` for "
            "exactly that case, so nothing else asks."
        )

    def test_the_nav_gate_runs_after_the_build(self, building_job_runs: list[str]) -> None:
        """`book-nav` must run after the build, asserted by step order.

        Run before the build and it reads a `_book/` from nowhere and skips, which is a pass
        that proves nothing.
        """
        checking = _indices_containing(building_job_runs, 'uvx "$RHIZA_TASK" book-nav')
        assert checking, "the job that builds the book never runs `book-nav`"
        assert min(checking) > max(_book_build_indices(building_job_runs)), (
            "`book-nav` runs before the book is built, so it skips for want of a built "
            "site -- a pass that measures nothing."
        )

    def test_the_book_build_is_reproducible(self, book_workflow_text: str) -> None:
        """The book must pin `SOURCE_DATE_EPOCH` too, for the asset rather than for a commit.

        `book` compiles the paper through the same task, so without this the PDF the site
        publishes has different bytes on every build. Nothing goes red -- it just defeats
        caching and makes two builds of one revision impossible to compare.
        """
        assert "SOURCE_DATE_EPOCH" in book_workflow_text, (
            "the book workflow does not pin SOURCE_DATE_EPOCH, so the paper it publishes as a "
            "site asset is rebuilt with different bytes on every run."
        )

    def test_the_book_workflow_exposes_a_deploy_pages_toggle(self, book_workflow_text: str) -> None:
        """The reusable workflow must accept `deploy-pages` so consumers can go artifact-only.

        Closes #1659. GitHub Pages requires GitHub Enterprise Cloud for private
        repositories, which is disproportionate for a small private project. The
        book output is a portable static site, so a consumer must be able to
        turn off the Pages-specific upload + deploy and download the generic
        `book` artifact themselves (Cloudflare Pages, Azure, S3, ...).

        Asserted on the parsed workflow_call inputs rather than on the word so
        that an unrelated mention in a comment cannot satisfy it. The default
        must be true so existing consumers keep deploying to Pages unchanged.
        """
        doc = yaml.safe_load(book_workflow_text)
        on = doc.get("on") or doc.get(True) or {}
        # PyYAML parses the unquoted key `on:` as the boolean True. Handle both.
        workflow_call = on.get("workflow_call") if isinstance(on, dict) else None
        assert workflow_call is not None, "the book workflow declares no workflow_call trigger"
        inputs = (workflow_call or {}).get("inputs") or {}
        assert "deploy-pages" in inputs, (
            "the book workflow does not expose a `deploy-pages` input, so a consumer that "
            "wants artifact-only mode (Cloudflare Pages, Azure, S3, ...) has no way to "
            "disable the Pages-specific artifact upload and deploy job."
        )
        spec = inputs["deploy-pages"]
        assert spec.get("type") == "boolean", (
            "the `deploy-pages` input must be a boolean; anything else forces consumers to "
            "quote a string on every call."
        )
        assert spec.get("default") is True, (
            "the `deploy-pages` input must default to true so existing consumers keep "
            "deploying to Pages without a workflow edit."
        )

    def test_the_generic_book_artifact_upload_is_unconditional(self, book_workflow_text: str) -> None:
        """The generic `book` artifact must upload in both modes.

        Artifact-only mode exists so a consumer-owned job can download the built
        book and deploy it elsewhere. If the generic upload were gated on
        `deploy-pages` too, `deploy-pages: false` would leave the consumer with
        nothing to download -- defeating the point.
        """
        doc = yaml.safe_load(book_workflow_text)
        for job in doc["jobs"].values():
            for step in job.get("steps") or ():
                uses = step.get("uses") or ""
                name = step.get("name") or ""
                if "actions/upload-artifact" in uses and (step.get("with") or {}).get("name") == "book":
                    assert "if" not in step, (
                        f"the generic `book` artifact upload step ({name!r}) carries an "
                        f"`if:` guard. In artifact-only mode the consumer's downstream job "
                        f"downloads this artifact, so gating it would leave them with "
                        f"nothing to deploy."
                    )
                    return
        pytest.fail("no step uploads the generic `book` artifact")

    # Pages-specific steps must skip when `deploy-pages` is false. Both halves matter: the
    # `upload-pages-artifact` step feeds the deploy job, and the deploy job itself declares
    # the `github-pages` environment. Skipping neither would leave a Pages upload with no
    # deploy (harmless but wasteful) or a deploy of a stale artifact (worse). One property
    # per test (#1807).

    @pytest.fixture
    def pages_upload_guards(self, book_workflow: dict) -> list[str]:
        """Return the ``if:`` of every Pages-artifact upload, requiring at least one."""
        guards = _pages_upload_guards(book_workflow)
        assert guards, "no `upload-pages-artifact` step found to gate"
        return guards

    @pytest.fixture
    def deploy_condition(self, book_workflow: dict) -> str:
        """Return the ``if:`` of the book workflow's deploy job, requiring the job."""
        deploy = book_workflow["jobs"].get("deploy")
        assert deploy is not None, "the book workflow declares no `deploy` job"
        return deploy.get("if") or ""

    def test_the_pages_upload_is_gated_on_the_toggle(self, pages_upload_guards: list[str]) -> None:
        """The `upload-pages-artifact` step must skip when `deploy-pages` is false."""
        for guard in pages_upload_guards:
            assert "deploy-pages" in guard, (
                "the Pages-artifact upload step is not gated on `inputs.deploy-pages`, "
                "so artifact-only consumers still pay for a Pages upload that "
                "nothing consumes."
            )

    def test_the_pages_upload_guard_ignores_the_event_name(self, pages_upload_guards: list[str]) -> None:
        """Gating must rest on `inputs.deploy-pages` alone.

        `github.event_name` cannot help: inside a called workflow it reflects the caller's
        triggering event rather than `workflow_call`, so a condition built on it cannot tell
        a direct invocation apart from a reusable call whose caller happened to run on push
        -- which is exactly the bug this test guards against (jebel-quant/rhiza#1677).
        """
        for guard in pages_upload_guards:
            assert "event_name" not in guard, (
                "the Pages-artifact upload guard must not consult `github.event_name` -- "
                "inside a called workflow it reflects the caller's event, not "
                "`workflow_call`, so it cannot distinguish a direct trigger from a "
                "reusable call and silently re-enables Pages regardless of the input."
            )

    def test_the_deploy_job_is_gated_on_the_toggle(self, deploy_condition: str) -> None:
        """The deploy job must skip when `deploy-pages` is false.

        It declares the `github-pages` environment, so running it in artifact-only mode
        deploys a stale artifact.
        """
        assert "deploy-pages" in deploy_condition, (
            "the `deploy` job is not gated on `inputs.deploy-pages`, so artifact-only mode "
            "still tries to publish to GitHub Pages -- which is exactly what the input "
            "exists to prevent."
        )

    def test_the_deploy_guard_ignores_the_event_name(self, deploy_condition: str) -> None:
        """The deploy job's gate must rest on `inputs.deploy-pages` alone (#1677).

        Inside a called workflow `github.event_name` reflects the caller's triggering event
        rather than `workflow_call`, so it cannot tell a direct invocation from a reusable
        call whose caller ran on push.
        """
        assert "event_name" not in deploy_condition, (
            "the deploy guard must not consult `github.event_name` -- inside a called "
            "workflow it reflects the caller's event, not `workflow_call`, so it cannot "
            "distinguish a direct trigger from a reusable call and silently re-enables "
            "deployment regardless of the input."
        )

    def test_the_book_workflow_declares_no_push_trigger(self, book_workflow_text: str) -> None:
        """The reusable workflow must be workflow_call-only.

        A `push` trigger alongside `workflow_call` would tempt a condition back
        onto `github.event_name` to distinguish the two -- exactly the mechanism
        that broke `deploy-pages: false` for reusable callers (#1677), since the
        event name inside a called workflow reflects the caller's own event
        rather than `workflow_call`. This repository's own push-triggered
        deployment lives in the `rhiza_book_deploy.yml` wrapper instead, which
        calls this workflow locally with `deploy-pages: true`.
        """
        doc = yaml.safe_load(book_workflow_text)
        on = doc.get("on") or doc.get(True) or {}
        assert isinstance(on, dict), "the book workflow's `on:` block did not parse as a mapping"
        assert "push" not in on, (
            "the reusable book workflow declares a `push` trigger, which reintroduces the "
            "ambiguity that made `github.event_name` unusable for gating `deploy-pages`."
        )
        assert "workflow_call" in on, "the book workflow lost its workflow_call trigger"

    @pytest.fixture
    def book_deploy_wrapper(self, workflows_dir: Path) -> dict:
        """Return the parsed book-deploy wrapper, or skip when it is not synced."""
        path = workflows_dir / "rhiza_book_deploy.yml"
        if not path.exists():
            pytest.skip("rhiza_book_deploy.yml not found")
        return yaml.safe_load(path.read_text(encoding="utf-8"))

    def test_the_book_deploy_wrapper_publishes_this_repository_on_push(self, book_deploy_wrapper: dict) -> None:
        """This repository's own Pages deployment must run through the wrapper.

        `rhiza_book.yml` is reusable-only (previous test), so something in this
        repository still has to trigger on push and opt in to `deploy-pages`.
        """
        on = _triggers(book_deploy_wrapper)
        assert isinstance(on, dict), "the book-deploy wrapper's `on:` block did not parse as a mapping"
        assert "push" in on, "the book-deploy wrapper declares no `push` trigger"

    def test_the_book_deploy_wrapper_calls_the_local_book_workflow(self, book_deploy_wrapper: dict) -> None:
        """The wrapper deploys by calling the reusable workflow in this repository."""
        assert _local_book_callers(book_deploy_wrapper), (
            "the book-deploy wrapper does not call the local reusable book workflow"
        )

    def test_the_book_deploy_wrapper_opts_in_to_pages(self, book_deploy_wrapper: dict) -> None:
        """The wrapper passes `deploy-pages: true`, or this repository's site never publishes."""
        callers = _local_book_callers(book_deploy_wrapper)
        assert any((job.get("with") or {}).get("deploy-pages") is True for job in callers), (
            "the book-deploy wrapper never passes `deploy-pages: true`, so this repository's "
            "own site is never published to GitHub Pages"
        )

    def test_the_github_book_stub_documents_artifact_only_mode(self, root: Path) -> None:
        """The overlay stub must show a consumer how to reach the new mode.

        Discoverability: a downstream consumer reads the stub in their own tree,
        not the reusable workflow in jebel-quant/rhiza. If the toggle is only
        mentioned upstream, artifact-only mode is invisible from where they
        edit.
        """
        path = root / "bundles" / "github-book" / ".github" / "workflows" / "rhiza_book.yml"
        text = path.read_text(encoding="utf-8")
        assert "deploy-pages" in text, (
            "the github-book stub never mentions `deploy-pages`, so a consumer editing "
            "their own workflow has no signposting to artifact-only mode."
        )

    def test_the_gitlab_book_pipeline_checks_the_nav_too(self, root: Path) -> None:
        """The GitLab twin deploys the same site and needs the same two halves.

        A consumer on the `gitlab-project` profile publishes Pages from this job, so a gap
        here is the same published 404 -- just in somebody else's repository, where it is
        harder to notice.
        """
        path = root / "bundles" / "gitlab-book" / ".gitlab" / "workflows" / "rhiza_book.yml"
        assert path.is_file(), "the gitlab-book bundle ships no rhiza_book.yml"
        text = path.read_text(encoding="utf-8")

        assert "x86_64-unknown-linux-musl.tar.gz" in text, (
            "the GitLab book pipeline installs no LaTeX engine, so `book`'s `paper` "
            "prerequisite skips and the nav entry for the paper resolves to nothing."
        )
        assert "book-nav" in text, (
            "the GitLab book pipeline never checks that its nav resolves, so it can deploy a "
            "404 in the published navigation with nothing going red."
        )

    @staticmethod
    def _run_guard(script: str, cwd: Path) -> subprocess.CompletedProcess[str]:
        """Run a guard lifted out of a workflow in ``cwd``, with a scratch step summary."""
        summary = cwd / "summary.md"
        return subprocess.run(  # nosec B603 B607 - fixed interpreter, script from our own workflow
            ["bash", "-c", script],
            cwd=cwd,
            env={"PATH": "/usr/bin:/bin", "GITHUB_STEP_SUMMARY": str(summary)},
            capture_output=True,
            text=True,
            check=False,
        )

    # The root `mkdocs.yml` guard (#1699) is run rather than grepped for, in both states, and
    # must precede the build. One property per test (#1807).

    @pytest.fixture
    def book_build_runs(self, book_workflow: dict) -> list[str]:
        """Return the step scripts of the book workflow's build job."""
        return _step_runs(book_workflow["jobs"]["build"]["steps"])

    @pytest.fixture
    def mkdocs_guard(self, book_build_runs: list[str]) -> str:
        """Return the first script in the build job that guards the root ``mkdocs.yml``."""
        guards = _mkdocs_guard_indices(book_build_runs)
        assert guards, "the book workflow never checks for a root mkdocs.yml before building"
        return book_build_runs[guards[0]]

    def test_the_book_workflow_requires_a_root_mkdocs_yml_before_building(self, book_build_runs: list[str]) -> None:
        """Without a root `mkdocs.yml` the job must fail up front, saying why (#1699).

        `book` *skips* in that case, so `_book/` is never written and the job used to die at
        the Pages upload with `tar: _book/: Cannot open` -- two steps and one tool away from
        the cause, and red on the first PR of every freshly synced `github-project` repo.
        The guard must precede the build.
        """
        guards = _mkdocs_guard_indices(book_build_runs)
        builds = _book_build_indices(book_build_runs)
        assert guards, "the book workflow never checks for a root mkdocs.yml before building"
        assert builds, "no step in the build job builds the book"
        assert min(guards) < min(builds), "the mkdocs.yml check runs after the build it guards"

    def test_the_mkdocs_guard_fails_without_a_root_config(self, mkdocs_guard: str, tmp_path: Path) -> None:
        """Run, the guard fails a repository with no `mkdocs.yml` and shows the fix (#1699)."""
        missing = self._run_guard(mkdocs_guard, tmp_path)
        assert missing.returncode != 0, "the guard passes a repository with no mkdocs.yml"
        assert "mkdocs.yml" in missing.stdout
        assert "INHERIT: docs/mkdocs-base.yml" in (tmp_path / "summary.md").read_text(encoding="utf-8"), (
            "the step summary does not show the root config the consumer has to add"
        )

    def test_the_mkdocs_guard_passes_with_a_root_config(self, mkdocs_guard: str, tmp_path: Path) -> None:
        """Run, the guard lets a repository with a root `mkdocs.yml` through (#1699)."""
        (tmp_path / "mkdocs.yml").write_text("INHERIT: docs/mkdocs-base.yml\nsite_name: x\n", encoding="utf-8")
        present = self._run_guard(mkdocs_guard, tmp_path)
        assert present.returncode == 0, f"the guard fails a repository that has mkdocs.yml: {present.stdout}"

    def test_the_gitlab_book_pipeline_requires_a_root_mkdocs_yml(self, root: Path, tmp_path: Path) -> None:
        """The GitLab twin failed the same way, at `mv _book public`, and gets the same guard."""
        path = root / "bundles" / "gitlab-book" / ".gitlab" / "workflows" / "rhiza_book.yml"
        before = yaml.safe_load(path.read_text(encoding="utf-8"))["pages"]["before_script"]
        guards = [line for line in before if "mkdocs.yml" in line and "exit 1" in line]
        assert guards, "the GitLab book pipeline never checks for a root mkdocs.yml"

        assert self._run_guard(guards[0], tmp_path).returncode != 0
        (tmp_path / "mkdocs.yml").write_text("site_name: x\n", encoding="utf-8")
        assert self._run_guard(guards[0], tmp_path).returncode == 0

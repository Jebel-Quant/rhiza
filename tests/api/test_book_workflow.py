"""The book workflows: the build, the nav gate, the Pages toggle and the ``mkdocs.yml`` guard."""

from __future__ import annotations

import subprocess  # nosec B404 - runs the workflow's own guard script
from pathlib import Path

import pytest
import yaml

from tests.workflow_docs import all_steps, indices_containing, step_runs

_LOCAL_BOOK_WORKFLOW = "./.github/workflows/rhiza_book.yml"


def _book_build_indices(runs: list[str]) -> list[int]:
    """Return the positions of the scripts that build the book (not merely check its nav)."""
    return [index for index, run in enumerate(runs) if 'uvx "$RHIZA_TASK" book' in run and "book-nav" not in run]


def _mkdocs_guard_indices(runs: list[str]) -> list[int]:
    """Return the positions of the scripts that fail when the root ``mkdocs.yml`` is missing."""
    return [index for index, run in enumerate(runs) if "mkdocs.yml" in run and "exit 1" in run]


def _building_job_runs(doc: dict) -> list[str]:
    """Return the step scripts of the first job that builds the book, failing when none does."""
    job_runs = [step_runs(job.get("steps", [])) for job in doc["jobs"].values()]
    building = [runs for runs in job_runs if _book_build_indices(runs)]
    assert building, "no job in the book workflow builds the book"
    return building[0]


def _pages_upload_guards(doc: dict) -> list[str]:
    """Return the ``if:`` of every step that uploads a Pages artifact."""
    return [
        step.get("if") or "" for step in all_steps(doc) if "actions/upload-pages-artifact" in (step.get("uses") or "")
    ]


def _triggers(doc: dict) -> dict:
    """Return a workflow's ``on:`` block; PyYAML parses the bare key as ``True``."""
    return doc.get("on") or doc.get(True) or {}


def _local_book_callers(doc: dict) -> list[dict]:
    """Return the jobs that call the local reusable book workflow."""
    return [job for job in (doc.get("jobs") or {}).values() if job.get("uses") == _LOCAL_BOOK_WORKFLOW]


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
        assert indices_containing(building_job_runs, 'uvx "$RHIZA_TASK" book-nav'), (
            "the job that builds the book never runs `book-nav`, so a nav entry with no "
            "asset behind it deploys as a 404. zensical reports `No issues found` for "
            "exactly that case, so nothing else asks."
        )

    def test_the_nav_gate_runs_after_the_build(self, building_job_runs: list[str]) -> None:
        """`book-nav` must run after the build, asserted by step order.

        Run before the build and it reads a `_book/` from nowhere and skips, which is a pass
        that proves nothing.
        """
        checking = indices_containing(building_job_runs, 'uvx "$RHIZA_TASK" book-nav')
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
        return step_runs(book_workflow["jobs"]["build"]["steps"])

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

"""Tests that dogfooded .github/ platform-config files match their bundle source.

Most root dogfood files are symlinks into ``bundles/`` (single source of truth). A
handful cannot be: GitHub reads ``.github/`` platform config (Dependabot, release
notes, secret-scanning, the PR template, rulesets) directly from the tree and does
**not** resolve symlinks, so those files must be real copies at the repo root. Their
counterparts in ``bundles/github/.github/`` therefore stay real too, and this test is
the guard that the two never drift.

Workflow files under ``.github/workflows/`` are intentionally excluded: the mother
repo ships its own live reusable workflows there, which differ by design from the
stub workflows the github bundle injects into downstream projects.

``rulesets/main-branch-protection.json`` is excluded for the same reason one level
down — see :class:`TestRequiredStatusCheckContexts`, which owns that divergence.

The check is driven from the bundle side, restricted to files the mother repo
actually dogfoods (i.e. a same-path root counterpart exists). Bundle-only files such
as CONFIG.md have no root twin and are skipped.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]

# The one dogfooded .github/ file whose two copies must differ (issue #1448): the
# same check runs under a bare name here and a `ci / `-prefixed name downstream.
_RULESET = Path("rulesets") / "main-branch-protection.json"

# The second one: consumers get Dependabot PRs for pyproject.toml / uv.lock only, because
# every other pin they carry is template-owned and arrives through sync. The mother repo
# is where those pins are bumped, so its copy keeps the github-actions ecosystem on top.
# TestDependabotDivergence holds the shared part identical.
_DEPENDABOT = Path("dependabot.yml")

# The third: rhiza's own workflows are held to a stricter profile than a consumer's.
# tests/api/test_arbitre_gate.py checks both copies.
_ARBITRE = Path("arbitre.yaml")

# The stub that produces the prefix downstream. Its job id is the prefix.
_CI_STUB = _ROOT / "bundles" / "github-tests" / ".github" / "workflows" / "rhiza_ci.yml"


def _github_dogfood_pairs() -> list[tuple[str, Path, Path]]:
    """Return (label, bundle_file, root_file) for each dogfooded .github/ copy.

    A pair is included when a non-workflow file in ``bundles/github/.github/`` has a
    same-path counterpart at the repository root — the set the mother repo dogfoods.
    """
    pairs: list[tuple[str, Path, Path]] = []
    bundle_github = _ROOT / "bundles" / "github" / ".github"
    if not bundle_github.is_dir():
        return pairs

    for bundle_file in sorted(bundle_github.rglob("*")):
        if not bundle_file.is_file() or "__pycache__" in bundle_file.parts:
            continue
        relative = bundle_file.relative_to(bundle_github)
        if relative.parts and relative.parts[0] == "workflows":
            continue  # live mother-repo workflows differ from bundle stubs by design
        if relative == _RULESET:
            continue  # required-check names differ by design — see TestRequiredStatusCheckContexts
        if relative == _DEPENDABOT:
            continue  # mother repo adds github-actions by design — see TestDependabotDivergence
        if relative == _ARBITRE:
            continue  # stricter profile here by design — see tests/api/test_arbitre_gate.py
        root_file = _ROOT / ".github" / relative
        if not root_file.exists():
            continue  # bundle-only file (e.g. CONFIG.md) — not dogfooded here
        pairs.append((f".github/{relative}", bundle_file, root_file))

    return pairs


_PAIRS = _github_dogfood_pairs()


class TestBundleGithubSync:
    """Verify dogfooded .github/ copies stay byte-identical to their bundle source."""

    def test_dogfood_set_is_nonempty(self) -> None:
        """At least one .github/ file must be dogfooded.

        Without this guard the parametrized test below would silently produce zero
        cases (e.g. after a refactor that moved the files), making CI appear green
        while the sync check never ran.
        """
        assert _PAIRS, (
            "No dogfooded .github/ files found — the github bundle moved its platform "
            "config, or the mother repo stopped dogfooding it; update this test."
        )

    @pytest.mark.parametrize(
        ("label", "bundle_file", "root_file"),
        _PAIRS,
        ids=[p[0] for p in _PAIRS],
    )
    def test_dogfooded_github_file_matches_bundle(self, label: str, bundle_file: Path, root_file: Path) -> None:
        """Each dogfooded .github/ copy must byte-match its bundle source.

        These files cannot be symlinks (GitHub does not follow symlinks for platform
        config), so unlike the symlinked dogfood files they can drift — edit both
        sides together, or the copies fall out of sync.
        """
        assert not root_file.is_symlink(), (
            f"{label}: must be a real file — GitHub does not resolve symlinks for .github/ "
            f"platform config (Dependabot, Actions, etc.)"
        )
        assert root_file.read_bytes() == bundle_file.read_bytes(), (
            f"{label}: dogfooded copy differs from bundle source "
            f"{bundle_file.relative_to(_ROOT)} — edit both sides to keep them in sync"
        )


class TestDependabotDivergence:
    """The mother repo's dependabot.yml is the consumer one plus the github-actions ecosystem."""

    _BUNDLE = _ROOT / "bundles" / "github-python" / ".github" / "dependabot.yml"
    _ROOT_COPY = _ROOT / ".github" / "dependabot.yml"
    _MARKER = "  # GitHub Actions\n"

    def test_root_keeps_github_actions(self) -> None:
        """Rhiza bumps the workflow pins its consumers receive, so it must keep that ecosystem."""
        assert 'package-ecosystem: "github-actions"' in self._ROOT_COPY.read_text(encoding="utf-8")

    def test_shared_part_matches_bundle(self) -> None:
        """Everything from ``updates:`` up to the github-actions block must match the bundle byte for byte."""
        bundle = self._BUNDLE.read_text(encoding="utf-8")
        root = self._ROOT_COPY.read_text(encoding="utf-8")
        assert self._MARKER in root, "root dependabot.yml lost its '# GitHub Actions' block marker"
        shared_root = root.split(self._MARKER, 1)[0].rstrip()
        shared_root = shared_root[shared_root.index("updates:") :]
        shared_bundle = bundle[bundle.index("updates:") :].rstrip()
        assert shared_root == shared_bundle, (
            "the uv block in .github/dependabot.yml drifted from bundles/github-python/.github/dependabot.yml"
        )


def _required_contexts(ruleset: Path) -> list[str]:
    """Return the required status-check contexts declared by a ruleset file."""
    rules = json.loads(ruleset.read_text(encoding="utf-8"))["rules"]
    checks = next(rule for rule in rules if rule["type"] == "required_status_checks")
    return [check["context"] for check in checks["parameters"]["required_status_checks"]]


def _job_names(workflow_file: str) -> set[str]:
    """Return the check-run names one of the mother repo's workflows reports.

    GitHub names a check run after the job's ``name:``, falling back to its job id.

    Args:
        workflow_file: File name under ``.github/workflows/``.

    Returns:
        The check-run names.
    """
    workflow = yaml.safe_load((_ROOT / ".github" / "workflows" / workflow_file).read_text(encoding="utf-8"))
    return {job.get("name", job_id) for job_id, job in workflow["jobs"].items()}


# Contexts only the mother repo requires. `E2E gate` rolls up rhiza_e2e.yml, which runs the
# language layers against the bundles in this repository and is not shipped to consumers,
# so the bundle ruleset cannot name it: the check would never report downstream (#1813).
_MOTHER_ONLY_CONTEXTS = ("E2E gate",)


class TestRequiredStatusCheckContexts:
    """The two ruleset copies must differ by exactly the caller's job-id prefix (#1448).

    One file, two invocation shapes. In the mother repo ``rhiza_ci.yml`` carries
    ``push:``/``pull_request:`` alongside ``workflow_call:``, so its jobs run at the top
    level and report bare check-run names. Downstream the github-tests bundle ships a
    thin caller whose ``jobs.ci`` delegates to that same reusable workflow, and GitHub
    names the resulting runs ``<calling job id> / <inner job name>``.

    A bundle ruleset listing bare contexts therefore names checks that can never
    report, leaving every downstream PR blocked on "Expected — waiting for status".
    """

    def test_caller_stub_has_a_single_job_that_supplies_the_prefix(self) -> None:
        """The prefix is the caller's job id, so the stub must keep exactly that one job.

        Renaming ``jobs.ci`` in the stub silently invalidates every downstream ruleset —
        the checks would report under the new prefix while the ruleset still waits for
        the old one.
        """
        stub = yaml.safe_load(_CI_STUB.read_text(encoding="utf-8"))
        assert list(stub["jobs"]) == ["ci"], (
            f"{_CI_STUB.relative_to(_ROOT)}: the job id is the check-run prefix baked into "
            f"bundles/github/.github/{_RULESET.as_posix()}; renaming it breaks every "
            f"downstream ruleset (#1448)"
        )

    def test_root_ruleset_contexts_are_unprefixed(self) -> None:
        """The mother repo runs the jobs directly, so its contexts carry no prefix."""
        for context in _required_contexts(_ROOT / ".github" / _RULESET):
            assert " / " not in context, (
                f"{context!r}: this repo's own CI runs as top-level jobs and reports bare "
                f"check-run names — a prefix here can never be satisfied"
            )

    def test_bundle_ruleset_contexts_are_prefixed_with_the_caller_job_id(self) -> None:
        """The bundle copy must be the root copy with the caller's job id prepended."""
        root = _required_contexts(_ROOT / ".github" / _RULESET)
        bundle = _required_contexts(_ROOT / "bundles" / "github" / ".github" / _RULESET)
        shipped = [context for context in root if context not in _MOTHER_ONLY_CONTEXTS]
        assert bundle == [f"ci / {context}" for context in shipped], (
            "the bundle ruleset must list the same checks as the root one, each prefixed "
            "with the github-tests caller's job id (#1448)"
        )

    def test_required_contexts_name_jobs_that_exist(self) -> None:
        """Every required context must correspond to a job the CI workflow actually runs.

        A ruleset may only require checks that report; a renamed or deleted job leaves
        a required check permanently pending rather than failing loudly.
        """
        names = _job_names("rhiza_ci.yml") | _job_names("rhiza_e2e.yml")
        missing = [c for c in _required_contexts(_ROOT / ".github" / _RULESET) if c not in names]
        assert not missing, (
            f"required status checks name no job in rhiza_ci.yml or rhiza_e2e.yml: {missing} "
            f"(known job check-run names: {sorted(names)})"
        )

    def test_only_the_profile_independent_aggregates_are_required(self) -> None:
        """Both rulesets require ``CI gate``; the mother repo adds ``E2E gate`` (#1744, #1813).

        The ``lean`` CI profile folds pre-commit, deptry, docs-coverage, security and
        license into one ``quality`` job, so a ruleset naming those per-job checks waits
        forever on a lean consumer's PRs. ``CI gate`` reports under every profile and
        fails on any planned job that failed, was cancelled or was unexpectedly skipped,
        so requiring it alone loses no assurance. Keeping the list to that one context
        also keeps out the optional workflows (CodeQL, marimo), which skip on pull
        requests under ``lean`` and ``standard`` and so can never be required.

        ``E2E gate`` is the one addition, and only here: ``rhiza_e2e.yml`` is the only place the
        Rust and Go layers execute, so without it a PR breaking either merges past a green
        ``CI gate``. It is single-instance, runs on every pull request, and is not shipped.
        """
        assert _required_contexts(_ROOT / ".github" / _RULESET) == ["CI gate", "E2E gate"]
        assert _required_contexts(_ROOT / "bundles" / "github" / ".github" / _RULESET) == ["ci / CI gate"]

    def test_the_required_gate_rolls_up_every_ci_job(self) -> None:
        """``CI gate`` can stand in for the per-job checks only if it needs every job."""
        workflow = yaml.safe_load((_ROOT / ".github" / "workflows" / "rhiza_ci.yml").read_text(encoding="utf-8"))
        gate_id = next(job_id for job_id, job in workflow["jobs"].items() if job.get("name") == "CI gate")
        assert set(workflow["jobs"][gate_id]["needs"]) == set(workflow["jobs"]) - {gate_id}


class TestE2EGate:
    """``E2E gate`` can be required only if it rolls up every layer and always reports (#1813)."""

    @staticmethod
    def _workflow() -> dict:
        """Return the parsed ``rhiza_e2e.yml``."""
        return yaml.safe_load((_ROOT / ".github" / "workflows" / "rhiza_e2e.yml").read_text(encoding="utf-8"))

    @staticmethod
    def _gate_id(workflow: dict) -> str:
        """Return the job id whose check-run name is ``E2E gate``."""
        return next(job_id for job_id, job in workflow["jobs"].items() if job.get("name") == "E2E gate")

    def test_the_gate_rolls_up_every_layer_job(self) -> None:
        """A layer job the gate does not need could fail without blocking a merge."""
        workflow = self._workflow()
        gate_id = self._gate_id(workflow)
        assert set(workflow["jobs"][gate_id]["needs"]) == set(workflow["jobs"]) - {gate_id}

    def test_the_gate_reads_every_result_it_needs(self) -> None:
        """A job in ``needs`` whose result the script never reads could fail and still pass the gate."""
        workflow = self._workflow()
        gate = workflow["jobs"][self._gate_id(workflow)]
        script = "\n".join(step.get("run", "") for step in gate["steps"])
        loop = next(line for line in script.splitlines() if line.strip().startswith("for result in"))
        assert [need for need in gate["needs"] if f"needs.{need}.result" not in loop] == []

    @classmethod
    def _docs_steps(cls) -> list[dict]:
        """Return the steps of the ``docs`` job, the gates only this repository runs (#1977)."""
        return cls._workflow()["jobs"]["docs"]["steps"]

    def test_the_cli_pin_is_not_workflow_wide(self) -> None:
        """The Makefile's ``RHIZA_TASK ?=`` would take a workflow-wide value over the bundled pin."""
        assert "RHIZA_TASK" not in self._workflow().get("env", {})

    @pytest.mark.parametrize("task", ["docs-examples", "complexity"])
    def test_the_docs_job_runs_the_gate_strictly(self, task: str) -> None:
        """Each gate can fail the job, a skip included."""
        assert f'uvx "$RHIZA_TASK" {task} --strict' in [step.get("run") for step in self._docs_steps()]

    def test_the_docs_job_checks_every_local_link(self) -> None:
        """The link check reads all of ``docs/`` offline and keeps failing on a broken link."""
        options = next(step["with"] for step in self._docs_steps() if "lychee-action" in step.get("uses", ""))
        # Quoted, or bash expands the glob and stops one folder deep.
        assert "'docs/**/*.md'" in options["args"]
        assert "--offline" in options["args"]
        assert not {"fail", "failIfEmpty"} & set(options), "the action fails on both by default; keep it so"

    def test_no_docs_step_may_continue_on_error(self) -> None:
        """A swallowed failure would leave the job green."""
        assert not any(step.get("continue-on-error") for step in self._docs_steps())

    def test_the_gate_runs_even_when_a_layer_fails(self) -> None:
        """Without ``always()`` a failed layer skips the gate, and a skipped check is not a red one."""
        workflow = self._workflow()
        assert "always()" in str(workflow["jobs"][self._gate_id(workflow)].get("if", ""))

    def test_the_gate_reports_on_every_pull_request(self) -> None:
        """A required check behind a paths filter never reports on other PRs and wedges them."""
        workflow = self._workflow()
        triggers = workflow.get("on", workflow.get(True))  # YAML 1.1 reads a bare `on` key as True
        assert "pull_request" in triggers
        pull_request = triggers["pull_request"] or {}
        assert not {"paths", "paths-ignore", "branches", "branches-ignore"} & set(pull_request)

    def test_only_success_passes_the_gate(self) -> None:
        """A layer past its timeout-minutes concludes ``cancelled``; accepting it lets a hung layer through."""
        workflow = self._workflow()
        script = "\n".join(step.get("run", "") for step in workflow["jobs"][self._gate_id(workflow)]["steps"])
        assert '!= "success"' in script
        assert '!= "cancelled"' not in script

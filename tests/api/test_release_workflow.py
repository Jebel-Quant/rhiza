"""Tests for the rhiza_release.yml workflow configuration.

Validates that the release workflow is correctly defined. CHANGELOG.md is
folded into the version-bump commit by the release process (rhiza-claude
``/release``) before the tag is pushed, so the tagged commit already carries
the changelog and the workflow no longer commits it separately.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

WORKFLOW_PATH = Path(".github") / "workflows" / "rhiza_release.yml"
EXPECTED_JOBS = {
    "tag",
    "build",
    "draft-release",
    "pypi",
    "devcontainer",
    "finalise-release",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _load_workflow(root: Path) -> dict:
    """Load and parse the release workflow YAML file."""
    workflow_file = root / WORKFLOW_PATH
    if not workflow_file.exists():
        pytest.fail(f"Workflow file not found: {workflow_file}")
    with open(workflow_file, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def _step_commands(job: dict) -> list[str]:
    """Return all ``run`` strings from a job's steps."""
    return [step["run"] for step in job.get("steps", []) if "run" in step]


def _step_uses(job: dict) -> list[str]:
    """Return all ``uses`` strings from a job's steps."""
    return [step["uses"] for step in job.get("steps", []) if "uses" in step]


def _step_named(steps: list[dict], name: str) -> dict | None:
    """Return the first step called ``name``, or None."""
    return next((step for step in steps if step.get("name") == name), None)


def _step_running(steps: list[dict], fragment: str) -> dict | None:
    """Return the first step whose ``run`` script contains ``fragment``, or None."""
    return next((step for step in steps if fragment in (step.get("run") or "")), None)


# ---------------------------------------------------------------------------
# Structure tests — validate the YAML content of rhiza_release.yml
# ---------------------------------------------------------------------------


class TestReleaseWorkflowStructure:
    """Validate the static content of rhiza_release.yml."""

    @pytest.fixture
    def workflow(self, root):
        """Load and return the parsed release workflow YAML."""
        return _load_workflow(root)

    def test_workflow_file_exists(self, root):
        """Workflow file must exist at the expected path."""
        assert (root / WORKFLOW_PATH).exists()

    def test_workflow_triggers_on_version_tags(self, workflow):
        """Workflow must trigger on version tags (v*)."""
        triggers = workflow.get("on") or workflow.get(True) or {}
        push = triggers.get("push", {})
        tags = push.get("tags", [])
        assert any("v*" in tag for tag in tags), "Workflow must trigger on v* tags"

    def test_workflow_top_level_permissions_are_read_only(self, workflow):
        """Top-level permissions must stay least-privilege (read-only).

        Write scopes are granted per-job (Scorecard Token-Permissions); the
        workflow must not hand every job write access by default.
        """
        permissions = workflow.get("permissions", {})
        assert permissions.get("contents") == "read", "Top-level contents permission must be read"
        assert "write" not in permissions.values(), f"Top-level permissions must be read-only, got {permissions}"

    def test_workflow_has_no_changelog_commit_job(self, workflow):
        """CHANGELOG.md is folded into the bump commit, not committed by the workflow.

        Guards against reintroducing a separate post-tag changelog commit, which
        would duplicate the entry already carried by the tagged bump commit.
        """
        jobs = workflow.get("jobs", {})
        assert "update-changelog" not in jobs, "update-changelog job must not be reintroduced"
        for name, job in jobs.items():
            commands = "\n".join(_step_commands(job))
            assert "git-cliff --output CHANGELOG.md" not in commands, (
                f"job '{name}' must not regenerate and commit CHANGELOG.md"
            )

    def test_workflow_contains_expected_jobs(self, workflow):
        """Workflow should keep the expected release job structure."""
        jobs = workflow.get("jobs", {})
        assert EXPECTED_JOBS.issubset(set(jobs)), "Release workflow is missing expected jobs"

    @pytest.mark.parametrize("bundle", ["", "bundles/github"])
    def test_the_release_knows_nothing_of_conda(self, root, bundle):
        """Conda support is the opt-in ``github-conda`` bundle; the release every consumer gets has none.

        Asserted on the whole text, so a job, a variable or a release note cannot return unnoticed.
        """
        text = (root / bundle / WORKFLOW_PATH).read_text(encoding="utf-8")
        assert "conda" not in text.lower()

    @pytest.fixture
    def build_steps(self, workflow):
        """Return the steps of the release workflow's build job."""
        return workflow["jobs"]["build"].get("steps", [])

    # Non-buildable repos must still ship a recognised signature asset. Repos without a
    # ``[build-system]`` produce no ``dist/*.intoto.jsonl`` provenance, so the SBOM's Sigstore
    # attestation bundle is staged as a ``*.sigstore.json`` release asset to satisfy OpenSSF
    # Scorecard's Signed-Releases check. One property per test (#1807).

    def test_sbom_attestation_step_has_an_id(self, build_steps):
        """The SBOM attestation step needs an id so its bundle path can be referenced.

        Non-buildable repos ship that bundle as their release signature (Scorecard
        Signed-Releases), since they produce no ``dist/*.intoto.jsonl`` provenance.
        """
        attest_step = _step_named(build_steps, "Attest SBOM")
        assert attest_step is not None, "Attest SBOM step must exist"
        assert attest_step.get("id") == "attest-sbom", "Attest SBOM step needs an id to reference its bundle"

    def test_sbom_attestation_is_staged_as_release_signature(self, build_steps):
        """Non-buildable repos must still ship a recognised signature asset.

        Repos without a ``[build-system]`` produce no ``dist/*.intoto.jsonl``
        provenance, so the SBOM's Sigstore attestation bundle is staged as a
        ``*.sigstore.json`` release asset to satisfy OpenSSF Scorecard's
        Signed-Releases check.

        The bundle path reaches the shell through ``env:``, never by ``${{ }}`` expansion
        inside ``run:`` (zizmor/CodeFactor ``template-injection``).
        """
        stage_step = _step_running(build_steps, "sbom.cdx.json.sigstore.json")
        assert stage_step is not None, "a step must stage the SBOM attestation bundle"
        assert "${{" not in stage_step["run"], "expressions belong in env:, not run:"
        assert stage_step.get("env", {}).get("BUNDLE_PATH") == "${{ steps.attest-sbom.outputs.bundle-path }}"
        assert '"$BUNDLE_PATH"' in stage_step["run"]

    def test_sbom_attestation_bundle_is_uploaded(self, build_steps):
        """The staged ``*.sigstore.json`` bundle travels with the SBOM artifacts."""
        upload_step = _step_named(build_steps, "Upload SBOM artifacts")
        assert upload_step is not None, "Upload SBOM artifacts step must exist"
        assert "sbom.cdx.json.sigstore.json" in upload_step["with"]["path"]


# ---------------------------------------------------------------------------
# #1537 -- asserted against *both* copies of the release workflow
# ---------------------------------------------------------------------------

# The live workflow is what runs here; the bundle copy is what every `github` consumer
# gets. They are real files rather than symlinks (Actions will not run a symlinked
# workflow), so a fix applied to one and not the other leaves the bug shipped. This is the
# pattern test_release_tag_reachability.py already uses for the same pair.
_RELEASE_WORKFLOWS = [
    Path(".github") / "workflows" / "rhiza_release.yml",
    Path("bundles") / "github" / ".github" / "workflows" / "rhiza_release.yml",
]


def _finalise_condition(root: Path, relative: Path) -> str:
    """Return the ``if`` expression on a release workflow's finalise-release job.

    Args:
        root: Repository root.
        relative: Path to the workflow, relative to the root.

    Returns:
        The condition as written, or the empty string when the job has none.
    """
    workflow = yaml.safe_load((root / relative).read_text(encoding="utf-8"))
    return str(workflow["jobs"]["finalise-release"].get("if", ""))


@pytest.mark.parametrize("relative", _RELEASE_WORKFLOWS, ids=lambda p: p.as_posix())
def test_finalise_release_is_not_unconditional(root, relative):
    """``always()`` would finalise a release during a run somebody cancelled.

    Why the condition uses ``!cancelled()`` rather than the more obvious ``always()``: a
    cancelled release run is the one case where publishing is certainly not wanted, and
    ``always()`` ignores exactly that.
    """
    condition = _finalise_condition(root, relative)
    assert "always()" not in condition, (
        f"{relative.as_posix()}: finalise-release uses always(), so cancelling a release run "
        f"still publishes the GitHub release. Use `!cancelled()`, which skips on cancellation."
    )

"""The publishing job's contract: order, permissions, credentials and conditions.

Read from the parsed workflows, one property per test (#1798). What the guards decide is
in ``test_release_publishers.py``.
"""

from __future__ import annotations

import itertools
import re

import pytest

from tests.release_workflow import condition_holds, find_step, parse_outputs, run_step

# The publisher contract, one property per test (#1798). These were a single E-rated function
# (CC 38), where the first failing assertion hid every later one.
_RELEASE_JOBS = ("build", "draft-release", "pypi", "devcontainer", "finalise-release")
_PUBLISHER_ORDER = (
    "Checkout Code",
    "Install uv",
    "Validate publisher configuration",
    "Download dist artifact",
    "Require built distributions",
    "Publish with repository action",
    "Validate publisher artifact URL",
)


@pytest.mark.parametrize("job", ["tag", "build", "draft-release", "pypi", "devcontainer"])
@pytest.mark.parametrize("result", ["success", "failure", "skipped", "cancelled"])
@pytest.mark.parametrize("cancelled", [True, False])
def test_finalisation_requires_upload_success(workflow, job, result, cancelled):
    """Every job must succeed, including a local composite upload."""
    finalise = workflow["jobs"]["finalise-release"]
    assert set(finalise["needs"]) == {"tag", "build", "draft-release", "pypi", "devcontainer"}
    values = {f"needs.{name}.result": "success" for name in finalise["needs"]}
    values[f"needs.{job}.result"] = result
    assert condition_holds(finalise["if"], values, cancelled=cancelled) == (not cancelled and result == "success")


def test_publisher_job_contract(workflow):
    """The publisher runs in the release environment with release OIDC and nothing more."""
    publisher = workflow["jobs"]["pypi"]
    assert publisher["environment"] == "release"
    assert publisher["permissions"] == {"contents": "read", "id-token": "write"}
    assert not publisher.get("continue-on-error")
    assert not publisher.get("env")
    assert publisher["outputs"]["artifact_url"] == "${{ steps.artifact_url.outputs.artifact_url }}"
    assert publisher["outputs"]["publisher"] == "${{ steps.publisher.outputs.publisher }}"
    assert workflow["jobs"]["build"]["outputs"]["buildable"] == "${{ steps.buildable.outputs.buildable }}"


def test_publish_credentials_secret_is_optional(workflow):
    """Callers without a custom publisher need not declare its credentials."""
    triggers = workflow.get("on") or workflow[True]
    assert triggers["workflow_call"]["secrets"]["RELEASE_PUBLISH_CREDENTIALS"]["required"] is False


@pytest.mark.parametrize("job", _RELEASE_JOBS)
def test_release_jobs_check_out_the_verified_tag(workflow, job):
    """Every job after tagging builds or publishes exactly the tagged commit."""
    assert find_step(workflow, job, "Checkout Code")["with"]["ref"] == "refs/tags/${{ needs.tag.outputs.tag }}"


def test_publisher_checkout_does_not_persist_credentials(workflow):
    """The job holding release OIDC leaves no git token on disk."""
    assert find_step(workflow, "pypi", "Checkout Code")["with"]["persist-credentials"] is False


def test_publisher_steps_run_in_order(workflow):
    """Guards run before the download, and the URL check after the publish."""
    names = [step["name"] for step in workflow["jobs"]["pypi"]["steps"]]
    positions = [names.index(name) for name in _PUBLISHER_ORDER]
    assert positions == sorted(positions)


def test_the_publisher_installs_uv_without_a_cache(workflow):
    """The job holding release OIDC must not restore a cache a pull request could have written."""
    step = find_step(workflow, "pypi", "Install uv")
    assert re.fullmatch(r"astral-sh/setup-uv@[0-9a-f]{40}", step["uses"])
    assert step["with"]["enable-cache"] is False
    assert not step.get("if")


def test_the_publisher_checks_out_only_the_release_tag(workflow):
    """The guards come with the CLI, so no second repository is checked out beside the tag."""
    checkouts = [s for s in workflow["jobs"]["pypi"]["steps"] if s.get("uses", "").startswith("actions/checkout@")]
    assert [c["name"] for c in checkouts] == ["Checkout Code"]
    assert "path" not in checkouts[0]["with"]


def test_draft_release_download_is_required_when_buildable(workflow):
    """A project that built artifacts cannot draft a release without them.

    ``artifacts`` rather than ``buildable``: a Rust crate is attested and attached too, but
    only a Python distribution goes to the publish job (#1847).
    """
    draft_download = find_step(workflow, "draft-release", "Download dist artifact")
    assert not draft_download.get("continue-on-error")
    assert draft_download["if"] == "needs.build.outputs.artifacts == 'true'"


def test_repository_action_receives_the_downloaded_artifacts(workflow):
    """The custom action gets the tag-verified download and scoped credentials only."""
    download = find_step(workflow, "pypi", "Download dist artifact")
    action = find_step(workflow, "pypi", "Publish with repository action")
    assert download["with"] == {"name": "dist", "path": "${{ github.workspace }}/release-dist"}
    assert action["uses"] == "./.github/actions/release-publish"
    assert action["with"] == {
        "artifacts-dir": download["with"]["path"],
        "tag": "${{ needs.tag.outputs.tag }}",
        "version": "${{ steps.publisher.outputs.version }}",
        "credentials": "${{ secrets.RELEASE_PUBLISH_CREDENTIALS }}",
    }
    assert action["env"] == {"RHIZA_RELEASE_PUBLISH_VARS": "${{ toJSON(vars) }}"}


def test_publisher_steps_fail_closed_and_never_rebuild(workflow):
    """No step may swallow a failure, rebuild, dump secrets or interpolate into shell."""
    for step in workflow["jobs"]["pypi"]["steps"]:
        assert not step.get("continue-on-error")
        assert "uv build" not in step.get("run", "")
        assert "toJSON(secrets)" not in str(step)
        assert "${{" not in step.get("run", "")


def test_pypi_publish_uses_scoped_credentials(workflow):
    """The PyPI token reaches the publish step only, never the configuration guard."""
    pypi = find_step(workflow, "pypi", "Publish to PyPI")
    configuration = find_step(workflow, "pypi", "Validate publisher configuration")
    assert "PYPI_TOKEN" not in configuration.get("env", {})
    assert pypi["with"]["repository-url"] == "${{ vars.PYPI_REPOSITORY_URL }}"
    assert pypi["with"]["password"] == "${{ secrets.PYPI_TOKEN }}"  # noqa: S105 - Actions expression, not a token


@pytest.mark.parametrize(
    ("mode", "publish"), list(itertools.product(("pypi", "custom", "crates", "none"), ("true", "false")))
)
def test_publisher_step_conditions(workflow, mode, publish):
    """Each publish path runs only for its own mode, and only when publishing."""
    values = {"steps.publisher.outputs.publisher": mode, "steps.publisher.outputs.should_publish": publish}
    custom = mode == "custom" and publish == "true"
    crates = mode == "crates" and publish == "true"
    expected = {
        "Publish with repository action": custom,
        "Publish to PyPI": mode == "pypi" and publish == "true",
        "Install the Rust toolchain": crates,
        "Authenticate to crates.io": crates,
        "Publish to crates.io": crates,
        "Download dist artifact": publish == "true",
        "Require built distributions": publish == "true",
        "Validate publisher artifact URL": custom,
    }
    actual = {name: condition_holds(find_step(workflow, "pypi", name)["if"], values) for name in expected}
    assert actual == expected


def test_publisher_steps_run_from_the_workspace_root(workflow):
    """No working-directory default or override moves the guards' relative paths."""
    assert not workflow.get("defaults", {}).get("run", {}).get("working-directory")
    assert not workflow["jobs"]["pypi"].get("defaults", {}).get("run", {}).get("working-directory")
    for step in workflow["jobs"]["pypi"]["steps"]:
        assert "working-directory" not in step


@pytest.mark.parametrize("tag", ["v1.2.3", "v1.2.3-rc.1", "v1.2.3\npublisher=pypi", "$(touch injected)", "main"])
def test_reusable_tag_is_passed_without_shell_interpolation(workflow, tmp_path, tag):
    """The reusable tag input cannot inject shell or additional job outputs."""
    result, output = run_step(
        find_step(workflow, "tag", "Set Tag Variable"), tmp_path, INPUT_TAG=tag, GITHUB_REF="refs/tags/v9.9.9"
    )
    if tag in {"v1.2.3", "v1.2.3-rc.1"}:
        assert result.returncode == 0
        assert parse_outputs(output) == {"tag": tag}
    else:
        assert result.returncode != 0
        assert not output
    assert not (tmp_path / "injected").exists()

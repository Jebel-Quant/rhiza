"""A repository's own publishing action, and the documented example of one (#1980).

The example is run, not just parsed, so it cannot rot.
"""

from __future__ import annotations

import os
import re
import shutil

import pytest
import yaml

from tests.release_workflow import ROOT, condition_holds, find_step, plan_release, run_step


def test_no_placeholder_publisher_is_shipped():
    """Every bundle leaves both custom-action metadata paths owned by the repository."""
    assert not (ROOT / ".github/actions/release-publish").exists()
    for bundle in (ROOT / "bundles").iterdir():
        assert not (bundle / ".github/actions/release-publish").exists()


def test_failed_custom_composite_leaves_release_draft(workflow, tmp_path):
    """A failing repository-owned upload propagates through the finalisation condition."""
    result, _ = plan_release(workflow, tmp_path, mode="custom")
    assert result.returncode == 0
    action = yaml.safe_load((tmp_path / ".github/actions/release-publish/action.yml").read_text())
    upload, _ = run_step(action["runs"]["steps"][0], tmp_path)
    assert upload.returncode == 1
    step = find_step(workflow, "pypi", "Publish with repository action")
    assert not step.get("continue-on-error")
    finalise = workflow["jobs"]["finalise-release"]
    values = {f"needs.{job}.result": "success" for job in finalise["needs"]}
    values["needs.pypi.result"] = "failure" if upload.returncode else "success"
    assert not condition_holds(finalise["if"], values)


@pytest.fixture(scope="module")
def example_action():
    """Return the example composite action from the architecture page."""
    page = (ROOT / "docs/reference/ARCHITECTURE.md").read_text(encoding="utf-8")
    fences = re.findall(r"<!-- release-publish-example -->\n```yaml\n(.*?)```", page, re.DOTALL)
    assert len(fences) == 1
    return yaml.safe_load(fences[0])


def test_the_example_action_takes_what_the_workflow_passes(workflow, example_action):
    """Its inputs are exactly the ones the release job supplies."""
    assert set(example_action["inputs"]) == set(find_step(workflow, "pypi", "Publish with repository action")["with"])


@pytest.fixture
def run_example(example_action, tmp_path):
    """Return a runner for the example's upload step, with a fake ``uv`` recording its arguments."""
    dist, bindir, log = tmp_path / "release-dist", tmp_path / "bin", tmp_path / "uv.log"
    dist.mkdir()
    bindir.mkdir()
    for name in ("demo-1.2.3.whl", "demo-1.2.3.tar.gz", "provenance.intoto.jsonl"):
        (dist / name).write_bytes(b"built")
    fake = bindir / "uv"
    fake.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" > "{log}"\n')
    fake.chmod(0o755)

    def run(token, variables):
        """Run the step and return its exit status and the arguments ``uv`` received."""
        result, _ = run_step(
            example_action["runs"]["steps"][0],
            tmp_path,
            PATH=f"{bindir}{os.pathsep}{os.environ['PATH']}",
            ARTIFACTS_DIR=str(dist),
            UV_PUBLISH_TOKEN=token,
            RHIZA_RELEASE_PUBLISH_VARS=variables,
        )
        return result.returncode, log.read_text().splitlines() if log.exists() else []

    return run


@pytest.mark.skipif(shutil.which("jq") is None, reason="the example reads its variables with jq")
def test_the_example_action_uploads_only_the_distributions(run_example, tmp_path):
    """The wheel and sdist go to the configured index; the provenance stays behind."""
    status, arguments = run_example("token", '{"PACKAGE_INDEX_URL": "https://packages.example.org/upload/"}')
    dist = tmp_path / "release-dist"
    assert status == 0
    assert arguments == [
        "publish",
        "--publish-url",
        "https://packages.example.org/upload/",
        str(dist / "demo-1.2.3.whl"),
        str(dist / "demo-1.2.3.tar.gz"),
    ]


@pytest.mark.parametrize(
    ("token", "variables"), [("", '{"PACKAGE_INDEX_URL": "https://packages.example.org/"}'), ("token", "{}")]
)
def test_the_example_action_fails_when_unconfigured(run_example, token, variables):
    """A missing secret or variable stops the release before anything is uploaded."""
    status, arguments = run_example(token, variables)
    assert status != 0
    assert arguments == []

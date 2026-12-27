"""Publishing to crates.io (#1847): opt-in, Rust only, trusted publishing."""

from __future__ import annotations

import os
import re

import pytest

from tests.release_workflow import find_step, plan_release, run_step


@pytest.mark.parametrize(("artifacts", "publish"), [("true", "true"), ("false", "false")])
def test_crates_publishes_a_rust_release_through_the_workflow(workflow, tmp_path, artifacts, publish):
    """The guard step forwards the build's layer and artifacts to the crates decision."""
    result, outputs = plan_release(
        workflow, tmp_path, mode="crates", buildable="false", LAYER="rust", ARTIFACTS=artifacts
    )
    assert result.returncode == 0, result.stderr
    assert outputs["publisher"] == "crates"
    assert outputs["should_publish"] == publish
    assert outputs["public_pypi"] == "false"


def test_crates_on_a_python_release_fails_closed(workflow, tmp_path):
    """A mis-set variable on a Python project fails the release rather than skipping it."""
    result, outputs = plan_release(workflow, tmp_path, mode="crates", LAYER="python", ARTIFACTS="true")
    assert result.returncode == 1
    assert "requires the Rust layer" in result.stdout + result.stderr
    assert not outputs


@pytest.mark.parametrize(("filename", "ok"), [("demo-1.2.3.crate", True), ("demo.whl", False), (None, False)])
def test_the_crates_publisher_requires_a_crate(workflow, tmp_path, filename, ok):
    """A wheel does not count as something crates.io can publish."""
    dist = tmp_path / "release-dist"
    dist.mkdir()
    if filename:
        (dist / filename).write_bytes(b"built")
    step = find_step(workflow, "pypi", "Require built distributions")
    result, _ = run_step(step, tmp_path, ARTIFACTS_DIR=str(dist), RELEASE_PUBLISHER="crates")
    assert (result.returncode == 0) == ok


def test_the_guard_reads_layer_and_artifacts_from_the_build(workflow):
    """Both are build-job outputs, never values a caller could set."""
    env = find_step(workflow, "pypi", "Validate publisher configuration")["env"]
    assert env["LAYER"] == "${{ needs.build.outputs.layer }}"
    assert env["ARTIFACTS"] == "${{ needs.build.outputs.artifacts }}"
    required = find_step(workflow, "pypi", "Require built distributions")["env"]
    assert required["RELEASE_PUBLISHER"] == "${{ steps.publisher.outputs.publisher }}"


def test_the_crates_token_is_minted_by_oidc_and_reaches_only_the_publish(workflow):
    """No long-lived registry secret: the token comes from trusted publishing, scoped to one step."""
    auth = find_step(workflow, "pypi", "Authenticate to crates.io")
    assert auth["uses"].startswith("rust-lang/crates-io-auth-action@")
    assert re.fullmatch(r"rust-lang/crates-io-auth-action@[0-9a-f]{40}", auth["uses"])
    holders = [s["name"] for s in workflow["jobs"]["pypi"]["steps"] if "CARGO_REGISTRY_TOKEN" in s.get("env", {})]
    assert holders == ["Publish to crates.io"]
    publish = find_step(workflow, "pypi", "Publish to crates.io")
    assert publish["env"]["CARGO_REGISTRY_TOKEN"] == "${{ steps.crates_auth.outputs.token }}"  # noqa: S105
    assert "CARGO_REGISTRY_TOKEN" not in str(workflow.get("on") or workflow[True])


@pytest.mark.parametrize(
    ("lockfile", "expected"), [(True, "publish --workspace --locked"), (False, "publish --workspace")]
)
def test_cargo_publish_follows_the_lockfile(workflow, tmp_path, lockfile, expected):
    """``--locked`` exactly when a Cargo.lock is committed, as dist-check packaged it."""
    bindir = tmp_path / "bin"
    bindir.mkdir()
    log = tmp_path / "cargo.log"
    fake = bindir / "cargo"
    fake.write_text(f'#!/bin/sh\necho "$@" > "{log}"\n')
    fake.chmod(0o755)
    project = tmp_path / "project"
    project.mkdir()
    if lockfile:
        (project / "Cargo.lock").write_text("")
    result, _ = run_step(
        find_step(workflow, "pypi", "Publish to crates.io"),
        project,
        PATH=f"{bindir}{os.pathsep}{os.environ['PATH']}",
        CARGO_REGISTRY_TOKEN="test",  # noqa: S106 - a fixture value for a fake cargo
    )
    assert result.returncode == 0, result.stderr
    assert log.read_text().strip() == expected

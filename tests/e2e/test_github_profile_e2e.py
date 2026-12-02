"""The Rust and Go GitHub profiles, synced and released for real (#1847).

`rust-github-project` and `go-github-project` reuse the workflows `github-project` ships,
which now ask rhiza-task for the layer. Everything under `tests/api/` checks those
workflows' shell against fake tools; nothing there runs cargo, go, or the pinned CLI.
This module does: it syncs each profile's full bundle set into a scaffold, then runs the
release build job's own steps -- lifted out of `rhiza_release.yml`, with the pin that file
declares -- and the CI planner, on real toolchains.

A failure here is the first run of a downstream release going red, caught before any
consumer tags one.

Skips unless ``RHIZA_E2E=1`` and the layer's toolchain is on PATH. See `harness.py`.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess  # nosec B404 - runs the shipped workflow steps in a synced project
import sys
from dataclasses import replace
from pathlib import Path

import pytest
import yaml

from tests.e2e.harness import GATE_TIMEOUT_SECONDS, GO, RUST, Layer, Project, assemble, gate_env

pytestmark = [pytest.mark.e2e, pytest.mark.timeout(GATE_TIMEOUT_SECONDS)]

_ROOT = Path(__file__).resolve().parents[2]
_RELEASE = yaml.safe_load((_ROOT / ".github" / "workflows" / "rhiza_release.yml").read_text(encoding="utf-8"))
_BOOK = yaml.safe_load((_ROOT / ".github" / "workflows" / "rhiza_book.yml").read_text(encoding="utf-8"))
_CI = yaml.safe_load((_ROOT / ".github" / "workflows" / "rhiza_ci.yml").read_text(encoding="utf-8"))
_BUNDLES = yaml.safe_load((_ROOT / ".rhiza" / "template-bundles.yml").read_text(encoding="utf-8"))


def _profile_closure(profile: str) -> tuple[str, ...]:
    """Return every bundle a sync of a profile delivers, in a stable order.

    Args:
        profile: A profile in `.rhiza/template-bundles.yml`.

    Returns:
        The transitive ``requires`` closure of its bundles.
    """
    bundles = _BUNDLES["bundles"]
    seen: set[str] = set()
    queue = list(_BUNDLES["profiles"][profile]["bundles"])
    while queue:
        name = queue.pop()
        if name not in seen:
            seen.add(name)
            queue.extend(bundles[name].get("requires", []))
    return tuple(sorted(seen))


# The layer e2e suites' scaffolds, synced with the hosted profile's bundles instead of the
# local one's. Same code, same version, same toolchain requirements.
_PROFILES = {
    "rust-github-project": replace(
        RUST, name="rust-github", profile="rust-github-project", bundles=_profile_closure("rust-github-project")
    ),
    "go-github-project": replace(
        GO, name="go-github", profile="go-github-project", bundles=_profile_closure("go-github-project")
    ),
}


def _step(workflow: dict, job: str, name: str) -> dict:
    """Return a workflow step by name.

    Args:
        workflow: The parsed workflow.
        job: The job id.
        name: The step's ``name:``.

    Returns:
        The step.
    """
    return next(step for step in workflow["jobs"][job]["steps"] if step.get("name") == name)


def _run_step(project: Project, step: dict, **env: str) -> tuple[subprocess.CompletedProcess[str], dict[str, str]]:
    """Run a release step's shell in the project, with the workflow's own pin.

    Args:
        project: The synced, installed project.
        step: The workflow step.
        **env: Step environment beyond the pin.

    Returns:
        The completed process and the outputs the step wrote.
    """
    output = project.path.parent / f"{project.layer.name}-github-output"
    output.write_text("")
    result = subprocess.run(  # nosec B603 - bash running a checked-in step
        [shutil.which("bash") or "bash", "-e", "-o", "pipefail", "-c", step["run"]],
        cwd=project.path,
        env={
            **gate_env(),
            "RHIZA_TASK": _RELEASE["env"]["RHIZA_TASK"],
            "GITHUB_OUTPUT": str(output),
            "GITHUB_STEP_SUMMARY": str(project.path.parent / f"{project.layer.name}-summary.md"),
            **env,
        },
        capture_output=True,
        text=True,
        check=False,
        timeout=GATE_TIMEOUT_SECONDS,
    )
    outputs = dict(line.split("=", 1) for line in output.read_text().splitlines() if "=" in line)
    return result, outputs


def _report(result: subprocess.CompletedProcess[str]) -> str:
    """Return a step's whole output, for a failure message.

    Args:
        result: The completed step.

    Returns:
        Both streams.
    """
    return f"exit {result.returncode}\n--- stdout\n{result.stdout}\n--- stderr\n{result.stderr}"


# Underscored ids, so a CI job can select one profile with `-k rust_github_project`: a
# hyphenated name is not a valid `-k` expression.
@pytest.fixture(scope="module", params=sorted(_PROFILES), ids=lambda name: name.replace("-", "_"))
def project(request, root, tmp_path_factory, logger) -> Project:
    """Sync one profile's bundles onto its layer's scaffold, commit, tag and install it.

    Args:
        request: Carries the profile name.
        root: The rhiza repository root.
        tmp_path_factory: pytest's temporary-directory factory.
        logger: Test logger.

    Returns:
        The installed project.
    """
    layer: Layer = _PROFILES[request.param]
    return assemble(layer, root, tmp_path_factory.mktemp(f"e2e-{layer.name}"), logger)


def _language(project: Project) -> str:
    """Return the language layer a profile pairs with.

    Args:
        project: The synced project.

    Returns:
        ``rust`` or ``go``.
    """
    return project.layer.profile.split("-", 1)[0]


def test_the_profile_ships_the_hosted_workflows(project):
    """What makes it a GitHub profile rather than the local one."""
    workflows = {p.name for p in (project.path / ".github" / "workflows").glob("*.yml")}
    assert {"rhiza_ci.yml", "rhiza_codeql.yml", "rhiza_release.yml", "rhiza_weekly.yml"} <= workflows


def test_the_release_detects_the_layer_from_the_pinned_cli(project):
    """The real ``rhiza-task print layers`` on the synced project, through the release's step."""
    result, outputs = _run_step(project, _step(_RELEASE, "build", "Detect what the release builds"))
    assert result.returncode == 0, _report(result)
    language = _language(project)
    assert outputs["layer"] == language
    assert outputs["manifest"] == "true"
    assert outputs["builds"] == "true"
    assert outputs["buildable"] == "false", "a Rust or Go release must never reach the PyPI job"
    assert outputs["artifacts"] == ("true" if language == "rust" else "false")


def test_the_release_build_passes_strict(project):
    """``dist-check --strict``: crates packaged, or the module verified and built."""
    result, _ = _run_step(project, _step(_RELEASE, "build", "Build and validate distributions"))
    assert result.returncode == 0, _report(result)
    if _language(project) == "rust":
        assert sorted(p.name for p in (project.path / "dist").glob("*.crate")) == [
            f"demo-{project.layer.version}.crate"
        ]


def test_the_release_tag_check_passes_at_the_scaffold_version(project):
    """The tag the harness pushed is the version the project carries."""
    test_the_release_build_passes_strict(project)
    name = (
        "Verify built crates match the tag"
        if _language(project) == "rust"
        else "Verify the Go version constant matches the tag"
    )
    result, _ = _run_step(project, _step(_RELEASE, "build", name), TAG=f"v{project.layer.version}")
    assert result.returncode == 0, _report(result)


def test_the_release_tag_check_refuses_another_version(project):
    """The same step, on a tag the project was not bumped to."""
    test_the_release_build_passes_strict(project)
    name = (
        "Verify built crates match the tag"
        if _language(project) == "rust"
        else "Verify the Go version constant matches the tag"
    )
    result, _ = _run_step(project, _step(_RELEASE, "build", name), TAG="v9.9.9")
    assert result.returncode == 1, _report(result)


def test_the_release_sbom_describes_the_project(project):
    """``sbom --strict`` writes the CycloneDX document the release attests."""
    result, _ = _run_step(project, _step(_RELEASE, "build", "Generate SBOM (CycloneDX)"))
    assert result.returncode == 0, _report(result)
    document = json.loads((project.path / "sbom.cdx.json").read_text(encoding="utf-8"))
    assert document["bomFormat"] == "CycloneDX"
    component = document["metadata"]["component"]
    assert "demo" in component["name"]


def test_the_ci_planner_plans_the_layer(project):
    """The CI planner, on the layer the real CLI reports, with no Python metadata at all."""
    detect, outputs = _run_step(project, _step(_RELEASE, "build", "Detect what the release builds"))
    assert detect.returncode == 0, _report(detect)
    plan_step = next(s for s in _CI["jobs"]["generate-matrix"]["steps"] if s.get("id") == "plan")
    event = project.path.parent / f"{project.layer.name}-event.json"
    event.write_text("{}")
    output = project.path.parent / f"{project.layer.name}-plan-output"
    output.write_text("")
    result = subprocess.run(  # nosec B603 - the interpreter running a checked-in script
        [sys.executable, "-c", plan_step["run"]],
        cwd=project.path,
        env={
            **os.environ,
            "GITHUB_EVENT_PATH": str(event),
            "GITHUB_EVENT_NAME": "pull_request",
            "GITHUB_OUTPUT": str(output),
            "FULL_VALIDATION": "false",
            "LAYER": outputs["layer"],
            "VERSIONS": "",
            "PLATFORMS": '["ubuntu-latest"]',
            "TEST_RUNNER": "",
            "QUALITY_RUNNER": "",
        },
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, _report(result)
    plan = dict(line.split("=", 1) for line in output.read_text().splitlines())
    assert json.loads(plan["test_matrix"]) == [_language(project)]
    assert "lowest-deps" not in json.loads(plan["required_jobs"])


def test_the_book_builds_and_its_nav_resolves(project):
    """The book workflow's own build and nav-check steps, with no venv synced (#1857).

    ``book`` runs ``test`` first, in the layer's engine, then zensical through uvx. The
    root ``mkdocs.yml`` is the consumer's; this is the minimal one the workflow's own
    error message tells a consumer to write.
    """
    (project.path / "mkdocs.yml").write_text(
        "INHERIT: docs/mkdocs-base.yml\nsite_name: Demo\nnav:\n  - Home: index.md\n", encoding="utf-8"
    )
    detect, outputs = _run_step(project, _step(_BOOK, "build", "Detect the language layer"))
    assert detect.returncode == 0, _report(detect)
    assert outputs["layer"] == _language(project)
    build, _ = _run_step(project, _step(_BOOK, "build", "Make the book"))
    assert build.returncode == 0, _report(build)
    assert (project.path / "_book" / "index.html").is_file()
    nav, _ = _run_step(project, _step(_BOOK, "build", "Check every nav entry resolves in the built book"))
    assert nav.returncode == 0, _report(nav)

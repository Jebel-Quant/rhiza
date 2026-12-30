"""The release build job in every language layer (#1847).

Until #1847 the build job only knew Python: a Rust or Go project that synced the ``github``
bundle released with nothing built, nothing checked against the tag, and no SBOM. Worse, the
Python SBOM was wrong -- ``cyclonedx-py environment`` with no path describes the interpreter
it runs in, which under ``uvx`` is the tool's own environment, cyclonedx-bom included.

The job now asks rhiza-task which layer the project is, and calls the same two tasks in every
layer: ``dist-check --strict`` and ``sbom --strict``. The shell that is new here -- the layer
detection and the Rust and Go tag checks -- is lifted out of the workflow and run against
fixture projects, the way ``test_release_version_verification.py`` runs the Python checks, so
a rewrite that keeps the step names but breaks the logic still fails.
"""

from __future__ import annotations

import os
import shutil
import subprocess  # nosec B404 - running the workflow's own shell against fixture projects
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]
_BASH = shutil.which("bash")

_LIVE_WORKFLOW = _ROOT / ".github" / "workflows" / "rhiza_release.yml"
_BUNDLE_WORKFLOW = _ROOT / "bundles" / "github" / ".github" / "workflows" / "rhiza_release.yml"
_WORKFLOWS = [_LIVE_WORKFLOW, _BUNDLE_WORKFLOW]

_DETECT_STEP = "Detect what the release builds"
_CRATE_STEP = "Verify built crates match the tag"
_GO_STEP = "Verify the Go version constant matches the tag"
_SBOM_STEP = "Generate SBOM (CycloneDX)"


def _steps(workflow: Path) -> list[dict]:
    """Return the ``build`` job's steps.

    Args:
        workflow: The release workflow to read.

    Returns:
        The steps, in order.
    """
    return yaml.safe_load(workflow.read_text(encoding="utf-8"))["jobs"]["build"]["steps"]


def _step(workflow: Path, name: str) -> dict:
    """Return the single ``build`` step with this name.

    Args:
        workflow: The release workflow to read.
        name: The step's ``name:``.

    Returns:
        The step.
    """
    found = [step for step in _steps(workflow) if step.get("name") == name]
    assert len(found) == 1, f"{workflow.relative_to(_ROOT)}: expected one step named {name!r}, found {len(found)}"
    return found[0]


def _run(script: str, cwd: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    """Run a workflow step's shell the way Actions does: ``bash -e``.

    Args:
        script: The step's ``run:`` text.
        cwd: The fixture project.
        env: Variables layered over the current environment.

    Returns:
        The completed process.
    """
    assert _BASH is not None, "bash is required to run the workflow's shell"
    return subprocess.run(  # nosec B603
        [_BASH, "-e", "-c", script],
        cwd=cwd,
        env={**os.environ, **env},
        capture_output=True,
        text=True,
        check=False,
    )


class TestBothCopiesAgree:
    """The live workflow and the bundle copy run the same build job."""

    @pytest.mark.parametrize("name", [_DETECT_STEP, _CRATE_STEP, _GO_STEP, _SBOM_STEP])
    def test_the_step_is_identical(self, name: str) -> None:
        """A fix made in one copy only would release the two differently.

        Args:
            name: The step to compare.
        """
        assert _step(_LIVE_WORKFLOW, name) == _step(_BUNDLE_WORKFLOW, name)


class TestLayerDetection:
    """The detection step asks rhiza-task, then derives what the rest of the job does."""

    @pytest.fixture
    def detect(self, tmp_path: Path):
        """Run the detection step with a fake ``uvx`` that reports a given layer.

        Args:
            tmp_path: pytest's temporary directory.

        Returns:
            A function taking the reported layer and the files to create, returning the
            process and the outputs it wrote.
        """
        script = _step(_LIVE_WORKFLOW, _DETECT_STEP)["run"]
        bindir = tmp_path / "bin"
        bindir.mkdir()
        project = tmp_path / "project"
        project.mkdir()

        def run(layer: str, files: dict[str, str]) -> tuple[subprocess.CompletedProcess[str], dict[str, str]]:
            """Write the fake uvx and the project files, then run the step."""
            fake = bindir / "uvx"
            fake.write_text(f'#!/bin/sh\n[ "$2 $3" = "print layers" ] || exit 9\necho "{layer}"\n')
            fake.chmod(0o755)
            for name, content in files.items():
                (project / name).write_text(content)
            output = tmp_path / "github_output"
            output.write_text("")
            result = _run(
                script,
                project,
                {"PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}", "GITHUB_OUTPUT": str(output)},
            )
            outputs = dict(line.split("=", 1) for line in output.read_text().splitlines() if line)
            return result, outputs

        return run

    def test_a_python_package_builds_publishes_and_attests(self, detect) -> None:
        """A ``[build-system]`` is what makes a Python project a distribution."""
        result, out = detect("python", {"pyproject.toml": "[project]\nname = 'a'\n[build-system]\nrequires = []\n"})
        assert result.returncode == 0, result.stdout + result.stderr
        assert out == {
            "layer": "python",
            "manifest": "true",
            "builds": "true",
            "buildable": "true",
            "artifacts": "true",
        }

    def test_a_virtual_python_project_still_gets_an_sbom(self, detect) -> None:
        """No ``[build-system]``: nothing to build, but its dependencies are still described."""
        result, out = detect("python", {"pyproject.toml": "[project]\nname = 'a'\n"})
        assert result.returncode == 0, result.stdout + result.stderr
        assert out == {
            "layer": "python",
            "manifest": "true",
            "builds": "false",
            "buildable": "false",
            "artifacts": "false",
        }

    def test_a_crate_builds_and_attests_but_never_reaches_pypi(self, detect) -> None:
        """``buildable`` gates the PyPI job, so a Rust project must never set it."""
        result, out = detect("rust", {"Cargo.toml": "[package]\nname = 'a'\n"})
        assert result.returncode == 0, result.stdout + result.stderr
        assert out == {"layer": "rust", "manifest": "true", "builds": "true", "buildable": "false", "artifacts": "true"}

    def test_a_rust_project_with_a_pyproject_is_still_not_a_python_distribution(self, detect) -> None:
        """The layer decides, not whichever manifest happens to be present."""
        result, out = detect(
            "rust",
            {"Cargo.toml": "[package]\nname = 'a'\n", "pyproject.toml": "[build-system]\nrequires = []\n"},
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert out["buildable"] == "false"

    def test_a_go_module_is_verified_but_has_nothing_to_attach(self, detect) -> None:
        """A Go module is served from its tag; dist/ stays empty."""
        result, out = detect("go", {"go.mod": "module example.com/a\n"})
        assert result.returncode == 0, result.stdout + result.stderr
        assert out == {"layer": "go", "manifest": "true", "builds": "true", "buildable": "false", "artifacts": "false"}

    def test_no_manifest_means_no_build_and_no_sbom(self, detect) -> None:
        """A repository with no manifest releases notes only, as it did before #1847."""
        result, out = detect("python", {})
        assert result.returncode == 0, result.stdout + result.stderr
        assert out["manifest"] == "false"
        assert out["builds"] == "false"

    @pytest.mark.parametrize("layers", ["python rust", "", "java"])
    def test_anything_but_one_known_layer_fails_closed(self, detect, layers: str) -> None:
        """Two layers, none, or an unknown one: guessing would release the wrong thing.

        Args:
            detect: The fixture running the detection step.
            layers: What the fake rhiza-task reports.
        """
        result, _ = detect(layers, {})
        assert result.returncode == 1
        assert "::error::Expected exactly one language layer" in result.stdout


class TestCrateVersions:
    """Every crate dist-check packaged must carry the tag's version."""

    @pytest.fixture
    def check(self, tmp_path: Path):
        """Run the crate check against a dist/ holding the given files.

        Args:
            tmp_path: pytest's temporary directory.

        Returns:
            A function taking crate filenames and a tag, returning the completed process.
        """
        script = _step(_LIVE_WORKFLOW, _CRATE_STEP)["run"]

        def run(crates: list[str], tag: str) -> subprocess.CompletedProcess[str]:
            """Create the crate files, then run the step."""
            dist = tmp_path / "dist"
            dist.mkdir(exist_ok=True)
            for crate in crates:
                (dist / crate).write_bytes(b"")
            return _run(script, tmp_path, {"TAG": tag})

        return run

    def test_crates_at_the_tag_version_pass(self, check) -> None:
        """A workspace's crates, hyphenated names and a pre-release included."""
        result = check(["my-crate-1.2.3-rc.1.crate", "core-1.2.3-rc.1.crate"], "v1.2.3-rc.1")
        assert result.returncode == 0, result.stdout + result.stderr

    def test_one_stale_crate_fails(self, check) -> None:
        """A workspace member nobody bumped is the failure this exists for."""
        result = check(["a-1.2.3.crate", "b-1.2.2.crate"], "v1.2.3")
        assert result.returncode == 1
        assert "::error::b-1.2.2.crate does not carry the release version 1.2.3" in result.stdout

    def test_a_version_that_only_ends_the_same_fails(self, check) -> None:
        """``11.2.3`` is not ``1.2.3``: the match is anchored at the name's hyphen."""
        result = check(["a-11.2.3.crate"], "v1.2.3")
        assert result.returncode == 1

    def test_an_empty_dist_fails(self, check) -> None:
        """Nothing packaged must not read as nothing wrong."""
        result = check([], "v1.2.3")
        assert result.returncode == 1
        assert "::error::dist-check produced no crate" in result.stdout


class TestGoVersionConstant:
    """go-core's ``internal/version/version.go`` must hold the tag's version."""

    @pytest.fixture
    def check(self, tmp_path: Path):
        """Run the Go check against a copy of go-core's version.go holding a given value.

        Args:
            tmp_path: pytest's temporary directory.

        Returns:
            A function taking the constant's value and a tag, returning the completed process.
        """
        script = _step(_LIVE_WORKFLOW, _GO_STEP)["run"]
        shipped = (_ROOT / "bundles" / "go-core" / "internal" / "version" / "version.go").read_text(encoding="utf-8")
        assert 'const Version = "0.0.0"' in shipped, "the fixture rewrites go-core's shipped constant"

        def run(value: str, tag: str) -> subprocess.CompletedProcess[str]:
            """Write version.go with this value, then run the step."""
            target = tmp_path / "internal" / "version" / "version.go"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(shipped.replace('"0.0.0"', f'"{value}"'), encoding="utf-8")
            return _run(script, tmp_path, {"TAG": tag})

        return run

    def test_a_matching_constant_passes(self, check) -> None:
        """The release flow rewrote the constant and tagged in one commit."""
        result = check("1.2.3", "v1.2.3")
        assert result.returncode == 0, result.stdout + result.stderr

    def test_a_stale_constant_fails(self, check) -> None:
        """A tag pushed by hand, without the bump."""
        result = check("1.2.2", "v1.2.3")
        assert result.returncode == 1
        assert '::error::internal/version/version.go does not hold Version = "1.2.3"' in result.stdout

    def test_dots_are_not_wildcards(self, check) -> None:
        """``1x2x3`` must not match ``1.2.3`` through an unescaped regex dot."""
        result = check("1x2x3", "v1.2.3")
        assert result.returncode == 1


class TestTheTasksDoTheWork:
    """The build job calls rhiza-task, not the tools, so every layer gets the same contract."""

    @pytest.mark.parametrize("workflow", _WORKFLOWS, ids=lambda p: str(p.relative_to(_ROOT)))
    def test_the_sbom_comes_from_the_strict_task(self, workflow: Path) -> None:
        """``sbom --strict``: a skipped SBOM must not be attested as a pass.

        Args:
            workflow: The release workflow to read.
        """
        step = _step(workflow, _SBOM_STEP)
        assert step["run"].strip() == 'uvx "$RHIZA_TASK" sbom --strict'
        assert step["if"] == "steps.buildable.outputs.manifest == 'true'"

    @pytest.mark.parametrize("workflow", _WORKFLOWS, ids=lambda p: str(p.relative_to(_ROOT)))
    def test_no_step_runs_cyclonedx_py_itself(self, workflow: Path) -> None:
        """The bare call described uvx's tool environment rather than the project.

        Args:
            workflow: The release workflow to read.
        """
        offenders = [s.get("name") for s in _steps(workflow) if "cyclonedx-py" in s.get("run", "")]
        assert not offenders, f"{offenders} generate an SBOM outside the `sbom` task"

    @pytest.mark.parametrize("workflow", _WORKFLOWS, ids=lambda p: str(p.relative_to(_ROOT)))
    @pytest.mark.parametrize(
        ("name", "layer"),
        [("Install the Rust toolchain", "rust"), ("Install the cargo subcommands", "rust"), ("Install Go", "go")],
    )
    def test_toolchains_are_installed_only_for_their_layer(self, workflow: Path, name: str, layer: str) -> None:
        """A Python release must not spend minutes installing cargo or go.

        Args:
            workflow: The release workflow to read.
            name: The toolchain step.
            layer: The layer it belongs to.
        """
        step = _step(workflow, name)
        assert step["if"] == f"steps.buildable.outputs.layer == '{layer}'"
        if "cache" in step["with"]:
            assert step["with"]["cache"] is False, "a tag-triggered job must not restore a cache a PR run wrote"

    @pytest.mark.parametrize("workflow", _WORKFLOWS, ids=lambda p: str(p.relative_to(_ROOT)))
    def test_toolchains_come_before_the_tasks_that_need_them(self, workflow: Path) -> None:
        """``dist-check`` and ``sbom`` run the toolchain; it must already be there.

        Args:
            workflow: The release workflow to read.
        """
        names = [s.get("name") for s in _steps(workflow)]
        detect = names.index(_DETECT_STEP)
        build = names.index("Build and validate distributions")
        for toolchain in ("Install the Rust toolchain", "Install the cargo subcommands", "Install Go"):
            assert detect < names.index(toolchain) < build
        assert build < names.index(_SBOM_STEP)


class TestDraftReleaseArtifacts:
    """The draft release downloads exactly what the build uploaded, and fails without it (#2103).

    The SBOM download had ``continue-on-error``, because a repository without a manifest has
    no SBOM. It also hid a real failure: the release went out without its SBOM. A condition
    that matches the upload's covers the first case and lets the second fail.
    """

    @pytest.mark.parametrize("workflow", _WORKFLOWS, ids=lambda p: p.relative_to(_ROOT).parts[0])
    @pytest.mark.parametrize(("artifact", "output"), [("sbom", "manifest"), ("dist", "artifacts")])
    def test_a_download_runs_when_the_upload_did_and_can_fail(self, workflow: Path, artifact: str, output: str) -> None:
        """Both steps hang on the same output of the detection step, and nothing hides an error.

        Args:
            workflow: The release workflow to read.
            artifact: The artifact's name.
            output: The detection step's output that decides whether it exists.
        """
        jobs = yaml.safe_load(workflow.read_text(encoding="utf-8"))["jobs"]

        def step_for(job: str, action: str) -> dict:
            """Return the job's one step that passes this artifact to the action."""
            steps = [s for s in jobs[job]["steps"] if s.get("uses", "").startswith(f"actions/{action}@")]
            (found,) = [s for s in steps if s["with"]["name"] == artifact]
            return found

        assert step_for("build", "upload-artifact")["if"] == f"steps.buildable.outputs.{output} == 'true'"
        assert jobs["build"]["outputs"].get(output) == f"${{{{ steps.buildable.outputs.{output} }}}}"
        download = step_for("draft-release", "download-artifact")
        assert download.get("if") == f"needs.build.outputs.{output} == 'true'"
        assert "continue-on-error" not in download
        assert "continue-on-error" not in jobs["draft-release"]

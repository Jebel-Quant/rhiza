"""GitLab's release in every language layer (#1856).

``release:build`` sources ``rhiza_toolchain.sh`` and runs
``.gitlab/scripts/rhiza_release_build.sh``, which does what GitHub's ``rhiza_release.yml``
build job does: the version checked against the tag, ``dist-check --strict`` and
``sbom --strict``, in whichever layer rhiza-task reports. Only a Python wheel or sdist
reaches ``release:pypi``.

The script runs for real here, against fixture projects and fake ``uvx`` and ``uv``:
the fake ``uvx`` stands in for rhiza-task's ``dist-check`` and ``sbom``, writing the files
a test names; the fake ``uv`` hands its ``python3`` calls to this interpreter, which has
``packaging``. So the version checks themselves -- the part that decides whether a release
goes out -- are the shipped shell, not a copy of it.
"""

from __future__ import annotations

import shutil
import subprocess  # nosec B404 - runs the shipped script against fake tools
import sys
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT = _ROOT / "bundles/gitlab/.gitlab/scripts/rhiza_release_build.sh"
_RELEASE = _ROOT / "bundles/gitlab/.gitlab/workflows/rhiza_release.yml"

# `uvx <pin> <task> ...`: logs the task; dist-check writes $FAKE_DIST's files into dist/,
# sbom writes sbom.cdx.json.
_FAKE_UVX = """#!/bin/sh
echo "$2" >> "$FAKE_LOG"
case "$2" in
  dist-check) for f in $FAKE_DIST; do : > "dist/$f"; done ;;
  sbom) echo '{}' > sbom.cdx.json ;;
  *) echo "unexpected uvx call: $*" >&2; exit 2 ;;
esac
"""

# `uv python install`, `uv sync`: nothing. `uv version --short`: $FAKE_VERSION.
# `uv run ... python3 ARGS`: this interpreter with ARGS.
_FAKE_UV = """#!/bin/sh
case "$1" in
  python|sync) exit 0 ;;
  version) echo "$FAKE_VERSION"; exit 0 ;;
  run)
    while [ $# -gt 0 ] && [ "$1" != python3 ]; do shift; done
    shift
    exec "$REAL_PYTHON" "$@" ;;
esac
echo "unexpected uv call: $*" >&2; exit 2
"""

_WRITTEN = '[project]\nname = "demo"\nversion = "{version}"\n\n[build-system]\nrequires = ["hatchling"]\n'
_DYNAMIC = '[project]\nname = "demo"\ndynamic = ["version"]\n\n[build-system]\nrequires = ["hatchling"]\n'


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """A project folder and a bin folder of fakes beside it.

    Args:
        tmp_path: pytest's temporary directory.

    Returns:
        The project folder.
    """
    root = tmp_path / "project"
    root.mkdir()
    (root / ".python-version").write_text("3.12\n")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name, body in (("uvx", _FAKE_UVX), ("uv", _FAKE_UV)):
        (bin_dir / name).write_text(body)
        (bin_dir / name).chmod(0o755)
    for tool in ("cat", "grep", "mkdir", "basename", "dirname"):
        found = shutil.which(tool)
        if found is None:
            pytest.skip(f"{tool} is not available")
        (bin_dir / tool).symlink_to(found)
    return root


def _build(project: Path, layer: str, tag: str = "v1.2.3", dist: str = "", version: str = ""):
    """Run the shipped release build in a bash that sees only the fakes.

    Args:
        project: The fixture project.
        layer: RHIZA_LAYER, as rhiza_toolchain.sh would export it.
        tag: CI_COMMIT_TAG.
        dist: Space-separated file names the fake dist-check writes into dist/.
        version: What the fake ``uv version --short`` reports.

    Returns:
        The completed process, with ``tasks``: the rhiza-task tasks run, in order.
    """
    log = project.parent / "uvx.log"
    env = {
        "PATH": str(project.parent / "bin"),
        "HOME": str(project),
        "CI_COMMIT_TAG": tag,
        "RHIZA_TASK": "rhiza-task@9.9.9",
        "RHIZA_LAYER": layer,
        "FAKE_DIST": dist,
        "FAKE_VERSION": version,
        "FAKE_LOG": str(log),
        "REAL_PYTHON": sys.executable,
    }
    result = subprocess.run(  # nosec B603 - bash running the checked-in script
        [shutil.which("bash") or "/bin/bash", str(_SCRIPT)],
        cwd=project,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    result.tasks = log.read_text().split() if log.exists() else []  # type: ignore[attr-defined]
    return result


class TestWiring:
    """The job installs the layer's toolchain, then runs the script; PyPI gets only Python."""

    def _jobs(self) -> dict:
        """Parse the release pipeline.

        Returns:
            Its jobs.
        """
        return yaml.safe_load(_RELEASE.read_text(encoding="utf-8"))

    def test_the_build_sources_the_toolchain_then_runs_the_script(self):
        """Without the toolchain, cargo or go is missing; without RHIZA_LAYER the script refuses."""
        job = self._jobs()["release:build"]
        assert "source .gitlab/scripts/rhiza_toolchain.sh" in job["before_script"]
        assert "bash .gitlab/scripts/rhiza_release_build.sh" in job["script"]
        assert "RHIZA_TASK" in self._jobs()["variables"]

    def test_the_sbom_is_kept(self):
        """The SBOM is written in every layer and must outlive the job."""
        assert "sbom.cdx.json" in self._jobs()["release:build"]["artifacts"]["paths"]

    def test_pypi_needs_a_pyproject(self):
        """Its before_script reads .python-version, which a Rust or Go project lacks."""
        rule = self._jobs()["release:pypi"]["rules"][0]
        assert rule["exists"] == ["pyproject.toml"]

    def test_pypi_uploads_only_wheels_and_sdists(self):
        """A crate in dist/ must never reach twine."""
        script = "\n".join(self._jobs()["release:pypi"]["script"])
        assert "dist/*.whl dist/*.tar.gz" in script
        assert "dist/*\n" not in script


class TestPython:
    """The checks GitLab's Python release always made, now in the script."""

    def test_a_written_version_matching_the_tag_builds(self, project):
        """The ordinary release: version, build, distribution version, SBOM."""
        (project / "pyproject.toml").write_text(_WRITTEN.format(version="1.2.3"))
        result = _build(project, "python", dist="demo-1.2.3-py3-none-any.whl demo-1.2.3.tar.gz", version="1.2.3")
        assert result.returncode == 0, result.stderr
        assert result.tasks == ["dist-check", "sbom"]

    def test_a_written_version_differing_from_the_tag_fails(self, project):
        """Checked before anything is built."""
        (project / "pyproject.toml").write_text(_WRITTEN.format(version="1.2.2"))
        result = _build(project, "python", version="1.2.2")
        assert result.returncode == 1
        assert "Version mismatch" in result.stderr
        assert result.tasks == []

    def test_a_prerelease_tag_is_compared_normalized(self, project):
        """``v1.2.3-beta.1`` is PEP 440's ``1.2.3b1``."""
        (project / "pyproject.toml").write_text(_WRITTEN.format(version="1.2.3b1"))
        result = _build(project, "python", tag="v1.2.3-beta.1", dist="demo-1.2.3b1.tar.gz", version="1.2.3b1")
        assert result.returncode == 0, result.stderr

    def test_a_dynamic_version_is_checked_on_the_distribution(self, project):
        """A shallow clone builds a dev version; that must fail the release."""
        (project / "pyproject.toml").write_text(_DYNAMIC)
        result = _build(project, "python", dist="demo-0.1.dev1+gabc-py3-none-any.whl")
        assert result.returncode == 1
        assert "does not carry the release version 1.2.3" in result.stdout

    def test_a_dynamic_version_carrying_the_tag_builds(self, project):
        """No written number to compare, so the distribution is what's checked."""
        (project / "pyproject.toml").write_text(_DYNAMIC)
        assert _build(project, "python", dist="demo-1.2.3-py3-none-any.whl").returncode == 0

    def test_no_build_system_builds_nothing_but_still_describes(self, project):
        """An application with no distribution still gets an SBOM."""
        (project / "pyproject.toml").write_text('[project]\nname = "demo"\nversion = "1.2.3"\n')
        result = _build(project, "python", version="1.2.3")
        assert result.returncode == 0, result.stderr
        assert result.tasks == ["sbom"]


class TestRust:
    """Every packaged crate carries the tag's version."""

    def test_matching_crates_pass(self, project):
        """A workspace: every publishable crate is checked, not just the root."""
        (project / "Cargo.toml").write_text("[workspace]\n")
        result = _build(project, "rust", dist="demo-1.2.3.crate demo-macros-1.2.3.crate")
        assert result.returncode == 0, result.stderr
        assert result.tasks == ["dist-check", "sbom"]

    def test_a_crate_at_another_version_fails(self, project):
        """Cargo.toml was not bumped before tagging."""
        (project / "Cargo.toml").write_text("[package]\n")
        result = _build(project, "rust", dist="demo-1.2.3.crate demo-macros-1.2.2.crate")
        assert result.returncode == 1
        assert "demo-macros-1.2.2.crate does not carry the release version 1.2.3" in result.stderr
        assert "sbom" not in result.tasks

    def test_no_crate_fails(self, project):
        """Nothing packaged means nothing was verified."""
        (project / "Cargo.toml").write_text("[package]\n")
        result = _build(project, "rust")
        assert result.returncode == 1
        assert "no crate" in result.stderr


class TestGo:
    """The module is verified; internal/version/version.go carries the tag."""

    def _version_go(self, project: Path, version: str) -> None:
        """Write go-core's version file.

        Args:
            project: The fixture project.
            version: The constant's value.
        """
        target = project / "internal/version/version.go"
        target.parent.mkdir(parents=True)
        target.write_text(f'package version\n\nconst Version = "{version}"\n')

    def test_a_matching_version_constant_passes(self, project):
        """And dist/ stays empty: a Go module is served from its tag."""
        (project / "go.mod").write_text("module demo\n\ngo 1.23\n")
        self._version_go(project, "1.2.3")
        result = _build(project, "go")
        assert result.returncode == 0, result.stderr
        assert result.tasks == ["dist-check", "sbom"]
        assert list((project / "dist").iterdir()) == []

    def test_a_stale_version_constant_fails(self, project):
        """The release flow forgot to rewrite it."""
        (project / "go.mod").write_text("module demo\n\ngo 1.23\n")
        self._version_go(project, "1.2.2")
        result = _build(project, "go")
        assert result.returncode == 1
        assert 'does not hold Version = "1.2.3"' in result.stderr

    def test_a_dot_in_the_version_is_not_a_wildcard(self, project):
        """``1x2x3`` must not pass for ``1.2.3``."""
        (project / "go.mod").write_text("module demo\n\ngo 1.23\n")
        self._version_go(project, "1x2x3")
        assert _build(project, "go").returncode == 1

    def test_no_version_file_has_nothing_to_compare(self, project):
        """A project that deleted it still releases."""
        (project / "go.mod").write_text("module demo\n\ngo 1.23\n")
        assert _build(project, "go").returncode == 0


class TestLayers:
    """What the script does before it knows anything about the project."""

    @pytest.mark.parametrize(
        ("layer", "manifest"), [("python", "pyproject.toml"), ("rust", "Cargo.toml"), ("go", "go.mod")]
    )
    def test_no_manifest_builds_and_describes_nothing(self, project, layer, manifest):
        """As on GitHub: nothing to build and nothing for an SBOM to describe."""
        result = _build(project, layer)
        assert result.returncode == 0, result.stderr
        assert f"No {manifest}" in result.stdout
        assert result.tasks == []

    @pytest.mark.parametrize("layer", ["", "python rust", "java"])
    def test_anything_but_one_known_layer_fails(self, project, layer):
        """Guessing would release one language's artifacts with another's checks."""
        result = _build(project, layer)
        assert result.returncode == 1
        assert result.tasks == []

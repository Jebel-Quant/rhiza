"""The GitLab toolchain script and every gate, inside the image GitLab jobs run on (#1856).

`tests/bundles/test_gitlab_layers.py` checks the script's decisions against fake tools. This
module runs it for real: it syncs each layer plus the `gitlab` bundle into a scaffold,
mounts the scaffold into `$UV_IMAGE` -- the image every GitLab job uses, read from the
shipped `.gitlab-ci.yml` -- sources `.gitlab/scripts/rhiza_toolchain.sh` exactly as a job's
`before_script` does, and runs every gate with `--strict`.

So a rustup or go.dev change that breaks the verified download, or a gate that needs a tool
the image lacks, fails here rather than in a consumer's first GitLab pipeline. No GitLab
host is involved: the jobs' `script:` lines are plain shell in that image. The tag pipeline's
`release:build` runs last, against the scaffold's own tag.

Skips unless ``RHIZA_E2E=1``, the layer's toolchain is on PATH (the harness installs the
scaffold on the host first) and a Docker daemon answers.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess  # nosec B404 - runs docker against a synced scaffold
from dataclasses import replace
from pathlib import Path

import pytest
import yaml

from tests.e2e.harness import GATE_TIMEOUT_SECONDS, GO, RUST, Layer, Project, assemble

pytestmark = [pytest.mark.e2e, pytest.mark.timeout(GATE_TIMEOUT_SECONDS)]

_ROOT = Path(__file__).resolve().parents[2]
_GITLAB_CI = yaml.safe_load((_ROOT / "bundles/gitlab/.gitlab-ci.yml").read_text(encoding="utf-8"))
_UV_IMAGE = _GITLAB_CI["variables"]["UV_IMAGE"]
_RHIZA_TASK = yaml.safe_load(
    (_ROOT / "bundles/gitlab-tests/.gitlab/workflows/rhiza_ci.yml").read_text(encoding="utf-8")
)["variables"]["RHIZA_TASK"]

# Every gate a GitLab merge request runs, strict where the pipeline is strict.
_GATES = ("test", "typecheck", "deps", "fmt", "docs-coverage", "security", "license", "dist-check")
_STATUS = re.compile(r"^GATE (\S+) exit=(\d+)\b", re.M)

# Mirrors a job: source the script, then each gate. Caches go under the mounted project's
# .cache/, as `.gitlab-ci.yml` arranges, so the container leaves nothing outside it.
_JOB = """
set -u
git config --global --add safe.directory '*'
source .gitlab/scripts/rhiza_toolchain.sh || { echo "GATE toolchain exit=1"; exit 0; }
echo "GATE toolchain exit=0 layer=$RHIZA_LAYER"
for gate in @GATES@; do
  uvx "$RHIZA_TASK" "$gate" --strict > ".cache/gate-$gate.log" 2>&1
  echo "GATE $gate exit=$?"
done
# release:build, as a tag pipeline runs it: real dist-check and sbom in the image.
CI_COMMIT_TAG="v@VERSION@" bash .gitlab/scripts/rhiza_release_build.sh > .cache/gate-release.log 2>&1
echo "GATE release exit=$?"
"""


def _docker() -> str:
    """Return the docker CLI, or skip when no daemon answers.

    Returns:
        The docker executable.
    """
    docker = shutil.which("docker")
    if docker is None:
        pytest.skip("docker is not installed")
    probe = subprocess.run([docker, "info"], capture_output=True, check=False, timeout=60)  # nosec B603
    if probe.returncode != 0:
        pytest.skip("no Docker daemon is reachable")
    return docker


_LAYERS = {layer.name: replace(layer, bundles=(*layer.bundles, "gitlab")) for layer in (RUST, GO)}


@pytest.fixture(scope="module", params=sorted(_LAYERS))
def run(request, root, tmp_path_factory, logger) -> tuple[Project, dict[str, int]]:
    """Assemble one layer's scaffold and run the GitLab job inside `$UV_IMAGE`.

    Args:
        request: Carries the layer name.
        root: The rhiza repository root.
        tmp_path_factory: pytest's temporary-directory factory.
        logger: Test logger.

    Returns:
        The project and each gate's exit status, keyed by gate.
    """
    docker = _docker()
    layer: Layer = _LAYERS[request.param]
    project = assemble(layer, root, tmp_path_factory.mktemp(f"e2e-gitlab-{layer.name}"), logger)
    # The host install leaves host binaries (golangci-lint, cargo subcommands) in the tree;
    # a GitLab checkout would not have them, and they cannot run in a Linux container.
    for leftover in ("bin", ".cache", "target"):
        shutil.rmtree(project.path / leftover, ignore_errors=True)
    (project.path / ".cache" / "home").mkdir(parents=True)
    workdir = "/builds/project"
    result = subprocess.run(  # nosec B603 - docker running the checked-in script on a scaffold
        [
            docker,
            "run",
            "--rm",
            "--user",
            f"{os.getuid()}:{os.getgid()}",
            "-v",
            f"{project.path}:{workdir}",
            "-w",
            workdir,
            "-e",
            f"CI_PROJECT_DIR={workdir}",
            "-e",
            f"HOME={workdir}/.cache/home",
            "-e",
            f"UV_CACHE_DIR={workdir}/.cache/uv",
            "-e",
            f"UV_PYTHON_INSTALL_DIR={workdir}/.cache/uv-python",
            "-e",
            f"RHIZA_TASK={_RHIZA_TASK}",
            _UV_IMAGE,
            "bash",
            "-c",
            _JOB.replace("@GATES@", " ".join(_GATES)).replace("@VERSION@", layer.version),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=GATE_TIMEOUT_SECONDS,
    )
    logger.info("docker stdout:\n%s\nstderr:\n%s", result.stdout, result.stderr[-4000:])
    statuses = {gate: int(code) for gate, code in _STATUS.findall(result.stdout)}
    assert "toolchain" in statuses, f"the job never reached the toolchain step:\n{result.stderr[-4000:]}"
    return project, statuses


def _log(project: Project, gate: str) -> str:
    """Return a gate's captured output, for a failure message.

    Args:
        project: The scaffold.
        gate: The gate.

    Returns:
        The tail of its log.
    """
    path = project.path / ".cache" / f"gate-{gate}.log"
    return path.read_text(encoding="utf-8", errors="replace")[-4000:] if path.exists() else "(no log)"


def test_the_script_installs_the_layer_toolchain(run):
    """Sourcing the shipped script inside `$UV_IMAGE` succeeds and reports the layer."""
    _, statuses = run
    assert statuses["toolchain"] == 0


@pytest.mark.parametrize("gate", _GATES)
def test_every_gate_passes_strict_in_the_gitlab_image(run, gate):
    """What a GitLab merge request runs, on the image it runs on.

    Args:
        run: The project and gate statuses.
        gate: The gate.
    """
    project, statuses = run
    assert gate in statuses, f"{gate} never ran"
    assert statuses[gate] == 0, _log(project, gate)


def test_the_release_build_passes_in_the_gitlab_image(run):
    """release:build's script, with the toolchain sourced: dist-check, version check and SBOM.

    Args:
        run: The project and gate statuses.
    """
    project, statuses = run
    assert statuses.get("release") == 0, _log(project, "release")
    assert (project.path / "sbom.cdx.json").is_file(), "the release wrote no SBOM"

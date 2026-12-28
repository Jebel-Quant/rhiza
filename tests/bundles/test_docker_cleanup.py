"""The Dockerfile's cleanup step keeps package metadata and reports its own failures (#2036).

The step deleted every ``*.dist-info`` to shrink the image. Trivy identifies installed Python
packages by that metadata, so ``rhiza_docker.yml`` scanned the image and passed without seeing
one of them, and ``importlib.metadata`` raised ``PackageNotFoundError`` at run time. A
``|| true`` in the middle of the same ``&&`` chain hid the failure of any command before it.

Both tests run the shipped shell against a scratch tree standing in for ``/app``.
"""

from __future__ import annotations

import os
import shutil
import subprocess  # nosec B404 - runs the shipped Dockerfile's own shell in a scratch folder
from pathlib import Path

import pytest

_DOCKERFILE = Path(__file__).resolve().parents[2] / "bundles" / "docker" / "docker" / "Dockerfile"
_SH = shutil.which("sh")

pytestmark = pytest.mark.skipif(_SH is None, reason="sh not available")


def _cleanup_script() -> str:
    """Return the shell of the one RUN instruction that removes the source tree."""
    text = _DOCKERFILE.read_text(encoding="utf-8").replace("\\\n", " ")
    scripts = [line.removeprefix("RUN ") for line in text.splitlines() if line.startswith("RUN rm -rf ./src/")]
    assert len(scripts) == 1, f"expected one cleanup step in {_DOCKERFILE.name}, found {len(scripts)}"
    return scripts[0]


def _run_cleanup(app: Path, path: str) -> subprocess.CompletedProcess[str]:
    """Run the cleanup step with *app* in place of ``/app``.

    Args:
        app: The scratch folder.
        path: The ``PATH`` to run with.

    Returns:
        The finished process.
    """
    return subprocess.run(  # nosec B603
        [str(_SH), "-c", _cleanup_script().replace("/app/", f"{app}/")],
        cwd=app,
        env={"HOME": str(app / "home"), "PATH": path},
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.fixture
def app(tmp_path: Path) -> Path:
    """Build a virtual environment holding one package, its metadata and its caches."""
    site = tmp_path / ".venv" / "lib" / "python3.12" / "site-packages"
    for name in ("demo/__pycache__/a.pyc", "demo/sub/__pycache__/b.pyc", "demo/__init__.py"):
        (site / name).parent.mkdir(parents=True, exist_ok=True)
        (site / name).touch()
    for folder in ("demo-1.0.dist-info", "old-1.0.egg-info"):
        (site / folder).mkdir()
        (site / folder / "METADATA").touch()
    (tmp_path / "src").mkdir()
    return tmp_path


def test_the_cleanup_keeps_package_metadata(app: Path) -> None:
    """Caches and sources go; what identifies an installed package stays."""
    result = _run_cleanup(app, os.environ["PATH"])
    assert result.returncode == 0, result.stderr
    left = {path.parent.name + "/" + path.name for path in app.rglob("*") if path.is_file()}
    assert left == {"demo/__init__.py", "demo-1.0.dist-info/METADATA", "old-1.0.egg-info/METADATA"}
    assert not (app / "src").exists()


def test_a_failing_command_fails_the_build(app: Path) -> None:
    """With an ``rm`` that fails, the step must fail too rather than carry on."""
    stub = app / "stub" / "rm"
    stub.parent.mkdir()
    stub.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    stub.chmod(0o755)
    assert _run_cleanup(app, f"{stub.parent}{os.pathsep}{os.environ['PATH']}").returncode != 0

"""The GitLab pipeline in every language layer (#1856).

GitLab picks a job's image when it creates the pipeline, before any job can ask which
language the project is. So every job runs on ``$UV_IMAGE`` and sources
``.gitlab/scripts/rhiza_toolchain.sh`` first, which asks the pinned rhiza-task for the
layer and installs Rust or Go from checksum-verified downloads.

Three things are pinned here:

- the wiring: every job that runs a rhiza-task gate sources the script before anything
  else, and only Python projects get the interpreter matrix and pip-audit;
- the script's decisions, run for real with a fake ``uvx`` and ``curl`` on PATH: which
  layer it accepts, which Go release it resolves, and that a download whose checksum does
  not match never runs;
- the cache, so a toolchain is installed once per cache key rather than once per job.

The script installing real toolchains and every gate passing inside ``$UV_IMAGE`` is
``tests/e2e/test_gitlab_toolchain_e2e.py``.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import subprocess  # nosec B404 - runs the shipped script against fake tools
import tarfile
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT = _ROOT / "bundles/gitlab/.gitlab/scripts/rhiza_toolchain.sh"
_SOURCE = "source .gitlab/scripts/rhiza_toolchain.sh"

# Every GitLab file whose jobs run rhiza-task gates.
_GATE_FILES = {
    "ci": "bundles/gitlab-tests/.gitlab/workflows/rhiza_ci.yml",
    "quality": "bundles/gitlab/.gitlab/workflows/rhiza_quality.yml",
    "book": "bundles/gitlab-book/.gitlab/workflows/rhiza_book.yml",
}
# A gate: something whose engine is the layer's own. `print` is a question, not a gate.
_RUNS_A_GATE = re.compile(r'uvx "\$RHIZA_TASK" (?!print\b)[a-z-]+|make book\b')


def _load(path: str) -> dict:
    """Parse one GitLab file.

    Args:
        path: Repo-relative path.

    Returns:
        The parsed YAML.
    """
    return yaml.safe_load((_ROOT / path).read_text(encoding="utf-8"))


def _gate_jobs() -> list[tuple[str, str]]:
    """Return every (file, job) whose script runs a gate.

    Returns:
        The jobs, by file key.
    """
    jobs = []
    for key, path in _GATE_FILES.items():
        for name, job in _load(path).items():
            if isinstance(job, dict) and _RUNS_A_GATE.search("\n".join(map(str, job.get("script", [])))):
                jobs.append((key, name))
    return jobs


_JOBS = _gate_jobs()


class TestWiring:
    """Each gate job installs its layer's toolchain before anything else runs."""

    def test_the_scan_finds_the_gate_jobs(self):
        """A scan that matched nothing would pass every wiring test below."""
        names = {name for _, name in _JOBS}
        assert {"ci:test", "ci:test:toolchain", "ci:typecheck", "quality:dist-check", "pages"} <= names
        assert len(_JOBS) >= 10

    @pytest.mark.parametrize(("key", "job"), _JOBS)
    def test_every_gate_job_sources_the_toolchain_first(self, key, job):
        """A gate run before its toolchain would fail with `cargo: command not found`.

        Args:
            key: The workflow file.
            job: The job name.
        """
        before = _load(_GATE_FILES[key])[job].get("before_script", [])
        sources = [i for i, line in enumerate(before) if _SOURCE in str(line)]
        assert sources, f"{job} runs a gate without sourcing {_SOURCE}"
        # The book checks for mkdocs.yml and installs git-lfs first; neither needs the layer.
        assert job == "pages" or sources[0] == 0, f"{job} runs something before its toolchain"

    def test_every_file_that_sources_the_script_defines_the_pin(self):
        """Each file names its own pin rather than leaning on another include's.

        The script asks `$RHIZA_TASK` for the layer, and a variable borrowed from another
        include breaks the day that include is not synced.
        """
        for path in _GATE_FILES.values():
            assert re.search(r'^\s+RHIZA_TASK: "rhiza-task@', (_ROOT / path).read_text(encoding="utf-8"), re.M), path


class TestPythonOnlyJobs:
    """The interpreter matrix and pip-audit run where a pyproject.toml exists, and only there."""

    def test_the_python_matrix_needs_a_pyproject(self):
        """Four identical Rust test legs would be a matrix of nothing."""
        job = _load(_GATE_FILES["ci"])["ci:test"]
        assert job["parallel"]["matrix"][0]["PYTHON_VERSION"]
        assert job["rules"], "ci:test lost its rules"
        assert all(rule.get("exists") == ["pyproject.toml"] for rule in job["rules"])

    def test_the_toolchain_test_job_stands_down_for_python(self):
        """Exactly one of the two test jobs runs for any project."""
        rules = _load(_GATE_FILES["ci"])["ci:test:toolchain"]["rules"]
        assert rules[0] == {"exists": ["pyproject.toml"], "when": "never"}
        assert "parallel" not in _load(_GATE_FILES["ci"])["ci:test:toolchain"]

    def test_pip_audit_needs_a_pyproject(self):
        """There is no uv.lock to audit in a Rust or Go project."""
        rules = _load("bundles/gitlab/.gitlab/workflows/rhiza_weekly.yml")["weekly:advisories"]["rules"]
        assert rules
        assert all(rule.get("exists") == ["pyproject.toml"] for rule in rules)

    def test_semgrep_needs_a_pyproject(self):
        """Every shipped rule is Python-only, so ``--strict`` would fail a Rust or Go project."""
        rules = _load("bundles/gitlab/.gitlab/workflows/rhiza_weekly.yml")["weekly:semgrep"]["rules"]
        assert rules
        assert all(rule.get("exists") == ["pyproject.toml"] for rule in rules)


def test_the_toolchains_are_cached():
    """Without these, every job reinstalls rustup or Go and the cargo subcommands."""
    paths = _load("bundles/gitlab/.gitlab-ci.yml")["default"]["cache"]["paths"]
    assert {".cache/rustup", ".cache/cargo", ".cache/go-*", ".cache/gopath", ".cache/gomod"} <= set(paths)


# --- the script, run for real against fake tools ----------------------------------------

_FAKE_UVX = """#!/bin/sh
[ "$2 $3" = "print layers" ] || { echo "unexpected uvx call: $*" >&2; exit 2; }
printf '%s\\n' "$FAKE_LAYER"
"""

# Serves `curl ... -o FILE URL` and `curl ... URL` from FAKE_WEB/<basename of URL>, and
# logs every URL it was asked for.
_FAKE_CURL = """#!/bin/sh
out=""; url=""
while [ $# -gt 0 ]; do
  case "$1" in
    -o) out="$2"; shift 2 ;;
    --proto|--retry) shift 2 ;;
    -*) shift ;;
    *) url="$1"; shift ;;
  esac
done
echo "$url" >> "$FAKE_WEB/requests.log"
name=$(basename "${url%%\\?*}")
case "$url" in *"?mode=json"*) name=index.json ;; esac
[ -f "$FAKE_WEB/$name" ] || { echo "404 $url" >&2; exit 22; }
if [ -n "$out" ]; then cp "$FAKE_WEB/$name" "$out"; else cat "$FAKE_WEB/$name"; fi
"""


@pytest.fixture
def fakes(tmp_path: Path) -> dict[str, Path]:
    """A project folder, a bin folder with fake uvx and curl, and the fake web they serve.

    Args:
        tmp_path: pytest's temporary directory.

    Returns:
        The three folders.
    """
    folders = {name: tmp_path / name for name in ("project", "bin", "web")}
    for folder in folders.values():
        folder.mkdir()
    for name, body in (("uvx", _FAKE_UVX), ("curl", _FAKE_CURL)):
        tool = folders["bin"] / name
        tool.write_text(body)
        tool.chmod(0o755)
    # Only the system tools the script needs, so a real rustup or go on the developer's
    # PATH cannot stand in for the one the script is supposed to install.
    # gzip: GNU tar (Linux) execs it for `-z`; bsdtar (macOS) has it built in, which is how
    # its absence once passed locally and failed on every Ubuntu runner.
    tools = ("sha256sum", "awk", "python3", "tar", "gzip", "uname", "cut", "mkdir", "mktemp", "chmod", "cp", "cat")
    for tool in (*tools, "basename", "touch"):
        found = shutil.which(tool)
        if found is None:
            pytest.skip(f"{tool} is not available")
        (folders["bin"] / tool).symlink_to(found)
    return folders


def _source(fakes: dict[str, Path], layer: str, task: str | None = "rhiza-task@9.9.9"):
    """Source the shipped script in a bash that sees only the fakes.

    Args:
        fakes: The fixture's folders.
        layer: What the fake ``uvx`` answers to ``print layers``.
        task: ``RHIZA_TASK``, or ``None`` to leave it unset.

    Returns:
        The completed process; stdout ends with the exported RHIZA_LAYER.
    """
    env = {
        "PATH": str(fakes["bin"]),
        "HOME": str(fakes["project"]),
        "CI_PROJECT_DIR": str(fakes["project"]),
        "FAKE_LAYER": layer,
        "FAKE_WEB": str(fakes["web"]),
    }
    if task is not None:
        env["RHIZA_TASK"] = task
    return subprocess.run(  # nosec B603 - bash sourcing the checked-in script
        [shutil.which("bash") or "/bin/bash", "-c", f'source "{_SCRIPT}" && echo "layer=$RHIZA_LAYER"'],
        cwd=fakes["project"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )


def _requests(fakes: dict[str, Path]) -> list[str]:
    """Return the URLs the fake curl was asked for.

    Args:
        fakes: The fixture's folders.

    Returns:
        One URL per request, in order.
    """
    log = fakes["web"] / "requests.log"
    return log.read_text().splitlines() if log.exists() else []


class TestLayers:
    """The script trusts exactly one layer, and only the CLI's answer."""

    def test_python_installs_nothing(self, fakes):
        """Uv already provisions the interpreter."""
        result = _source(fakes, "python")
        assert result.returncode == 0, result.stderr
        assert result.stdout.strip().endswith("layer=python")
        assert _requests(fakes) == []

    @pytest.mark.parametrize("layer", ["", "python rust", "java"])
    def test_anything_but_one_known_layer_fails(self, fakes, layer):
        """Guessing would run one language's gates against another's code.

        Args:
            fakes: The fixture's folders.
            layer: What the CLI reported.
        """
        result = _source(fakes, layer)
        assert result.returncode != 0
        assert "Expected exactly one language layer" in result.stderr
        assert _requests(fakes) == []

    def test_no_pin_no_answer(self, fakes):
        """Without RHIZA_TASK the script cannot ask, so it must not assume."""
        result = _source(fakes, "python", task=None)
        assert result.returncode != 0
        assert "RHIZA_TASK is not set" in result.stderr


class TestRust:
    """rustup-init is downloaded as a file and runs only if its checksum matches."""

    def test_a_mismatched_checksum_never_runs_the_installer(self, fakes):
        """A tampered or truncated download fails the job before it executes."""
        (fakes["web"] / "rustup-init").write_text('#!/bin/sh\ntouch "$CI_PROJECT_DIR/ran"\n')
        (fakes["web"] / "rustup-init.sha256").write_text("0" * 64 + "  rustup-init\n")
        result = _source(fakes, "rust")
        assert result.returncode != 0
        assert "checksum mismatch" in result.stderr
        assert not (fakes["project"] / "ran").exists()
        assert all(url.startswith("https://static.rust-lang.org/rustup/dist/") for url in _requests(fakes))

    def test_a_matching_checksum_installs_into_the_cache(self, fakes):
        """The installer runs, and the toolchain lands under the cached .cache/ folder."""
        installer = (
            "#!/bin/sh\n"
            'mkdir -p "$CARGO_HOME/bin"\n'
            'printf "#!/bin/sh\\necho rustup \\"\\$@\\" >> \\"$CARGO_HOME/calls\\"\\n" > "$CARGO_HOME/bin/rustup"\n'
            'printf "#!/bin/sh\\necho cargo 1.0\\n" > "$CARGO_HOME/bin/cargo"\n'
            'chmod +x "$CARGO_HOME/bin/rustup" "$CARGO_HOME/bin/cargo"\n'
        )
        (fakes["web"] / "rustup-init").write_text(installer)
        digest = hashlib.sha256(installer.encode()).hexdigest()
        (fakes["web"] / "rustup-init.sha256").write_text(f"{digest}  rustup-init\n")
        (fakes["project"] / "rust-toolchain.toml").write_text('[toolchain]\nchannel = "1.90"\n')
        result = _source(fakes, "rust")
        assert result.returncode == 0, result.stderr
        assert result.stdout.strip().endswith("layer=rust")
        calls = (fakes["project"] / ".cache" / "cargo" / "calls").read_text()
        assert "rustup toolchain install" in calls, "rust-toolchain.toml was not honoured"


def _go_tarball() -> bytes:
    """Build a tiny Go distribution whose ``go`` prints a version.

    Returns:
        The .tar.gz bytes.
    """
    body = b"#!/bin/sh\necho go version fake\n"
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        info = tarfile.TarInfo("go/bin/go")
        info.size = len(body)
        info.mode = 0o755
        archive.addfile(info, io.BytesIO(body))
    return buffer.getvalue()


def _go_index(arch: str, sha: str) -> list[dict]:
    """Return a go.dev/dl JSON index with versions that sort differently as text.

    Args:
        arch: The GOARCH the files are for.
        sha: The checksum every file claims.

    Returns:
        The parsed index.
    """

    def release(version: str, stable: bool = True) -> dict:
        """Return one release entry with a linux archive and a source tarball.

        Args:
            version: The release, e.g. ``go1.23.10``.
            stable: Whether go.dev marks it stable.

        Returns:
            The entry.
        """
        archive = {"filename": f"{version}.linux-{arch}.tar.gz", "os": "linux", "arch": arch, "kind": "archive"}
        source = {"filename": f"{version}.src.tar.gz", "os": "", "arch": "", "kind": "source", "sha256": "x"}
        return {"version": version, "stable": stable, "files": [{**archive, "sha256": sha}, source]}

    return [release("go1.24.0"), release("go1.23.9"), release("go1.23.10"), release("go1.23rc1", stable=False)]


class TestGo:
    """go.mod's `go` line picks the release; go.dev's index supplies the checksum."""

    @pytest.fixture
    def arch(self) -> str:
        """The GOARCH the script will ask for on this machine.

        Returns:
            ``amd64`` or ``arm64``.
        """
        machine = os.uname().machine
        if machine not in {"x86_64", "aarch64", "arm64"}:
            pytest.skip(f"no Go archive for {machine}")
        return "amd64" if machine == "x86_64" else "arm64"

    @pytest.mark.parametrize(("directive", "chosen"), [("1.23", "go1.23.10"), ("1.23.9", "go1.23.9")])
    def test_the_go_line_resolves_numerically_and_installs(self, fakes, arch, directive, chosen):
        """`go 1.23` is the newest 1.23.x -- 1.23.10, not 1.23.9 -- and never an rc.

        Args:
            fakes: The fixture's folders.
            arch: This machine's GOARCH.
            directive: go.mod's `go` line.
            chosen: The release it must resolve to.
        """
        tarball = _go_tarball()
        sha = hashlib.sha256(tarball).hexdigest()
        (fakes["web"] / "index.json").write_text(json.dumps(_go_index(arch, sha)))
        (fakes["web"] / f"{chosen}.linux-{arch}.tar.gz").write_bytes(tarball)
        (fakes["project"] / "go.mod").write_text(f"module example.com/demo\n\ngo {directive}\n")
        result = _source(fakes, "go")
        assert result.returncode == 0, result.stderr
        assert "go version fake" in result.stdout
        assert result.stdout.strip().endswith("layer=go")
        assert _requests(fakes)[-1] == f"https://go.dev/dl/{chosen}.linux-{arch}.tar.gz"

    def test_a_mismatched_checksum_is_never_unpacked(self, fakes, arch):
        """The index's checksum is the only one trusted."""
        (fakes["web"] / "index.json").write_text(json.dumps(_go_index(arch, "0" * 64)))
        (fakes["web"] / f"go1.23.10.linux-{arch}.tar.gz").write_bytes(_go_tarball())
        (fakes["project"] / "go.mod").write_text("module example.com/demo\n\ngo 1.23\n")
        result = _source(fakes, "go")
        assert result.returncode != 0
        assert "checksum mismatch" in result.stderr
        assert not (fakes["project"] / ".cache" / "go-1.23").exists()

    def test_a_go_line_with_no_release_fails(self, fakes, arch):
        """A typo in go.mod is a red job, not the newest Go."""
        (fakes["web"] / "index.json").write_text(json.dumps(_go_index(arch, "0" * 64)))
        (fakes["project"] / "go.mod").write_text("module example.com/demo\n\ngo 1.99\n")
        result = _source(fakes, "go")
        assert result.returncode != 0
        assert "no stable Go release for 'go 1.99'" in result.stderr

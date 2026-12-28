"""Every tool a workflow downloads names an exact version that Renovate updates (#1988).

Actions, images and rhiza-task were pinned while ``uvx git-cliff``, ``--with packaging`` and
three ``setup-uv`` steps were not, so a release ran whatever had been published that day.
The scan covers the live workflows and everything the bundles ship into a pipeline. An
unpinned download fails, and so does a pinned one no Renovate manager reads, which would
only age (#1579). The GitLab review job's ``npm install`` is held to the same rule (#2015),
and so are ``local.mk``, whose ``e2e`` target feeds a required check, and the devcontainer's
bootstrap script (#2039).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]
_BOOTSTRAP = "bundles/devcontainer/.devcontainer/bootstrap.sh"
_WORKFLOWS = sorted(
    path.relative_to(_ROOT).as_posix()
    for pattern in (
        ".github/workflows/*.yml",
        "bundles/*/.github/workflows/*.yml",
        "bundles/*/.gitlab-ci.yml",
        "bundles/*/.gitlab/**/*.yml",
        "bundles/*/.gitlab/**/*.sh",
        "local.mk",
        _BOOTSTRAP,
    )
    for path in _ROOT.glob(pattern)
)

# What follows each way of downloading a package: one shell word, quotes included.
_DOWNLOAD = re.compile(
    r"(?:\buvx|\$UVX_BIN\"|--with|\buv pip install|\btool install|\bnpm (?:install|i)(?: +-\S+)*) +(\S+)"
)
# An npm package may carry a scope: `@anthropic-ai/claude-code@2.1.352`.
_PINNED = re.compile(r"((?:@[a-z0-9-]+/)?[a-z0-9-]+)(?:@|==)(\d+(?:\.\d+)+)")

# Pins held in a variable, and what keeps the variable exact.
_VARIABLES = {
    '"$RHIZA_TASK"': "the workflow's own env, checked by test_renovate_managers.py",
    '"zizmor@$version"': "read from the hook's rev, checked by test_weekly_zizmor.py",
}

# Downloads left unpinned on purpose, by file. prek is the hook runner, which every other
# caller runs unpinned too (#1999).
_UNPINNED_ON_PURPOSE = {_BOOTSTRAP: {"prek"}}


def _unpinned(text: str) -> list[str]:
    """Return the downloads in shell or workflow text that name no exact version.

    Args:
        text: The file's contents. Comment lines are ignored.

    Returns:
        The offending words, as written.
    """
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    return [word for word in _DOWNLOAD.findall(code) if word not in _VARIABLES and not _PINNED.fullmatch(word)]


def _read(path: str) -> str:
    """Return a scanned file's text."""
    return (_ROOT / path).read_text(encoding="utf-8")


def _setup_uv_steps(path: str) -> list[dict]:
    """Return the ``setup-uv`` steps of a GitHub workflow."""
    jobs = yaml.safe_load(_read(path)).get("jobs", {})
    return [
        step
        for job in jobs.values()
        for step in job.get("steps", [])
        if step.get("uses", "").startswith("astral-sh/setup-uv@")
    ]


@pytest.mark.parametrize(
    "command",
    [
        "uvx git-cliff --latest",
        "uv run --with packaging --no-project python3",
        "uv run --with 'packaging>=26' python3",
        "- uv pip install twine",
        "uvx git-cliff@latest",
        "$(UV) run --with pytest-timeout pytest tests/e2e",
        '"$UV_BIN" tool install marimo',
        '"$UVX_BIN" prek install',
        "- npm install -g @anthropic-ai/claude-code",
        "- npm install -g @anthropic-ai/claude-code@latest",
        "- npm i --global @anthropic-ai/claude-code@^2.1.0",
    ],
)
def test_the_scan_catches_an_unpinned_download(command):
    """Positive control: each shape the workflows once carried is reported."""
    assert len(_unpinned(command)) == 1


def test_the_scan_reads_the_files_that_download_tools():
    """Positive control: an empty scan would pass every assertion below."""
    downloading = {path for path in _WORKFLOWS if _DOWNLOAD.search(_read(path))}
    assert {
        ".github/workflows/rhiza_release.yml",
        "bundles/github/.github/workflows/rhiza_release.yml",
        "bundles/gitlab/.gitlab/scripts/rhiza_release_build.sh",
        "bundles/gitlab-quality-review/.gitlab/workflows/rhiza_quality_review.yml",
        "local.mk",
        _BOOTSTRAP,
    } <= downloading


@pytest.mark.parametrize("path", _WORKFLOWS)
def test_every_downloaded_tool_is_pinned(path):
    """A floating tool changes what a release does without a commit."""
    assert set(_unpinned(_read(path))) == _UNPINNED_ON_PURPOSE.get(path, set())


@pytest.mark.parametrize("path", [path for path in _WORKFLOWS if "/.github/" in f"/{path}"])
def test_every_setup_uv_step_names_a_version(path):
    """Without ``version:`` the step installs the newest uv, and Renovate never sees it."""
    unpinned = [step for step in _setup_uv_steps(path) if not step.get("with", {}).get("version")]
    assert unpinned == []


def _package_patterns(path: str) -> list[tuple[dict, str]]:
    """Return each PyPI or npm manager in renovate.json that reads *path*, once per match string."""
    config = json.loads((_ROOT / "renovate.json").read_text(encoding="utf-8"))
    return [
        (manager, pattern)
        for manager in config["customManagers"]
        if manager["datasourceTemplate"] in {"pypi", "npm"}
        and any(re.search(file_pattern.strip("/"), path) for file_pattern in manager["managerFilePatterns"])
        for pattern in manager["matchStrings"]
    ]


def _captured_pins(path: str) -> set[tuple[str, str]]:
    """Return the ``(package, version)`` pairs Renovate's managers capture in *path*."""
    captured = set()
    for manager, pattern in _package_patterns(path):
        # Renovate's named groups are JavaScript's `(?<name>`; Python spells them `(?P<name>`.
        for match in re.finditer(pattern.replace("(?<", "(?P<"), _read(path)):
            groups = match.groupdict()
            captured.add((groups.get("depName") or manager["depNameTemplate"], groups["currentValue"]))
    return captured


@pytest.mark.parametrize("path", _WORKFLOWS)
def test_renovate_reads_every_pin(path):
    """A pin no manager captures only ages."""
    pins = {_PINNED.fullmatch(word).groups() for word in _DOWNLOAD.findall(_read(path)) if _PINNED.fullmatch(word)}
    assert pins <= _captured_pins(path)


def test_renovate_reads_the_devcontainer_image():
    """By default Renovate reads only a root ``.devcontainer/``, which this repo does not have."""
    path = "bundles/devcontainer/.devcontainer/devcontainer.json"
    config = json.loads((_ROOT / "renovate.json").read_text(encoding="utf-8"))
    assert "devcontainer" in config["enabledManagers"]
    assert any(re.search(pattern.strip("/"), path) for pattern in config["devcontainer"]["managerFilePatterns"])
    assert re.search(r'"image": "[^"@]+:[^"@]+@sha256:[0-9a-f]{64}"', _read(path))

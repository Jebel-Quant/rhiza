"""The arbitre hook checks the workflows rhiza runs and ships, with one version everywhere.

arbitre replaced actionlint in the root ``.pre-commit-config.yaml`` and in every language
layer. It is a ``repo: local`` hook, because upstream publishes none, and that puts it out of
reach of the tests that hold remote hooks to a frozen ``rev``. These close the gap:

* the version is exact, and the same in the root config and in all layers;
* the hook's ``files`` pattern reaches ``bundles/``, so the copies consumers receive are
  checked (prek reports a hook with no matching files as skipped, not failed);
* rhiza and its consumers run the same strict profile, and no exception shipped to consumers
  reaches a workflow they wrote themselves;
* every exception has its reason next to it.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]
_CONFIGS = [_ROOT / ".pre-commit-config.yaml", *sorted((_ROOT / "bundles").glob("*-core/.pre-commit-config.yaml"))]
_IDS = [str(path.relative_to(_ROOT)) for path in _CONFIGS]
_SHIPPED = "bundles/github/.github/arbitre.yaml"
_SETTINGS = [".github/arbitre.yaml", _SHIPPED]
_PIN = re.compile(r"arbitre==\d+\.\d+\.\d+")


def _hook(config: Path) -> dict:
    """Return the one arbitre hook of a pre-commit config."""
    repos = yaml.safe_load(config.read_text(encoding="utf-8"))["repos"]
    hooks = [hook for repo in repos for hook in repo["hooks"] if hook["id"] == "arbitre"]
    assert len(hooks) == 1, f"expected one arbitre hook in {config.relative_to(_ROOT)}, got {len(hooks)}"
    return hooks[0]


def _settings(path: str) -> dict:
    """Return the parsed arbitre configuration at a repo-relative path."""
    return yaml.safe_load((_ROOT / path).read_text(encoding="utf-8"))


def test_every_config_is_covered() -> None:
    """Positive control: the root config and the three language layers."""
    assert len(_CONFIGS) == 4, _IDS


@pytest.mark.parametrize("config", _CONFIGS, ids=_IDS)
def test_version_is_exact(config: Path) -> None:
    """Renovate reads ``additional_dependencies`` only when the hook names its language."""
    hook = _hook(config)
    assert hook["language"] == "python"
    (pin,) = hook["additional_dependencies"]
    assert _PIN.fullmatch(pin), f"{pin!r} is not an exact version"


def test_all_configs_run_the_same_version() -> None:
    """Renovate could bump one file and not the others."""
    assert len({_hook(config)["additional_dependencies"][0] for config in _CONFIGS}) == 1


@pytest.mark.parametrize("config", _CONFIGS, ids=_IDS)
def test_live_and_shipped_files_are_in_scope(config: Path) -> None:
    """The pattern matches every workflow and dependabot.yml, live and in the bundles."""
    pattern = re.compile(_hook(config)["files"])
    for prefix in (".github", "bundles/*/.github"):
        paths = [*_ROOT.glob(f"{prefix}/workflows/*.yml"), *_ROOT.glob(f"{prefix}/dependabot.yml")]
        assert len(paths) >= 10, f"found only {len(paths)} files under {prefix}"
        missed = [p for p in paths if not pattern.search(p.relative_to(_ROOT).as_posix())]
        assert not missed, f"the arbitre hook never sees {missed}"


@pytest.mark.parametrize("path", _SETTINGS)
def test_everyone_runs_the_default_profile(path: str) -> None:
    """A milder profile would let consumers' own workflows skip the security and policy rules."""
    assert _settings(path)["profile"] == "default"


def test_consumer_exceptions_cover_synced_workflows_only() -> None:
    """A wider path, policy or rule level would loosen the checks on a consumer's own workflows."""
    settings = _settings(_SHIPPED)
    assert set(settings) == {"profile", "rules", "paths"}
    assert settings["rules"] == {"unpinned-uses": {"level": "error", "policies": {"jebel-quant/rhiza": "ref-pin"}}}
    wide = [path for path in settings["paths"] if not path.startswith(".github/workflows/rhiza_")]
    assert not wide, f"these exceptions reach workflows rhiza does not own: {wide}"


@pytest.mark.parametrize("path", _SETTINGS)
def test_every_exception_has_a_reason(path: str) -> None:
    """Each ignored rule is directly preceded by a comment saying why."""
    lines = (_ROOT / path).read_text(encoding="utf-8").splitlines()
    ignored = [i for i, line in enumerate(lines) if re.match(r"\s+- [a-z-]+$", line)]
    assert len(ignored) == sum(len(entry["ignore"]) for entry in _settings(path)["paths"].values())
    bare = [lines[i].strip() for i in ignored if not lines[i - 1].strip().startswith("#")]
    assert not bare, f"{path}: add a comment saying why: {bare}"

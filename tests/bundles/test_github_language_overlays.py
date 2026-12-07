"""The GitHub language overlays and the Rust and Go GitHub profiles (#1847).

Until #1847 the ``github`` bundle shipped ``.github/dependabot.yml`` with the ``uv``
ecosystem to every project, and there was no GitHub profile for Rust or Go: the hosted
workflows ran Python's gates. The workflows now ask rhiza-task for the layer, so the one
language-specific file left in ``github`` moved into three mutually exclusive overlays --
``github-python``, ``github-rust``, ``github-go`` -- each naming its own ecosystem, and
``rust-github-project`` / ``go-github-project`` compose them.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from tests.util import sync_bundles
from utils.bundle_changes import resolve

_ROOT = Path(__file__).resolve().parents[2]
_DATA = yaml.safe_load((_ROOT / ".rhiza" / "template-bundles.yml").read_text(encoding="utf-8"))
_BUNDLES = _DATA["bundles"]
_PROFILES = _DATA["profiles"]

# overlay -> (language layer it requires, Dependabot ecosystem it configures)
_OVERLAYS = {
    "github-python": ("python-core", "uv"),
    "github-rust": ("rust-core", "cargo"),
    "github-go": ("go-core", "gomod"),
}
_NEW_PROFILES = {"rust-github-project": "github-rust", "go-github-project": "github-go"}

# What each overlay ships beyond its Dependabot file. Only Python has anything: the
# on-demand conda-forge recipe workflow, which needs a package on PyPI (#1897).
_OVERLAY_EXTRAS = {"github-python": [".github/workflows/rhiza_conda_recipe.yml"]}


def _dependabot(bundle: str) -> dict:
    """Parse an overlay's Dependabot configuration.

    Args:
        bundle: The overlay.

    Returns:
        The parsed file.
    """
    return yaml.safe_load((_ROOT / "bundles" / bundle / ".github" / "dependabot.yml").read_text(encoding="utf-8"))


class TestOverlays:
    """Each overlay is its layer's Dependabot configuration, and nothing else."""

    @pytest.mark.parametrize(("overlay", "spec"), _OVERLAYS.items())
    def test_the_overlay_configures_only_its_layer_ecosystem(self, overlay, spec):
        """One ecosystem: an entry for a manifest the project lacks fails every Dependabot run.

        Args:
            overlay: The overlay bundle.
            spec: Its layer and ecosystem.
        """
        _, ecosystem = spec
        config = _dependabot(overlay)
        assert config["version"] == 2
        assert [u["package-ecosystem"] for u in config["updates"]] == [ecosystem]
        update = config["updates"][0]
        assert update["directory"] == "/"
        assert update["cooldown"]["default-days"] == 7

    @pytest.mark.parametrize(("overlay", "spec"), _OVERLAYS.items())
    def test_the_overlay_requires_its_layer_and_github(self, overlay, spec):
        """Selecting an overlay pulls in the platform and the language it describes.

        Args:
            overlay: The overlay bundle.
            spec: Its layer and ecosystem.
        """
        layer, _ = spec
        assert set(_BUNDLES[overlay]["requires"]) == {"github", layer}
        assert _BUNDLES[overlay]["layer"] == "github-language"

    @pytest.mark.parametrize("overlay", _OVERLAYS)
    def test_the_overlay_ships_only_its_languages_files(self, overlay):
        """Dependabot, plus a workflow only when that language alone can run it.

        Language-neutral workflows stay in ``github``. ``rhiza_conda_recipe.yml`` is the one
        exception and is not neutral: it regenerates a recipe for a release already on
        PyPI, so in ``github`` it reached Rust and Go repositories, where every run fails
        (#1897). A new entry in ``_OVERLAY_EXTRAS`` needs the same justification.

        Args:
            overlay: The overlay bundle.
        """
        shipped = sorted(
            p.relative_to(_ROOT / "bundles" / overlay).as_posix()
            for p in (_ROOT / "bundles" / overlay).rglob("*")
            if p.is_file()
        )
        assert shipped == sorted([".github/dependabot.yml", *_OVERLAY_EXTRAS.get(overlay, [])])

    def test_github_itself_ships_no_dependabot(self):
        """The language-neutral platform bundle names no ecosystem any more."""
        assert not (_ROOT / "bundles" / "github" / ".github" / "dependabot.yml").exists()


class TestProfiles:
    """Every GitHub profile carries exactly the overlay for its own layer."""

    @pytest.mark.parametrize("profile", sorted(p for p in _PROFILES if "github" in p))
    def test_each_github_profile_has_the_overlay_matching_its_layer(self, profile):
        """A Rust profile with ``github-python`` would ask Dependabot to update uv.lock.

        Args:
            profile: A GitHub-hosted profile.
        """
        closure = set(resolve(_DATA, [profile]))
        overlays = closure & set(_OVERLAYS)
        assert len(overlays) == 1, f"{profile} carries {sorted(overlays)}"
        (overlay,) = overlays
        assert _OVERLAYS[overlay][0] in closure

    @pytest.mark.parametrize(("profile", "overlay"), _NEW_PROFILES.items())
    def test_the_new_profiles_carry_no_python(self, profile, overlay):
        """No python-core, and no marimo: notebooks are Python.

        ``github-book`` is in: its workflow installs the layer's toolchain (#1857).

        Args:
            profile: The Rust or Go GitHub profile.
            overlay: Its language overlay.
        """
        closure = set(resolve(_DATA, [profile]))
        assert overlay in closure
        assert {"github", "github-tests", "github-book"} <= closure
        assert not closure & {"python-core", "github-python", "github-marimo"}

    @pytest.mark.parametrize(("profile", "overlay"), _NEW_PROFILES.items())
    def test_a_synced_profile_gets_the_ci_stubs_and_its_dependabot(self, tmp_path, profile, overlay):
        """What lands in the consumer: the shared CI stubs, the release, its own ecosystem.

        Args:
            tmp_path: pytest's temporary directory.
            profile: The Rust or Go GitHub profile.
            overlay: Its language overlay.
        """
        sync_bundles(_ROOT, resolve(_DATA, [profile]), tmp_path)
        workflows = {p.name for p in (tmp_path / ".github" / "workflows").glob("*.yml")}
        assert {"rhiza_ci.yml", "rhiza_codeql.yml", "rhiza_release.yml", "rhiza_weekly.yml"} <= workflows
        assert "rhiza_conda_recipe.yml" not in workflows, "a recipe needs a package on PyPI (#1897)"
        config = yaml.safe_load((tmp_path / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
        assert [u["package-ecosystem"] for u in config["updates"]] == [_OVERLAYS[overlay][1]]
        assert not (tmp_path / "pyproject.toml").exists()


class TestCondaRecipe:
    """The recipe workflow reaches Python repositories, always with the script it runs."""

    def test_a_synced_python_profile_gets_the_workflow_and_its_script(self, tmp_path):
        """``github-project`` keeps what it had before #1897.

        The workflow runs ``conda_recipe.py`` from the commit it was read from, so it must
        never land without the script. The script stays in ``github``, beside
        ``rhiza_release.yml``, whose ``conda`` job also runs it, and ``github-python``
        requires ``github``.

        Args:
            tmp_path: pytest's temporary directory.
        """
        sync_bundles(_ROOT, resolve(_DATA, ["github-project"]), tmp_path)
        assert (tmp_path / ".github" / "workflows" / "rhiza_conda_recipe.yml").is_file()
        assert (tmp_path / ".rhiza" / "scripts" / "conda_recipe.py").is_file()

    def test_the_script_stays_with_the_release_workflow(self):
        """Moving it would break the release of a ``[github, python-core]`` selection."""
        github = _ROOT / "bundles" / "github"
        assert (github / ".github" / "workflows" / "rhiza_release.yml").is_file()
        assert (github / ".rhiza" / "scripts" / "conda_recipe.py").is_file()
        assert "github" in _BUNDLES["github-python"]["requires"]

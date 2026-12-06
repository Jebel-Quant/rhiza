"""Per-bundle content checks: docs, Makefile fragments, legal, config.

What remains of the original 864-line module after #1514 split it three ways. Unlike its
two siblings, every class here inspects a *named* bundle or a named kind of file rather
than sweeping the whole tree:

- every bundle is described in ``template-bundles.yml`` and documented
- no bundle ships a Makefile fragment (the make layer is retired)
- legal files have real content
- ``renovate.json`` carries the required schema declaration, and its custom manager for
  the pytest-rhiza pin still matches where that pin lives
- each language layer's ``.pre-commit-config.yaml`` names the config both prek entry
  points read (see the prek note in CLAUDE.md)
- the devcontainer definition is valid and self-consistent

The sweeping suites moved to ``test_bundle_parse_validity`` (YAML/JSON/TOML parse) and
``test_bundle_ci_content`` (workflow stubs, GitLab image pinning); shared helpers to
``tests/bundles/_content.py`` and the ``bundle_names`` fixture to ``conftest.py``.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import yaml

from tests.bundles._content import _LAYER_BUNDLES, _all_files_in_bundle


class TestBundleDocumentation:
    """Reference docs that describe bundles should stay aligned with bundle metadata."""

    def test_glossary_bundle_dependency_map_lists_all_bundles(self, root: Path, bundle_names: list[str]) -> None:
        """The glossary Mermaid bundle map should mention every defined bundle."""
        glossary = (root / "docs" / "reference" / "GLOSSARY.md").read_text(encoding="utf-8")

        match = re.search(r"### Bundle Dependency Map\n.*?```mermaid\n(.*?)\n```", glossary, re.DOTALL)
        assert match, "GLOSSARY.md should contain a Mermaid bundle dependency map"

        diagram = match.group(1)
        missing = [name for name in bundle_names if name not in diagram]
        assert not missing, f"Bundle dependency map is missing bundles: {missing}"

    @staticmethod
    def _readme_bundle_tables(root: Path) -> str:
        """Return the body of the README 'Available Template Bundles' tables section."""
        readme = (root / "README.md").read_text(encoding="utf-8")
        parts = readme.split("### Available Template Bundles", 1)
        assert len(parts) == 2, "README should contain an '### Available Template Bundles' section"
        # The bundle tables end at the closing pointer line back to template-bundles.yml.
        return parts[1].split("For a complete reference", 1)[0]

    def test_readme_bundle_tables_list_all_bundles(self, root: Path, bundle_names: list[str]) -> None:
        """Every bundle in template-bundles.yml must appear in the README bundle tables."""
        body = self._readme_bundle_tables(root)
        missing = [name for name in bundle_names if f"`{name}`" not in body]
        assert not missing, f"README bundle tables are missing bundles: {missing}"

    def test_readme_bundle_tables_have_no_stale_bundles(self, root: Path, bundle_names: list[str]) -> None:
        """Every bundle documented in the README bundle tables must be a defined bundle."""
        body = self._readme_bundle_tables(root)
        # First column of each table row, e.g. ``| `core` | ...``.
        documented = set(re.findall(r"^\|\s*`([a-z0-9-]+)`\s*\|", body, re.MULTILINE))
        stale = sorted(documented - set(bundle_names))
        assert not stale, f"README bundle tables document unknown bundles: {stale}"


# ---------------------------------------------------------------------------
# GitHub workflow stubs
# ---------------------------------------------------------------------------


# Prefix every reusable-workflow stub must call to delegate to this repository.
_REUSABLE_WORKFLOW_PREFIX = "jebel-quant/rhiza/.github/workflows/"

# rhiza_*.yml workflows that are intentionally NOT thin stubs.  rhiza_release.yml
# is a full release-automation workflow that runs many first-party steps itself
# rather than delegating to a reusable workflow. rhiza_conda_recipe.yml runs the
# same synced script as the release's conda job, which it reads from the caller's own
# commit, so it cannot delegate to a workflow in jebel-quant/rhiza either (#1746).
_NON_STUB_RHIZA_WORKFLOWS = {"rhiza_release.yml", "rhiza_conda_recipe.yml"}


class TestNoMakefileFragments:
    """No bundle ships a Makefile fragment: the synced make layer is retired.

    Two help-comment and ``.PHONY`` checks over bundle ``*.mk`` files lived here. Since
    v1.4 moved every target into the pinned ``rhiza-task`` CLI there are no such files,
    so both passed having inspected nothing (#1795). The invariant worth keeping is the
    absence itself: ``bundles/core/Makefile`` is the only make file shipped, and
    repo-owned targets belong in the consumer's own ``local.mk``.
    """

    def test_no_bundle_ships_a_mk_fragment(self, root: Path, bundle_names: list[str]) -> None:
        """Every bundle is free of ``*.mk`` files, and the sweep actually saw files."""
        inspected = 0
        fragments: list[str] = []
        for bundle_name in bundle_names:
            bundle_dir = root / "bundles" / bundle_name
            if not bundle_dir.is_dir():
                continue
            for path in _all_files_in_bundle(bundle_dir):
                inspected += 1
                if path.suffix == ".mk":
                    fragments.append(f"  [{bundle_name}] {path.relative_to(root / 'bundles')}")
        assert inspected, "the sweep found no bundle files at all, so it checked nothing"
        assert not fragments, (
            "bundles must not ship Makefile fragments; the make layer is retired and targets "
            "live in rhiza-task (repo-owned ones in local.mk):\n" + "\n".join(fragments)
        )


class TestLegalBundleContent:
    """Files in the legal bundle must have real, non-trivial content."""

    @pytest.fixture
    def legal_dir(self, root: Path) -> Path:
        """Return the legal bundle directory."""
        d = root / "bundles" / "legal"
        if not d.is_dir():
            pytest.skip("legal bundle not present")
        return d

    def test_license_file_has_content(self, legal_dir: Path) -> None:
        """LICENSE file must be non-empty and at least 100 bytes."""
        license_file = legal_dir / "LICENSE"
        assert license_file.exists(), "LICENSE not found in legal bundle"
        size = license_file.stat().st_size
        assert size >= 100, f"LICENSE is suspiciously small: {size} bytes"

    def test_security_md_has_content(self, legal_dir: Path) -> None:
        """SECURITY.md must mention reporting or vulnerability."""
        security_md = legal_dir / "SECURITY.md"
        assert security_md.exists(), "SECURITY.md not found in legal bundle"
        content = security_md.read_text(encoding="utf-8").lower()
        assert any(w in content for w in ("report", "vulnerabilit", "disclose")), (
            "SECURITY.md does not mention reporting/vulnerability/disclosure"
        )

    def test_code_of_conduct_has_content(self, legal_dir: Path) -> None:
        """CODE_OF_CONDUCT.md must exist and reference behaviour standards."""
        coc = legal_dir / ".rhiza" / "CODE_OF_CONDUCT.md"
        if not coc.exists():
            coc = legal_dir / "CODE_OF_CONDUCT.md"
        assert coc.exists(), "CODE_OF_CONDUCT.md not found in legal bundle"
        content = coc.read_text(encoding="utf-8").lower()
        assert len(content) >= 200, "CODE_OF_CONDUCT.md is suspiciously short"


class TestRenovateBundleContent:
    """renovate.json in the renovate bundle must be a valid, non-trivial config."""

    @pytest.fixture
    def renovate_json(self, root: Path) -> dict:
        """Load and return the parsed renovate.json from the renovate bundle."""
        rj = root / "bundles" / "renovate" / "renovate.json"
        if not rj.exists():
            pytest.skip("renovate bundle not present")
        with rj.open(encoding="utf-8") as fh:
            return json.load(fh)

    def test_renovate_json_has_extends(self, renovate_json: dict) -> None:
        """renovate.json must have an 'extends' key (best practice for Renovate presets)."""
        assert "extends" in renovate_json, "renovate.json missing 'extends' key"
        assert isinstance(renovate_json["extends"], list), "'extends' must be a list"
        assert len(renovate_json["extends"]) > 0, "'extends' list is empty"

    def test_renovate_json_scopes_updates_to_pyproject(self, renovate_json: dict) -> None:
        """Consumers' Renovate must update pyproject.toml dependencies and nothing else.

        Every other pinned surface a consumer has (workflows, pre-commit hooks, the
        devcontainer, Dockerfiles, GitLab CI) is template-owned. A consumer-side bump edits
        a file the next sync overwrites, and check-managed-files rejects it, so those pins
        are bumped here in rhiza and travel through sync instead.
        """
        assert "enabledManagers" in renovate_json, (
            "renovate.json should declare 'enabledManagers' to scope what Renovate updates"
        )
        enabled = renovate_json["enabledManagers"]
        assert isinstance(enabled, list), "'enabledManagers' must be a list"
        assert set(enabled) == {"pep621", "custom.regex"}, (
            f"consumer Renovate must only manage pyproject.toml (pep621 + the pytest-rhiza pin), got {sorted(enabled)}"
        )
        assert ":enablePreCommit" not in renovate_json.get("extends", []), (
            ".pre-commit-config.yaml is template-owned; consumers must not bump its hooks"
        )
        for manager in renovate_json.get("customManagers", []):
            patterns = [p.strip("/") for p in manager["managerFilePatterns"]]
            assert all(re.search(p, "pyproject.toml") for p in patterns), (
                f"custom manager {manager.get('depNameTemplate')} targets files other than pyproject.toml: {patterns}"
            )

    @pytest.fixture
    def pytest_rhiza_manager(self, renovate_json: dict) -> dict:
        """Return the one customManager bumping the pytest-rhiza pin."""
        managers = renovate_json.get("customManagers", [])
        assert managers, "renovate.json should declare customManagers"
        pin = [m for m in managers if m.get("depNameTemplate") == "pytest-rhiza"]
        assert len(pin) == 1, "expected exactly one customManager for the pytest-rhiza pin"
        return pin[0]

    def test_pytest_rhiza_custom_manager_uses_pypi(self, pytest_rhiza_manager: dict) -> None:
        """The pytest-rhiza pin is a PyPI version spec, so its manager must read PyPI."""
        assert pytest_rhiza_manager.get("datasourceTemplate") == "pypi", (
            "the pin is a PyPI version spec, so the datasource must be pypi -- a git ref "
            "is not a version Renovate can compare"
        )

    def test_pytest_rhiza_custom_manager_targets_pyproject(self, pytest_rhiza_manager: dict) -> None:
        """Some managerFilePattern of the pytest-rhiza manager matches pyproject.toml, where the pin lives."""
        # Renovate wraps a regex file pattern in slashes and uses JS named groups.
        patterns = [p.strip("/") for p in pytest_rhiza_manager["managerFilePatterns"]]
        assert any(re.search(p, "pyproject.toml") for p in patterns), (
            f"no managerFilePattern in {patterns} matches pyproject.toml, where the pin lives"
        )

    def test_pytest_rhiza_custom_manager_finds_this_repos_pin(self, pytest_rhiza_manager: dict, root: Path) -> None:
        """The custom manager for the pytest-rhiza pin must actually match where the pin lives.

        A Renovate custom manager whose ``managerFilePatterns`` match no file is not an
        error -- it finds no dependency and reports nothing, so the pin it exists to bump
        simply stops being bumped. That is how this one died: it targeted
        ``RHIZA_CHECKS_VERSION`` in ``.rhiza/make.d/quality.mk``; that file retired with the
        make layer (#1556 here, #1557 in the bundle) and the pin then sat at 0.2.1 through
        two releases of pytest-rhiza (#1579).

        So the assertion is liveness against this repo's own tree, which is where dogfooding
        earns its keep: the pin lives in ``pyproject.toml``'s ``[tool.rhiza-task]`` table, a
        file every Python consumer has too. Its sibling manager -- the template.yml/ref pair
        -- gets no such test on purpose: that file exists only in a *consumer*, never here,
        so there is nothing to match it against. The datasource and file-pattern halves of
        that liveness are the two tests above.
        """
        pyproject = (root / "pyproject.toml").read_text(encoding="utf-8")
        for match_string in pytest_rhiza_manager["matchStrings"]:
            # Renovate uses JS named groups; Python spells them (?P<name>...).
            found = re.search(match_string.replace("(?<", "(?P<"), pyproject)
            assert found, f"matchString {match_string!r} finds nothing in pyproject.toml"
            assert found.group("currentValue"), "matchString must capture a currentValue"


def _layer_precommit(root: Path, layer: str) -> dict:
    """Load the .pre-commit-config.yaml shipped by a language-layer bundle."""
    cfg = root / "bundles" / layer / ".pre-commit-config.yaml"
    assert cfg.is_file(), (
        f"layer '{layer}' ships no .pre-commit-config.yaml. Every language layer owns that "
        "path — pre-commit hard-codes it, which is why the layers are alternatives."
    )
    with cfg.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)


class TestLayerPreCommitConfig:
    """Every language layer's .pre-commit-config.yaml must pin node for npm-based hooks.

    markdownlint-cli pulls a transitive dependency (ava) whose engines field is
    ``^22.20 || ^24.12 || >=26``.  Odd-numbered current node releases such as v25
    fall in the gap between those bands, so ``npm install`` aborts with EBADENGINE
    and the hook fails to install.  Pinning ``default_language_version.node`` makes
    pre-commit provision a compatible node via nodeenv instead of relying on the
    system runtime.  This guard stops the pin from silently disappearing downstream.

    The config used to live in ``core`` and this guard read it from there; the
    language-layer split moved it into ``python-core`` and gave ``rust-core`` a
    sibling, so the check now runs once per layer — and asserts the file exists
    rather than skipping, which is how the earlier version went quietly dead.
    """

    @pytest.mark.parametrize("layer", _LAYER_BUNDLES)
    def test_default_language_version_pins_node(self, root: Path, layer: str) -> None:
        """default_language_version.node must be a non-empty pin so npm hooks get a compatible runtime."""
        versions = _layer_precommit(root, layer).get("default_language_version")
        assert isinstance(versions, dict), (
            f"{layer} .pre-commit-config.yaml must declare a 'default_language_version' table "
            "pinning node for npm-based hooks (markdownlint-cli)"
        )
        node = versions.get("node")
        assert isinstance(node, str), "'default_language_version.node' must be a version string"
        assert node.strip(), (
            "'default_language_version.node' must be a non-empty version string to keep markdownlint-cli "
            "installable on odd-numbered current node releases (EBADENGINE guard)"
        )

    def test_layers_agree_on_shared_hook_revisions(self, root: Path) -> None:
        """A repo shared by two layers must be pinned to one rev in both.

        The layers differ by design in *which* hooks they run — ruff/bandit versus
        rustfmt/clippy. The neutral half (markdownlint, actionlint, schema checks,
        secret scanning, the rhiza hooks) is the same set of upstream repos, and
        nothing keeps them in step: Renovate bumps each config file separately, so
        the two layers drift apart one PR at a time until a Rust project is running
        a year-old actionlint. This fails the moment they diverge.
        """
        revs: dict[str, dict[str, str]] = {}
        for layer in _LAYER_BUNDLES:
            for repo in _layer_precommit(root, layer)["repos"]:
                if repo["repo"] == "local":  # no rev to compare; recipes are language-specific
                    continue
                revs.setdefault(repo["repo"], {})[layer] = repo["rev"]

        drifted = {repo: pins for repo, pins in revs.items() if len(pins) > 1 and len(set(pins.values())) > 1}
        assert not drifted, "language layers pin the same pre-commit repo at different revs:\n" + "\n".join(
            f"  {repo}: " + ", ".join(f"{layer}={rev}" for layer, rev in sorted(pins.items()))
            for repo, pins in sorted(drifted.items())
        )

    @pytest.mark.parametrize("layer", _LAYER_BUNDLES)
    def test_every_layer_enforces_template_ownership(self, root: Path, layer: str) -> None:
        """Each layer must run check-managed-files (#1462).

        It is the only thing enforcing the rule every managed repo's CLAUDE.md opens with --
        managed files are overwritten by the next sync -- and nothing had enforced it since
        `make validate` was removed after v1.1.3. What it guards against is silent: the edit
        works, is reviewed, is merged, and disappears.

        Asserted per layer rather than once, because the path is language-layer-owned: there
        are three configs, so a hook can be dropped from one and kept in the other two, and
        the consumer who loses it is whichever language that layer serves. The check itself is
        entirely language-neutral -- it reads `.rhiza/template.lock` and nothing else -- so
        there is no layer with a reason to opt out.
        """
        hook_ids = {hook["id"] for repo in _layer_precommit(root, layer)["repos"] for hook in repo["hooks"]}
        assert "check-managed-files" in hook_ids, (
            f"{layer} does not run check-managed-files, so a consumer on that layer can edit a "
            "template-owned file and lose it at the next sync with no error at any point (#1462)"
        )

    @pytest.mark.parametrize("layer", _LAYER_BUNDLES)
    def test_every_layer_checks_the_pointer_against_the_lock(self, root: Path, layer: str) -> None:
        """Each layer must run check-template-lock-ref (rhiza-hooks v2.0.0).

        It catches a hand bump of `ref:` in `.rhiza/template.yml` that was never followed by
        a sync: the repo then claims a template release (the README badge reads the pointer)
        while every managed file is still at the old one. Neither neighbouring hook can see
        it -- `check-rhiza-config` reads only the pointer, `check-managed-files` only the
        lock -- so dropping this one from a layer leaves that layer's consumers unguarded.

        Per layer for the same reason as the ownership check above: three configs, so one can
        lose the hook while the other two keep it. The root config deliberately does not
        carry it: rhiza has no lock, the hook's `files:` pattern would match nothing, and
        `test_precommit_hook_reachability.py` rejects exactly that.
        """
        hook_ids = {hook["id"] for repo in _layer_precommit(root, layer)["repos"] for hook in repo["hooks"]}
        assert "check-template-lock-ref" in hook_ids, (
            f"{layer} does not run check-template-lock-ref, so a consumer on that layer can bump "
            "`ref:` by hand, never sync, and claim a template release its managed files are not on"
        )

    # Groups vocabulary shipped by rhiza.  Any group used in a layer config must
    # appear here; adding a new group requires updating this set too so the review
    # surface stays explicit.
    #
    # Two things a reader should know before relying on these.
    #
    # Nothing in this repository or its bundles passes `--group` or `--no-group` yet: the
    # tags are the enabling half, and the profiles that would use them are a later step.
    # That is not the usual rot risk -- a tag is data rather than a check, so it cannot
    # report success while measuring nothing -- but it does mean the taxonomy is verified
    # only by the three tests below, not by anything executing it.
    #
    # And `--no-group slow`, the advertised quick pass, drops *all* security coverage:
    # bandit and betterleaks are the two `security` hooks and both are `slow`. That is
    # what a quick pass means and it is opt-in per invocation, so it is a documented
    # trade rather than a hole -- but `make fmt` remains the run that checks everything,
    # and CI must never be narrowed to the quick subset.
    _VALID_GROUPS: frozenset[str] = frozenset(["fast", "slow", "format", "lint", "security", "python", "rust", "go"])

    @pytest.mark.parametrize("layer", _LAYER_BUNDLES)
    def test_every_hook_carries_groups(self, root: Path, layer: str) -> None:
        """Every non-tripwire hook must declare ``groups`` so consumers can filter runs.

        prek's ``--group`` / ``--no-group`` flags let a caller execute a subset of hooks
        without maintaining a ``--skip`` list that drifts from the hook set.  That is only
        useful if every hook is tagged: a hook without ``groups`` is invisible to the filter
        and always runs, silently defeating ``--no-group slow`` or ``--group security``.

        ``language: fail`` hooks (tripwires) are exempt: they exist to match *nothing* in
        normal use, so a profile that excludes them by group would never run them either and
        the tagging buys nothing.
        """
        missing = []
        for repo in _layer_precommit(root, layer)["repos"]:
            for hook in repo["hooks"]:
                if hook.get("language") == "fail":
                    continue
                if not hook.get("groups"):
                    missing.append(hook["id"])
        assert not missing, (
            f"{layer}: hooks without groups (invisible to prek --group / --no-group): "
            f"{missing}. Add a groups list; see the vocabulary in "
            f"TestLayerPreCommitConfig._VALID_GROUPS."
        )

    @pytest.mark.parametrize("layer", _LAYER_BUNDLES)
    def test_hook_groups_use_defined_vocabulary(self, root: Path, layer: str) -> None:
        """Every group label must come from the shared vocabulary.

        An ad-hoc label (``["python", "quik"]``) is a typo that neither fails the run nor
        selects the hook under ``--group fast``.  Gating labels here keeps the set small
        and discoverable; a label not in ``_VALID_GROUPS`` requires a deliberate update to
        this test, creating a review surface for the decision.
        """
        unknown: list[str] = []
        for repo in _layer_precommit(root, layer)["repos"]:
            for hook in repo["hooks"]:
                for g in hook.get("groups") or []:
                    if g not in self._VALID_GROUPS:
                        unknown.append(f"{hook['id']}: {g!r}")
        assert not unknown, (
            f"{layer}: hooks use group labels outside the defined vocabulary ({sorted(self._VALID_GROUPS)}): {unknown}"
        )

    @pytest.mark.parametrize("layer", _LAYER_BUNDLES)
    def test_every_hook_is_in_exactly_one_speed_group(self, root: Path, layer: str) -> None:
        """Every non-tripwire hook must be in ``fast`` or ``slow``, but not both.

        ``--no-group slow`` is the idiomatic quick local pass, and the two failure modes it
        has are opposites -- which is the whole reason to reject both ends rather than just
        requiring one of them.

        Verified against prek 0.4.14 rather than reasoned about, because the interesting
        case is counter-intuitive::

            groups: ["fast", "lint"]   --no-group slow ->  runs
            groups: ["slow", ...]      --no-group slow ->  skipped
            (no groups at all)         --no-group slow ->  runs
            groups: ["fast", "slow"]   --no-group slow ->  SKIPPED

        So ``--no-group X`` excludes any hook *carrying* X, not merely one whose only group
        is X. A hook in neither group is invisible to the filter and always runs -- noisy,
        but safe. A hook in **both** is silently dropped from the quick pass, which is the
        dangerous half: tag a security hook that way and it stops running in the pass people
        actually use, with nothing in the output to say so.
        """
        bad = []
        for repo in _layer_precommit(root, layer)["repos"]:
            for hook in repo["hooks"]:
                if hook.get("language") == "fail":
                    continue
                groups = set(hook.get("groups") or [])
                has_fast = "fast" in groups
                has_slow = "slow" in groups
                if has_fast == has_slow:  # neither or both
                    bad.append(
                        f"{hook['id']!r}: groups={sorted(groups)!r} "
                        f"({'both fast and slow' if has_fast else 'neither fast nor slow'})"
                    )
        assert not bad, (
            f"{layer}: hooks must be in exactly one of 'fast' or 'slow' so that "
            f"`prek run --no-group slow` gives a predictable quick-pass subset: {bad}"
        )

    def test_the_mother_repo_does_not_run_check_managed_files(self, root: Path) -> None:
        """The root override must NOT carry the hook, and that is deliberate (#1462).

        rhiza has no `.rhiza/template.lock` -- it *is* the template -- so the hook can never
        fire here. Unlike `check-rhiza-config`, which the reachability test keeps in
        `_INERT_BY_DESIGN` so that a future `template.yml` starts being checked without an
        edit, this one will not change: the mother repo is never a consumer of itself.

        The distinction that decides it is how the inertness would *look*. `check-managed-files`
        declares no `files:` pattern, so prek always hands it the tracked files and it prints
        **Passed** rather than **Skipped** -- a hook reporting success while measuring nothing,
        in the output of the gate this repo runs most. That is the shape of #1535 and #1581,
        and it is worth one assertion to keep it from being added here by symmetry with the
        bundles.
        """
        with (root / ".pre-commit-config.yaml").open(encoding="utf-8") as fh:
            hook_ids = {hook["id"] for repo in yaml.safe_load(fh)["repos"] for hook in repo["hooks"]}
        assert "check-managed-files" not in hook_ids, (
            "the root config adopted check-managed-files, but rhiza has no template.lock so the "
            "hook can never fire -- and with no `files:` pattern it reports Passed, not Skipped, "
            "so it would read as a check while measuring nothing. See CLAUDE.md, "
            "'Enforcing template ownership'."
        )


# ---------------------------------------------------------------------------
# GitLab CI uv-image single-source pinning
# ---------------------------------------------------------------------------


_UV_IMAGE_LITERAL = re.compile(r"ghcr\.io/astral-sh/uv:")
_IMAGE_LINE = re.compile(r"^\s*image:\s*(\S+)")


class TestDevcontainerBundleContent:
    """The devcontainer bundle must ship a coherent, runnable dev-container setup.

    Goes beyond the JSONC non-empty check in TestBundleJsonValidity: it parses
    devcontainer.json (stripping its // comments) and verifies the config actually
    wires up the bootstrap script, a pinned base image, and the non-root user the
    bundle promises — the behaviour a downstream repo relies on after syncing it.
    """

    @pytest.fixture
    def devcontainer_dir(self, root: Path) -> Path:
        """Return the .devcontainer directory inside the devcontainer bundle."""
        d = root / "bundles" / "devcontainer" / ".devcontainer"
        if not d.is_dir():
            pytest.skip("devcontainer bundle not present")
        return d

    @pytest.fixture
    def devcontainer_config(self, devcontainer_dir: Path) -> dict:
        """Parse devcontainer.json, stripping its full-line // comments (JSONC)."""
        raw = (devcontainer_dir / "devcontainer.json").read_text(encoding="utf-8")
        stripped = "\n".join(line for line in raw.splitlines() if not line.lstrip().startswith("//"))
        return json.loads(stripped)

    def test_devcontainer_json_parses(self, devcontainer_config: dict) -> None:
        """devcontainer.json must parse to a named JSON object once comments are stripped."""
        assert isinstance(devcontainer_config, dict), "devcontainer.json must be a JSON object"
        assert devcontainer_config.get("name"), "devcontainer.json must declare a 'name'"

    def test_oncreate_points_to_existing_bootstrap(self, devcontainer_dir: Path, devcontainer_config: dict) -> None:
        """OnCreateCommand must reference a bootstrap script that actually ships in the bundle."""
        on_create = devcontainer_config.get("onCreateCommand")
        assert on_create == ".devcontainer/bootstrap.sh", (
            f"onCreateCommand should run the bundled bootstrap script, got {on_create!r}"
        )
        assert (devcontainer_dir / "bootstrap.sh").exists(), (
            "bootstrap.sh referenced by onCreateCommand is missing from the bundle"
        )

    def test_bootstrap_is_a_shell_script(self, devcontainer_dir: Path) -> None:
        """bootstrap.sh must be a real shell script: a shebang plus the dependency-install step."""
        content = (devcontainer_dir / "bootstrap.sh").read_text(encoding="utf-8")
        assert content.startswith("#!"), "bootstrap.sh must start with a shebang line"
        assert "make install" in content, "bootstrap.sh should install dependencies via 'make install'"

    def test_base_image_is_pinned_python(self, devcontainer_config: dict) -> None:
        """The container image must be a tag-pinned devcontainers Python image."""
        image = devcontainer_config.get("image", "")
        assert "devcontainers/python" in image, f"expected a devcontainers Python base image, got {image!r}"
        assert ":" in image.rsplit("/", 1)[-1], f"base image should pin a tag, got {image!r}"

    def test_remote_user_is_vscode(self, devcontainer_config: dict) -> None:
        """The container must run as the non-root 'vscode' user."""
        assert devcontainer_config.get("remoteUser") == "vscode", "devcontainer should run as the 'vscode' user"

    def test_overlay_ci_triggers_on_devcontainer_changes(self, root: Path) -> None:
        """The github-devcontainer overlay must rebuild the image when .devcontainer/** changes."""
        wf = root / "bundles" / "github-devcontainer" / ".github" / "workflows" / "rhiza_devcontainer.yml"
        if not wf.exists():
            pytest.skip("github-devcontainer overlay not present")
        content = wf.read_text(encoding="utf-8")
        assert ".devcontainer/**" in content, "devcontainer CI overlay should trigger on .devcontainer/** path changes"


class TestDependabotBundleContent:
    """The github bundle's dependabot.yml must only update pyproject.toml dependencies."""

    def test_only_the_uv_ecosystem_is_configured(self, root: Path) -> None:
        """Consumers get Dependabot PRs for pyproject.toml / uv.lock and nothing else.

        The ``github-actions`` ecosystem would bump the template-owned ``rhiza_*.yml``
        workflows in each consumer, which the next sync overwrites and check-managed-files
        rejects; those pins are bumped here and travel through sync.
        """
        config = root / "bundles" / "github-python" / ".github" / "dependabot.yml"
        ecosystems = re.findall(
            r"^\s*-\s*package-ecosystem:\s*[\"']?([\w-]+)", config.read_text(encoding="utf-8"), flags=re.M
        )
        assert ecosystems == ["uv"], f"consumer dependabot.yml must configure only 'uv', got {ecosystems}"

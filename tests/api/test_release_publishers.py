"""Execute the publisher guards from both shipped GitHub release workflows.

The guards are rhiza-task tasks (#1980). These tests run the workflows' own ``run:`` lines
at the workflows' own pin, so they cover what a consumer's release does: the pin, the
environment each step passes, and the decision that comes back.
"""

from __future__ import annotations

import functools
import itertools
import os
import re
import shutil
import subprocess  # nosec B404 - executes repository-owned workflow scripts in fixture projects
import sys
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]
_PATHS = (
    ".github/workflows/rhiza_release.yml",
    "bundles/github/.github/workflows/rhiza_release.yml",
)


@functools.cache
def _cli_unavailable(pin):
    """Return why the pinned CLI cannot run here, or an empty string when it can."""
    probe = subprocess.run(["uvx", pin, "--help"], capture_output=True, text=True, check=False)
    return probe.stderr[-400:] if probe.returncode else ""


def _require_cli(pin):
    """Skip a local offline run; in CI an unrunnable pin fails, or the guards go untested in green."""
    reason = _cli_unavailable(pin)
    if reason and os.environ.get("CI"):
        pytest.fail(f"could not run {pin}:\n{reason}")
    if reason:
        pytest.skip(f"could not run {pin} (offline?):\n{reason}")


def test_an_unrunnable_pin_fails_in_ci_and_skips_elsewhere(monkeypatch):
    """The offline skip must never hide a broken pin from the pull request that broke it."""
    monkeypatch.setattr(sys.modules[__name__], "_cli_unavailable", lambda pin: f"no {pin}")
    monkeypatch.setenv("CI", "true")
    with pytest.raises(pytest.fail.Exception, match="could not run"):
        _require_cli("broken")
    monkeypatch.delenv("CI")
    with pytest.raises(pytest.skip.Exception, match="offline"):
        _require_cli("broken")


@pytest.fixture(params=_PATHS)
def workflow(request, monkeypatch):
    """Load each workflow and export its own rhiza-task pin, as Actions does for every step."""
    definition = yaml.safe_load((_ROOT / request.param).read_text())
    monkeypatch.setenv("RHIZA_TASK", definition["env"]["RHIZA_TASK"])
    return definition


def _step(workflow, job, name):
    """Return a named workflow step."""
    return next(step for step in workflow["jobs"][job]["steps"] if step.get("name") == name)


def _run(step, directory, **environment):
    """Run the actual shell with Actions' fail-fast flags and isolated outputs."""
    if '"$RHIZA_TASK"' in step["run"]:
        _require_cli(os.environ["RHIZA_TASK"])
    output = directory / "github-output"
    output.write_text("")
    result = subprocess.run(
        ["bash", "--noprofile", "--norc", "-e", "-o", "pipefail", "-c", step["run"]],
        cwd=directory,
        env={**os.environ, "GITHUB_OUTPUT": str(output), **environment},
        capture_output=True,
        text=True,
        check=False,
    )
    return result, output.read_text()


def _outputs(text):
    """Parse the single-line outputs used by publisher decisions."""
    return dict(line.split("=", 1) for line in text.splitlines())


def _plan(workflow, directory, *, mode="", buildable="true", private=False, action="action.yml", **environment):
    """Prepare project metadata and execute the publisher configuration guard."""
    classifier = '"Private :: Do Not Upload"' if private else ""
    (directory / "pyproject.toml").write_text(f'[project]\nname="demo"\nclassifiers=[{classifier}]\n')
    if action:
        target = directory / ".github/actions/release-publish" / action
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("runs:\n  using: composite\n  steps:\n    - shell: bash\n      run: exit 1\n")
    result, output = _run(
        _step(workflow, "pypi", "Validate publisher configuration"),
        directory,
        RELEASE_PUBLISHER=mode,
        BUILDABLE=buildable,
        TAG="v1.2.3-rc.1",
        PYPI_REPOSITORY_URL="",
        PYPI_TOKEN="",
        **environment,
    )
    return result, _outputs(output)


# Default/private/disabled decisions are explicit; custom cannot silently skip.
# Split by outcome so neither test branches (#1807).
_MODE_COMBINATIONS = list(itertools.product(("", "pypi", "custom", "none"), ("true", "false"), (True, False)))
_UNBUILDABLE_CUSTOM = [combo for combo in _MODE_COMBINATIONS if combo[:2] == ("custom", "false")]
_DECIDABLE = [combo for combo in _MODE_COMBINATIONS if combo[:2] != ("custom", "false")]


def _expected_plan(mode, buildable, private):
    """Return the outputs the configuration guard must write for a decidable combination."""
    publisher = mode or "pypi"
    publish = publisher != "none" and buildable == "true" and (publisher == "custom" or not private)
    return {
        "publisher": publisher,
        "should_publish": str(publish).lower(),
        "public_pypi": str(publish and publisher == "pypi").lower(),
        "version": "1.2.3-rc.1",
    }


@pytest.mark.parametrize(("mode", "buildable", "private"), _DECIDABLE)
def test_publisher_modes(workflow, tmp_path, mode, buildable, private):
    """Default/private/disabled decisions are explicit."""
    result, output = _plan(workflow, tmp_path, mode=mode, buildable=buildable, private=private)
    assert result.returncode == 0, result.stderr
    assert output == _expected_plan(mode, buildable, private)


@pytest.mark.parametrize(("mode", "buildable", "private"), _UNBUILDABLE_CUSTOM)
def test_custom_publisher_cannot_silently_skip(workflow, tmp_path, mode, buildable, private):
    """A custom publisher on a non-buildable project fails rather than skipping."""
    result, output = _plan(workflow, tmp_path, mode=mode, buildable=buildable, private=private)
    assert result.returncode != 0
    assert not output


@pytest.mark.parametrize("mode", ["unknown", "PyPI", "CUSTOM", " ", "custom\npypi", "$(touch injected)"])
def test_unknown_modes_fail_closed(workflow, tmp_path, mode):
    """Malformed mode values never default to public publishing or execute shell."""
    result, output = _plan(workflow, tmp_path, mode=mode)
    assert result.returncode != 0
    assert not output
    assert not (tmp_path / "injected").exists()


@pytest.mark.parametrize("buildable", ["", "TRUE", "no", "true\n"])
def test_missing_build_output_fails(workflow, tmp_path, buildable):
    """An absent producer output is not equivalent to a non-package project."""
    result, output = _plan(workflow, tmp_path, buildable=buildable)
    assert result.returncode != 0
    assert not output


@pytest.mark.parametrize("action", [None, "action.yml", "action.yaml", "README.txt"])
def test_custom_action_is_required(workflow, tmp_path, action):
    """Both Actions metadata filenames work; missing metadata is fatal."""
    result, output = _plan(workflow, tmp_path, mode="custom", private=True, action=action)
    assert (result.returncode == 0) == (action in {"action.yml", "action.yaml"})
    if result.returncode:
        assert not output


@pytest.mark.parametrize(
    ("endpoint", "token", "valid"),
    [
        ("https://packages.example.org/upload/", "opaque", True),
        ("https://upload.pypi.org/legacy/", "opaque", True),
        ("https://upload.pypi.org/legacy/", "", True),
        ("https://packages.example.org/upload/", "", True),
        ("https://test.pypi.org/legacy/", "", True),
        ("https://packages/upload/", "", True),
        ("https://packages:8443/upload/", "opaque", True),
        ("https://packages.internal./upload/", "opaque", True),
        ("https://10.0.0.1/upload/", "opaque", True),
        ("https://[fd00::1]:8443/upload/", "opaque", True),
        ("https://packages/upload/?channel=stable", "opaque", True),
        ("http://packages.example.org/upload/", "opaque", False),
        ("not-a-url", "opaque", False),
        ("******example.org", "opaque", False),
        ("https://packages.example.org:99999", "opaque", False),
        ("https://packages.example.org:", "opaque", False),
        ("https://packages.example.org/\n", "opaque", False),
    ],
)
def test_legacy_endpoint_configuration(workflow, tmp_path, endpoint, token, valid):
    """Fixed endpoints support tokens or OIDC and never advertise public PyPI."""
    step = _step(workflow, "pypi", "Validate publisher configuration")
    (tmp_path / "pyproject.toml").write_text('[project]\nname="demo"\n')
    result, text = _run(
        step,
        tmp_path,
        RELEASE_PUBLISHER="pypi",
        BUILDABLE="true",
        TAG="v1.2.3",
        PYPI_REPOSITORY_URL=endpoint,
        PYPI_TOKEN=token,
    )
    assert (result.returncode == 0) == valid
    if valid:
        assert _outputs(text)["public_pypi"] == "false"
        assert _outputs(text)["should_publish"] == "true"
    else:
        assert not text
        assert endpoint not in result.stdout + result.stderr


@pytest.mark.parametrize("mode", ["", "pypi"])
@pytest.mark.parametrize(("buildable", "private"), [("false", False), ("false", True), ("true", True)])
@pytest.mark.parametrize("endpoint", ["invalid unused endpoint", "https://packages.example.org/upload/"])
def test_skipped_pypi_does_not_validate_unused_endpoint(workflow, tmp_path, mode, buildable, private, endpoint):
    """Private and unbuildable packages skip without needing valid unused endpoint settings."""
    _plan(workflow, tmp_path, mode=mode, buildable=buildable, private=private)
    if buildable == "false":
        (tmp_path / "pyproject.toml").unlink()
    result, output = _run(
        _step(workflow, "pypi", "Validate publisher configuration"),
        tmp_path,
        RELEASE_PUBLISHER=mode,
        BUILDABLE=buildable,
        TAG="v1.2.3",
        PYPI_REPOSITORY_URL=endpoint,
    )
    assert result.returncode == 0, result.stderr
    decision = _outputs(output)
    assert decision["publisher"] == "pypi"
    assert decision["should_publish"] == "false"
    assert decision["public_pypi"] == "false"


@pytest.mark.parametrize(
    ("files", "valid"),
    [
        (None, False),
        ((), False),
        (("provenance.intoto.jsonl",), False),
        (("demo.whl",), True),
        (("demo.tar.gz",), True),
        (("demo.whl", "demo.tar.gz", "provenance.intoto.jsonl"), True),
    ],
)
def test_distributions_are_required(workflow, tmp_path, files, valid):
    """Absent/empty/provenance-only downloads fail instead of skipping publication."""
    dist = tmp_path / "release-dist"
    if files is not None:
        dist.mkdir()
        for name in files:
            (dist / name).write_bytes(b"already-built")
    result, _ = _run(_step(workflow, "pypi", "Require built distributions"), tmp_path, ARTIFACTS_DIR=str(dist))
    assert (result.returncode == 0) == valid
    if files:
        assert all((dist / name).read_bytes() == b"already-built" for name in files)


def test_a_directory_is_not_a_distribution(workflow, tmp_path):
    """A wheel-shaped directory cannot satisfy the artifact check."""
    dist = tmp_path / "release-dist"
    (dist / "demo.whl").mkdir(parents=True)
    result, _ = _run(_step(workflow, "pypi", "Require built distributions"), tmp_path, ARTIFACTS_DIR=str(dist))
    assert result.returncode != 0


@pytest.mark.parametrize(
    "url",
    [
        "",
        "https://packages.example.org/demo/1.2.3",
        "https://packages.example.org:443/demo?release=1#files",
        "https://8.8.8.8/demo",
        "https://[2606:4700:4700::1111]/demo",
        "https://packages.example.org/a%2Fb",
    ],
)
def test_safe_optional_url(workflow, tmp_path, url):
    """Only the validated optional public URL propagates, unchanged."""
    result, output = _run(_step(workflow, "pypi", "Validate publisher artifact URL"), tmp_path, ARTIFACT_URL=url)
    assert result.returncode == 0, result.stderr
    assert _outputs(output) == ({"artifact_url": url} if url else {})


@pytest.mark.parametrize(
    "url",
    [
        "http://example.org",
        "//example.org",
        "******example.org/path",
        "https://user@example.org",
        "https://@example.org",
        "https://",
        "https://example.org:",
        "https://example.org:abc",
        "https://example.org:0",
        "https://example.org:65536",
        "https://bad_host.example.org",
        "https://-bad.example.org",
        "https://bad..example.org",
        "https://[invalid]/",
        "https://localhost/",
        "https://127.0.0.1/",
        "https://127.1/",
        "https://999.999.999.999/",
        "https://10.0.0.1/",
        "https://[::1]/",
        "https://packages.local/",
        "https://example.org/a b",
        "https://example.org/a\tb",
        "https://example.org/a\nartifact_url=https://evil.example",
        "https://example.org/a\x01b",
        "https://example.org/a\x7fb",
        "https://example.org/a%0Ab",
        "https://example.org/a%20b",
        "https://example.org/<script>",
        "https://example.org/%3E",
        "https://example.org/`shell`",
        "https://example.org\\@evil.example",
        "https://example.org https://other.example",
    ],
)
def test_invalid_url_never_leaks(workflow, tmp_path, url):
    """Malformed/private/credential-bearing URLs fail without printing their contents."""
    result, output = _run(_step(workflow, "pypi", "Validate publisher artifact URL"), tmp_path, ARTIFACT_URL=url)
    assert result.returncode != 0
    assert not output
    assert url not in result.stdout + result.stderr


def _condition(expression, values, *, cancelled=False):
    """Evaluate the workflow's conjunction/disjunction grammar without Python eval."""
    expression = expression.removeprefix("${{").removesuffix("}}").strip()
    expression = expression.replace("!cancelled()", str(not cancelled).lower())
    for key, value in sorted(values.items(), key=lambda item: -len(item[0])):
        expression = expression.replace(key, repr(value))
    terms = []
    for disjunction in expression.split("||"):
        conjunction = []
        for atom in disjunction.split("&&"):
            atom = atom.strip()
            if atom in {"true", "false"}:
                conjunction.append(atom == "true")
                continue
            match = re.fullmatch(r"'([^']*)'\s*(==|!=)\s*'([^']*)'", atom)
            assert match is not None, f"Unsupported expression: {atom}"
            left, operator, right = match.groups()
            conjunction.append((left == right) if operator == "==" else (left != right))
        terms.append(all(conjunction))
    return any(terms)


@pytest.mark.parametrize("job", ["tag", "build", "draft-release", "pypi", "devcontainer"])
@pytest.mark.parametrize("result", ["success", "failure", "skipped", "cancelled"])
@pytest.mark.parametrize("cancelled", [True, False])
def test_finalisation_requires_upload_success(workflow, job, result, cancelled):
    """Every job must succeed, including a local composite upload."""
    finalise = workflow["jobs"]["finalise-release"]
    assert set(finalise["needs"]) == {"tag", "build", "draft-release", "pypi", "devcontainer"}
    values = {f"needs.{name}.result": "success" for name in finalise["needs"]}
    values[f"needs.{job}.result"] = result
    assert _condition(finalise["if"], values, cancelled=cancelled) == (not cancelled and result == "success")


# The publisher contract, one property per test (#1798). These were a single E-rated function
# (CC 38), where the first failing assertion hid every later one.
_RELEASE_JOBS = ("build", "draft-release", "pypi", "devcontainer", "finalise-release")
_PUBLISHER_ORDER = (
    "Checkout Code",
    "Install uv",
    "Validate publisher configuration",
    "Download dist artifact",
    "Require built distributions",
    "Publish with repository action",
    "Validate publisher artifact URL",
)
_GUARD_COMMANDS = (
    ("Validate publisher configuration", "validate-publisher"),
    ("Require built distributions", "require-distributions"),
    ("Validate publisher artifact URL", "validate-artifact-url"),
)


def test_publisher_job_contract(workflow):
    """The publisher runs in the release environment with release OIDC and nothing more."""
    publisher = workflow["jobs"]["pypi"]
    assert publisher["environment"] == "release"
    assert publisher["permissions"] == {"contents": "read", "id-token": "write"}
    assert not publisher.get("continue-on-error")
    assert not publisher.get("env")
    assert publisher["outputs"]["artifact_url"] == "${{ steps.artifact_url.outputs.artifact_url }}"
    assert publisher["outputs"]["publisher"] == "${{ steps.publisher.outputs.publisher }}"
    assert workflow["jobs"]["build"]["outputs"]["buildable"] == "${{ steps.buildable.outputs.buildable }}"


def test_publish_credentials_secret_is_optional(workflow):
    """Callers without a custom publisher need not declare its credentials."""
    triggers = workflow.get("on") or workflow[True]
    assert triggers["workflow_call"]["secrets"]["RELEASE_PUBLISH_CREDENTIALS"]["required"] is False


@pytest.mark.parametrize("job", _RELEASE_JOBS)
def test_release_jobs_check_out_the_verified_tag(workflow, job):
    """Every job after tagging builds or publishes exactly the tagged commit."""
    assert _step(workflow, job, "Checkout Code")["with"]["ref"] == "refs/tags/${{ needs.tag.outputs.tag }}"


def test_publisher_checkout_does_not_persist_credentials(workflow):
    """The job holding release OIDC leaves no git token on disk."""
    assert _step(workflow, "pypi", "Checkout Code")["with"]["persist-credentials"] is False


def test_publisher_steps_run_in_order(workflow):
    """Guards run before the download, and the URL check after the publish."""
    names = [step["name"] for step in workflow["jobs"]["pypi"]["steps"]]
    positions = [names.index(name) for name in _PUBLISHER_ORDER]
    assert positions == sorted(positions)


@pytest.mark.parametrize(("name", "command"), _GUARD_COMMANDS)
def test_publisher_guards_run_the_pinned_cli(workflow, name, command):
    """Each guard is a rhiza-task task at the workflow's own pin, unconditional on a skip."""
    assert _step(workflow, "pypi", name)["run"].strip() == f'uvx "$RHIZA_TASK" {command} --strict'
    assert re.fullmatch(r"rhiza-task@\d+\.\d+\.\d+", workflow["env"]["RHIZA_TASK"])


def test_the_publisher_installs_uv_without_a_cache(workflow):
    """The job holding release OIDC must not restore a cache a pull request could have written."""
    step = _step(workflow, "pypi", "Install uv")
    assert re.fullmatch(r"astral-sh/setup-uv@[0-9a-f]{40}", step["uses"])
    assert step["with"]["enable-cache"] is False
    assert not step.get("if")


def test_the_publisher_checks_out_only_the_release_tag(workflow):
    """The guards come with the CLI, so no second repository is checked out beside the tag."""
    checkouts = [s for s in workflow["jobs"]["pypi"]["steps"] if s.get("uses", "").startswith("actions/checkout@")]
    assert [c["name"] for c in checkouts] == ["Checkout Code"]
    assert "path" not in checkouts[0]["with"]


def test_draft_release_download_is_required_when_buildable(workflow):
    """A project that built artifacts cannot draft a release without them.

    ``artifacts`` rather than ``buildable``: a Rust crate is attested and attached too, but
    only a Python distribution goes to the publish job (#1847).
    """
    draft_download = _step(workflow, "draft-release", "Download dist artifact")
    assert not draft_download.get("continue-on-error")
    assert draft_download["if"] == "needs.build.outputs.artifacts == 'true'"


def test_repository_action_receives_the_downloaded_artifacts(workflow):
    """The custom action gets the tag-verified download and scoped credentials only."""
    download = _step(workflow, "pypi", "Download dist artifact")
    action = _step(workflow, "pypi", "Publish with repository action")
    assert download["with"] == {"name": "dist", "path": "${{ github.workspace }}/release-dist"}
    assert action["uses"] == "./.github/actions/release-publish"
    assert action["with"] == {
        "artifacts-dir": download["with"]["path"],
        "tag": "${{ needs.tag.outputs.tag }}",
        "version": "${{ steps.publisher.outputs.version }}",
        "credentials": "${{ secrets.RELEASE_PUBLISH_CREDENTIALS }}",
    }
    assert action["env"] == {"RHIZA_RELEASE_PUBLISH_VARS": "${{ toJSON(vars) }}"}


def test_publisher_steps_fail_closed_and_never_rebuild(workflow):
    """No step may swallow a failure, rebuild, dump secrets or interpolate into shell."""
    for step in workflow["jobs"]["pypi"]["steps"]:
        assert not step.get("continue-on-error")
        assert "uv build" not in step.get("run", "")
        assert "toJSON(secrets)" not in str(step)
        assert "${{" not in step.get("run", "")


def test_pypi_publish_uses_scoped_credentials(workflow):
    """The PyPI token reaches the publish step only, never the configuration guard."""
    pypi = _step(workflow, "pypi", "Publish to PyPI")
    configuration = _step(workflow, "pypi", "Validate publisher configuration")
    assert "PYPI_TOKEN" not in configuration.get("env", {})
    assert pypi["with"]["repository-url"] == "${{ vars.PYPI_REPOSITORY_URL }}"
    assert pypi["with"]["password"] == "${{ secrets.PYPI_TOKEN }}"  # noqa: S105 - Actions expression, not a token


@pytest.mark.parametrize(
    ("mode", "publish"), list(itertools.product(("pypi", "custom", "crates", "none"), ("true", "false")))
)
def test_publisher_step_conditions(workflow, mode, publish):
    """Each publish path runs only for its own mode, and only when publishing."""
    values = {"steps.publisher.outputs.publisher": mode, "steps.publisher.outputs.should_publish": publish}
    custom = mode == "custom" and publish == "true"
    crates = mode == "crates" and publish == "true"
    expected = {
        "Publish with repository action": custom,
        "Publish to PyPI": mode == "pypi" and publish == "true",
        "Install the Rust toolchain": crates,
        "Authenticate to crates.io": crates,
        "Publish to crates.io": crates,
        "Download dist artifact": publish == "true",
        "Require built distributions": publish == "true",
        "Validate publisher artifact URL": custom,
    }
    actual = {name: _condition(_step(workflow, "pypi", name)["if"], values) for name in expected}
    assert actual == expected


@pytest.mark.parametrize("message", ["", "### Published Package\n\n<https://packages.example.org/demo>"])
def test_optional_notes_do_not_abort_finalisation(workflow, tmp_path, message):
    """Empty final notes still reach gh release edit under bash -e."""
    gh = tmp_path / "gh"
    gh.write_text(
        '#!/bin/bash\nif [[ "$2" == "view" ]]; then echo "Existing notes"; '
        'else printf "%s\\n" "$@" > gh-arguments; fi\n'
    )
    gh.chmod(0o755)
    result, _ = _run(
        _step(workflow, "finalise-release", "Publish Release"),
        tmp_path,
        PATH=f"{tmp_path}:{os.environ['PATH']}",
        TAG="v1.2.3",
        DEVCONTAINER_MSG="",
        PYPI_MSG="",
        CUSTOM_MSG=message,
    )
    assert result.returncode == 0, result.stderr
    assert "--draft=false" in (tmp_path / "gh-arguments").read_text()
    notes = (tmp_path / "release-notes.md").read_text()
    assert notes == "Existing notes" + (f"\n\n{message}" if message else "")


def test_custom_notes_only_use_validated_url(workflow, tmp_path):
    """A custom release never infers a public package link from project metadata."""
    step = _step(workflow, "finalise-release", "Generate Custom Publisher Link")
    url = "https://packages.example.org/demo?a=b&version=1"
    result, output = _run(step, tmp_path, ARTIFACT_URL=url)
    assert result.returncode == 0
    assert f"<{url}>" in output
    assert "pypi.org" not in output
    assert step["env"] == {"ARTIFACT_URL": "${{ needs.pypi.outputs.artifact_url }}"}
    pypi = _step(workflow, "finalise-release", "Generate PyPI Link")
    for mode in ("custom", "none", "pypi"):
        values = {
            "needs.pypi.outputs.publisher": mode,
            "needs.pypi.outputs.should_publish": "true",
            "needs.pypi.result": "success",
            "needs.pypi.outputs.artifact_url": url,
        }
        assert _condition(pypi["if"], values) == (mode == "pypi")
        assert _condition(step["if"], values) == (mode == "custom")


@pytest.mark.parametrize("tag", ["v1.2.3", "v1.2.3-rc.1", "v1.2.3\npublisher=pypi", "$(touch injected)", "main"])
def test_reusable_tag_is_passed_without_shell_interpolation(workflow, tmp_path, tag):
    """The reusable tag input cannot inject shell or additional job outputs."""
    result, output = _run(
        _step(workflow, "tag", "Set Tag Variable"), tmp_path, INPUT_TAG=tag, GITHUB_REF="refs/tags/v9.9.9"
    )
    if tag in {"v1.2.3", "v1.2.3-rc.1"}:
        assert result.returncode == 0
        assert _outputs(output) == {"tag": tag}
    else:
        assert result.returncode != 0
        assert not output
    assert not (tmp_path / "injected").exists()


def test_no_placeholder_publisher_is_shipped():
    """Every bundle leaves both custom-action metadata paths owned by the repository."""
    assert not (_ROOT / ".github/actions/release-publish").exists()
    for bundle in (_ROOT / "bundles").iterdir():
        assert not (bundle / ".github/actions/release-publish").exists()


@pytest.mark.parametrize(("mode", "buildable", "success"), [("", "false", True), ("none", "true", True)])
def test_no_package_metadata_is_required_when_disabled(workflow, tmp_path, mode, buildable, success):
    """Non-package projects can finalise without installing a Python project."""
    result, text = _run(
        _step(workflow, "pypi", "Validate publisher configuration"),
        tmp_path,
        RELEASE_PUBLISHER=mode,
        BUILDABLE=buildable,
        TAG="v1.2.3",
        PYPI_REPOSITORY_URL="",
        PYPI_TOKEN="",
    )
    assert (result.returncode == 0) == success
    assert _outputs(text)["should_publish"] == "false"
    finalise = workflow["jobs"]["finalise-release"]
    assert all("uv sync" not in step.get("run", "") for step in finalise["steps"])
    assert _condition(finalise["if"], {f"needs.{job}.result": "success" for job in finalise["needs"]})


def test_publisher_steps_run_from_the_workspace_root(workflow):
    """No working-directory default or override moves the guards' relative paths."""
    assert not workflow.get("defaults", {}).get("run", {}).get("working-directory")
    assert not workflow["jobs"]["pypi"].get("defaults", {}).get("run", {}).get("working-directory")
    for step in workflow["jobs"]["pypi"]["steps"]:
        assert "working-directory" not in step


_SAFE_ERROR = "::error::Missing or invalid publisher configuration or output file"


@pytest.mark.parametrize("contents", [None, "credential = [broken", "project = 1", "[project]\nclassifiers = 1"])
def test_bad_metadata_fails_without_echoing_it(workflow, tmp_path, contents):
    """Missing or malformed metadata stops a PyPI release and is never printed."""
    metadata = tmp_path / "pyproject.toml"
    metadata.unlink(missing_ok=True)  # the API suite's autouse sandbox may have written one
    if contents is not None:
        metadata.write_text(contents)
    step = _step(workflow, "pypi", "Validate publisher configuration")
    result, output = _run(step, tmp_path, RELEASE_PUBLISHER="", BUILDABLE="true", TAG="v1.2.3", PYPI_REPOSITORY_URL="")
    assert result.returncode != 0
    assert not output
    assert "credential" not in result.stdout + result.stderr


@pytest.mark.parametrize("name", [name for name, _ in _GUARD_COMMANDS])
def test_a_guard_without_its_environment_fails(workflow, tmp_path, monkeypatch, name):
    """A step that lost its ``env:`` is a broken workflow, not a reason to publish unchecked."""
    step = _step(workflow, "pypi", name)
    for variable in step["env"]:
        monkeypatch.delenv(variable, raising=False)
    result, output = _run(step, tmp_path)
    assert result.returncode != 0
    assert not output
    assert _SAFE_ERROR in result.stdout + result.stderr


@pytest.mark.parametrize(("filename", "ok"), [("demo-1.2.3.crate", True), ("demo.whl", False), (None, False)])
def test_the_crates_publisher_requires_a_crate(workflow, tmp_path, filename, ok):
    """A wheel does not count as something crates.io can publish."""
    dist = tmp_path / "release-dist"
    dist.mkdir()
    if filename:
        (dist / filename).write_bytes(b"built")
    step = _step(workflow, "pypi", "Require built distributions")
    result, _ = _run(step, tmp_path, ARTIFACTS_DIR=str(dist), RELEASE_PUBLISHER="crates")
    assert (result.returncode == 0) == ok


@pytest.mark.parametrize("mode", ["custom", "none"])
def test_other_modes_ignore_stale_pypi_settings(workflow, tmp_path, mode):
    """Unrelated legacy credentials/config cannot redirect custom uploads to PyPI."""
    _plan(workflow, tmp_path, mode=mode)
    result, text = _run(
        _step(workflow, "pypi", "Validate publisher configuration"),
        tmp_path,
        RELEASE_PUBLISHER=mode,
        BUILDABLE="true",
        TAG="v1.2.3",
        PYPI_REPOSITORY_URL="invalid old feed",
        PYPI_TOKEN="",
    )
    assert result.returncode == 0
    assert _outputs(text)["publisher"] == mode
    assert _outputs(text)["public_pypi"] == "false"


def test_failed_custom_composite_leaves_release_draft(workflow, tmp_path):
    """A failing repository-owned upload propagates through the finalisation condition."""
    result, _ = _plan(workflow, tmp_path, mode="custom")
    assert result.returncode == 0
    action = yaml.safe_load((tmp_path / ".github/actions/release-publish/action.yml").read_text())
    upload, _ = _run(action["runs"]["steps"][0], tmp_path)
    assert upload.returncode == 1
    step = _step(workflow, "pypi", "Publish with repository action")
    assert not step.get("continue-on-error")
    finalise = workflow["jobs"]["finalise-release"]
    values = {f"needs.{job}.result": "success" for job in finalise["needs"]}
    values["needs.pypi.result"] = "failure" if upload.returncode else "success"
    assert not _condition(finalise["if"], values)


@pytest.mark.parametrize("endpoint", ["", "https://packages.example.org/upload/"])
def test_legacy_and_public_pypi_notes(workflow, tmp_path, endpoint):
    """The legacy feed link remains compatible while default uploads link to PyPI."""
    (tmp_path / "pyproject.toml").write_text('[project]\nname="demo"\n')
    result, output = _run(
        _step(workflow, "finalise-release", "Generate PyPI Link"),
        tmp_path,
        TAG="v1.2.3",
        REPO_URL=endpoint,
    )
    assert result.returncode == 0
    assert (endpoint or "https://pypi.org/project/demo/1.2.3/") in output
    assert ("Custom Feed Package" if endpoint else "PyPI Package") in output


# crates.io (#1847): opt-in, Rust only, trusted publishing.


@pytest.mark.parametrize(("artifacts", "publish"), [("true", "true"), ("false", "false")])
def test_crates_publishes_a_rust_release_through_the_workflow(workflow, tmp_path, artifacts, publish):
    """The guard step forwards the build's layer and artifacts to the crates decision."""
    result, outputs = _plan(workflow, tmp_path, mode="crates", buildable="false", LAYER="rust", ARTIFACTS=artifacts)
    assert result.returncode == 0, result.stderr
    assert outputs["publisher"] == "crates"
    assert outputs["should_publish"] == publish
    assert outputs["public_pypi"] == "false"


def test_crates_on_a_python_release_fails_closed(workflow, tmp_path):
    """A mis-set variable on a Python project fails the release rather than skipping it."""
    result, outputs = _plan(workflow, tmp_path, mode="crates", LAYER="python", ARTIFACTS="true")
    assert result.returncode == 1
    assert "requires the Rust layer" in result.stdout + result.stderr
    assert not outputs


def test_the_guard_reads_layer_and_artifacts_from_the_build(workflow):
    """Both are build-job outputs, never values a caller could set."""
    env = _step(workflow, "pypi", "Validate publisher configuration")["env"]
    assert env["LAYER"] == "${{ needs.build.outputs.layer }}"
    assert env["ARTIFACTS"] == "${{ needs.build.outputs.artifacts }}"
    required = _step(workflow, "pypi", "Require built distributions")["env"]
    assert required["RELEASE_PUBLISHER"] == "${{ steps.publisher.outputs.publisher }}"


def test_the_crates_token_is_minted_by_oidc_and_reaches_only_the_publish(workflow):
    """No long-lived registry secret: the token comes from trusted publishing, scoped to one step."""
    auth = _step(workflow, "pypi", "Authenticate to crates.io")
    assert auth["uses"].startswith("rust-lang/crates-io-auth-action@")
    assert re.fullmatch(r"rust-lang/crates-io-auth-action@[0-9a-f]{40}", auth["uses"])
    holders = [s["name"] for s in workflow["jobs"]["pypi"]["steps"] if "CARGO_REGISTRY_TOKEN" in s.get("env", {})]
    assert holders == ["Publish to crates.io"]
    publish = _step(workflow, "pypi", "Publish to crates.io")
    assert publish["env"]["CARGO_REGISTRY_TOKEN"] == "${{ steps.crates_auth.outputs.token }}"  # noqa: S105
    assert "CARGO_REGISTRY_TOKEN" not in str(workflow.get("on") or workflow[True])


@pytest.mark.parametrize(
    ("lockfile", "expected"), [(True, "publish --workspace --locked"), (False, "publish --workspace")]
)
def test_cargo_publish_follows_the_lockfile(workflow, tmp_path, lockfile, expected):
    """``--locked`` exactly when a Cargo.lock is committed, as dist-check packaged it."""
    bindir = tmp_path / "bin"
    bindir.mkdir()
    log = tmp_path / "cargo.log"
    fake = bindir / "cargo"
    fake.write_text(f'#!/bin/sh\necho "$@" > "{log}"\n')
    fake.chmod(0o755)
    project = tmp_path / "project"
    project.mkdir()
    if lockfile:
        (project / "Cargo.lock").write_text("")
    result, _ = _run(
        _step(workflow, "pypi", "Publish to crates.io"),
        project,
        PATH=f"{bindir}{os.pathsep}{os.environ['PATH']}",
        CARGO_REGISTRY_TOKEN="test",  # noqa: S106 - a fixture value for a fake cargo
    )
    assert result.returncode == 0, result.stderr
    assert log.read_text().strip() == expected


# The documented custom action (#1980): run, not just parsed, so the example cannot rot.


@pytest.fixture(scope="module")
def example_action():
    """Return the example composite action from the architecture page."""
    page = (_ROOT / "docs/reference/ARCHITECTURE.md").read_text(encoding="utf-8")
    fences = re.findall(r"<!-- release-publish-example -->\n```yaml\n(.*?)```", page, re.DOTALL)
    assert len(fences) == 1
    return yaml.safe_load(fences[0])


def test_the_example_action_takes_what_the_workflow_passes(workflow, example_action):
    """Its inputs are exactly the ones the release job supplies."""
    assert set(example_action["inputs"]) == set(_step(workflow, "pypi", "Publish with repository action")["with"])


@pytest.fixture
def run_example(example_action, tmp_path):
    """Return a runner for the example's upload step, with a fake ``uv`` recording its arguments."""
    dist, bindir, log = tmp_path / "release-dist", tmp_path / "bin", tmp_path / "uv.log"
    dist.mkdir()
    bindir.mkdir()
    for name in ("demo-1.2.3.whl", "demo-1.2.3.tar.gz", "provenance.intoto.jsonl"):
        (dist / name).write_bytes(b"built")
    fake = bindir / "uv"
    fake.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" > "{log}"\n')
    fake.chmod(0o755)

    def run(token, variables):
        """Run the step and return its exit status and the arguments ``uv`` received."""
        result, _ = _run(
            example_action["runs"]["steps"][0],
            tmp_path,
            PATH=f"{bindir}{os.pathsep}{os.environ['PATH']}",
            ARTIFACTS_DIR=str(dist),
            UV_PUBLISH_TOKEN=token,
            RHIZA_RELEASE_PUBLISH_VARS=variables,
        )
        return result.returncode, log.read_text().splitlines() if log.exists() else []

    return run


@pytest.mark.skipif(shutil.which("jq") is None, reason="the example reads its variables with jq")
def test_the_example_action_uploads_only_the_distributions(run_example, tmp_path):
    """The wheel and sdist go to the configured index; the provenance stays behind."""
    status, arguments = run_example("token", '{"PACKAGE_INDEX_URL": "https://packages.example.org/upload/"}')
    dist = tmp_path / "release-dist"
    assert status == 0
    assert arguments == [
        "publish",
        "--publish-url",
        "https://packages.example.org/upload/",
        str(dist / "demo-1.2.3.whl"),
        str(dist / "demo-1.2.3.tar.gz"),
    ]


@pytest.mark.parametrize(
    ("token", "variables"), [("", '{"PACKAGE_INDEX_URL": "https://packages.example.org/"}'), ("token", "{}")]
)
def test_the_example_action_fails_when_unconfigured(run_example, token, variables):
    """A missing secret or variable stops the release before anything is uploaded."""
    status, arguments = run_example(token, variables)
    assert status != 0
    assert arguments == []

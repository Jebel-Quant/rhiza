"""Execute the publisher guards from both shipped GitHub release workflows."""

from __future__ import annotations

import itertools
import os
import re
import shutil
import subprocess  # nosec B404 - executes repository-owned workflow scripts in fixture projects
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]
_PATHS = (
    ".github/workflows/rhiza_release.yml",
    "bundles/github/.github/workflows/rhiza_release.yml",
)
_HELPER = Path("bundles/github/.rhiza/scripts/release_publish.py")


@pytest.fixture(params=_PATHS)
def workflow(request, tmp_path):
    """Load each workflow and materialize its independent sparse tooling checkout."""
    definition = yaml.safe_load((_ROOT / request.param).read_text())
    checkout = _step(definition, "pypi", "Checkout publisher guards")["with"]
    script = tmp_path / checkout["path"] / _HELPER
    script.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(_ROOT / _HELPER, script)
    assert not script.is_symlink()
    # The API autouse fixture syncs today's bundles; model an older caller instead.
    (tmp_path / ".rhiza/scripts/release_publish.py").unlink(missing_ok=True)
    return definition


def _step(workflow, job, name):
    """Return a named workflow step."""
    return next(step for step in workflow["jobs"][job]["steps"] if step.get("name") == name)


def _run(step, directory, **environment):
    """Run the actual shell with Actions' fail-fast flags and isolated outputs."""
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
    """Fixed endpoints support tokens or OIDC and never advertise public PyPI or feed conda."""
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


@pytest.mark.parametrize(
    ("enabled", "publish", "public", "result"),
    list(itertools.product(("", "true", "false"), ("true", "false"), ("true", "false"), ("success", "failure"))),
)
def test_conda_only_follows_public_pypi(workflow, tmp_path, enabled, publish, public, result):
    """Conda excludes custom publishers, legacy feeds, disabled and failed uploads."""
    completed, output = _run(
        _step(workflow, "conda", "Check if conda recipe should be generated"),
        tmp_path,
        PUBLISH_CONDA=enabled,
        SHOULD_PUBLISH=publish,
        PUBLIC_PYPI=public,
        PUBLISH_RESULT=result,
    )
    assert completed.returncode == 0
    expected = enabled != "false" and publish == public == "true" and result == "success"
    assert _outputs(output)["should_generate"] == str(expected).lower()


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


@pytest.mark.parametrize("job", ["tag", "build", "draft-release", "pypi", "devcontainer", "conda"])
@pytest.mark.parametrize("result", ["success", "failure", "skipped", "cancelled"])
@pytest.mark.parametrize("cancelled", [True, False])
def test_finalisation_requires_upload_success(workflow, job, result, cancelled):
    """Optional conda cannot mask failures, including a failed local composite upload."""
    finalise = workflow["jobs"]["finalise-release"]
    assert set(finalise["needs"]) == {"tag", "build", "draft-release", "pypi", "devcontainer", "conda"}
    values = {f"needs.{name}.result": "success" for name in finalise["needs"]}
    values[f"needs.{job}.result"] = result
    assert _condition(finalise["if"], values, cancelled=cancelled) == (
        not cancelled and (job == "conda" or result == "success")
    )


# The publisher contract, one property per test (#1798). These were a single E-rated function
# (CC 38), where the first failing assertion hid every later one.
_RELEASE_JOBS = ("build", "draft-release", "pypi", "conda", "devcontainer", "finalise-release")
_PUBLISHER_ORDER = (
    "Checkout Code",
    "Checkout publisher guards",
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
def test_publisher_guards_run_the_pinned_helper(workflow, name, command):
    """Each guard runs the helper from the independent tooling checkout."""
    assert _step(workflow, "pypi", name)["run"].strip() == (
        f"python3 .rhiza-release-tools/bundles/github/.rhiza/scripts/release_publish.py {command}"
    )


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
        CONDA_MSG="",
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


@pytest.mark.parametrize("caller_helper", [None, "raise RuntimeError('wrong caller helper')\n"])
@pytest.mark.parametrize("mode", ["", "custom", "none"])
def test_caller_helper_is_never_required_or_executed(workflow, tmp_path, caller_helper, mode):
    """Old tags and unsynced or incompatible caller helpers cannot break publishing guards."""
    helper = tmp_path / ".rhiza/scripts/release_publish.py"
    if caller_helper is not None:
        helper.parent.mkdir(parents=True, exist_ok=True)
        helper.write_text(caller_helper)
    result, output = _plan(workflow, tmp_path, mode=mode)
    assert result.returncode == 0, result.stderr
    assert output["publisher"] == (mode or "pypi")
    assert output["should_publish"] == str(mode != "none").lower()
    assert helper.exists() == (caller_helper is not None)
    if caller_helper is not None:
        assert helper.read_text() == caller_helper


# The already-published provider revision is distinct from the caller's tag checkout.
# One property per test (#1807).


@pytest.fixture
def caller_checkout(workflow):
    """Return the publisher job's checkout of the caller's tag."""
    return _step(workflow, "pypi", "Checkout Code")


@pytest.fixture
def tooling_checkout(workflow):
    """Return the publisher job's independent checkout of the guard scripts."""
    return _step(workflow, "pypi", "Checkout publisher guards")


def test_tooling_checkout_uses_the_caller_checkout_action(caller_checkout, tooling_checkout):
    """Both checkouts use the same pinned checkout action."""
    assert tooling_checkout["uses"] == caller_checkout["uses"]


def test_tooling_checkout_is_a_sparse_credential_free_provider_checkout(tooling_checkout):
    """The tooling checkout fetches only the guard scripts from rhiza, beside the caller's tree."""
    assert tooling_checkout["with"] == {
        "repository": "jebel-quant/rhiza",
        "ref": tooling_checkout["with"]["ref"],
        "path": ".rhiza-release-tools",
        "sparse-checkout": "bundles/github/.rhiza/scripts",
        "persist-credentials": False,
    }


def test_tooling_checkout_is_pinned_to_a_commit(tooling_checkout):
    """The provider revision is an immutable commit SHA, not a movable ref."""
    assert re.fullmatch(r"[0-9a-f]{40}", tooling_checkout["with"]["ref"])


def test_caller_checkout_is_the_tag_at_the_workspace_root(caller_checkout):
    """The caller's checkout stays the verified tag, in the default path."""
    assert "path" not in caller_checkout["with"]
    assert caller_checkout["with"]["ref"] == "refs/tags/${{ needs.tag.outputs.tag }}"


def test_tooling_checkout_is_unconditional(tooling_checkout):
    """The guards are always fetched, and a failed fetch fails the job."""
    assert not tooling_checkout.get("if")
    assert not tooling_checkout.get("continue-on-error")


def test_publisher_steps_run_from_the_workspace_root(workflow):
    """No working-directory default or override moves the guards' relative paths."""
    assert not workflow.get("defaults", {}).get("run", {}).get("working-directory")
    assert not workflow["jobs"]["pypi"].get("defaults", {}).get("run", {}).get("working-directory")
    for step in workflow["jobs"]["pypi"]["steps"]:
        assert "working-directory" not in step


def test_pinned_helper_matches_tested_source(workflow):
    """When history is available, the immutable tooling pin must contain the tested implementation."""
    revision = _step(workflow, "pypi", "Checkout publisher guards")["with"]["ref"]
    available = subprocess.run(
        ["git", "cat-file", "-e", f"{revision}^{{commit}}"],
        cwd=_ROOT,
        capture_output=True,
        check=False,
    )
    if available.returncode:
        pytest.skip("Pinned tooling commit unavailable in this checkout; requires full git history")
    result = subprocess.run(
        ["git", "show", f"{revision}:{_HELPER.as_posix()}"],
        cwd=_ROOT,
        capture_output=True,
        check=True,
    )
    assert result.stdout == (_ROOT / _HELPER).read_bytes()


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
    assert "requires the Rust layer" in result.stderr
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

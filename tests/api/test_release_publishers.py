"""Execute the publisher guards from both shipped GitHub release workflows.

The guards are rhiza-task tasks (#1980). These tests run the workflows' own ``run:`` lines
at the workflows' own pin, so they cover what a consumer's release does: the pin, the
environment each step passes, and the decision that comes back.
"""

from __future__ import annotations

import itertools
import re

import pytest

from tests.release_workflow import condition_holds, find_step, parse_outputs, plan_release, require_cli, run_step


def test_an_unrunnable_pin_fails_in_ci_and_skips_elsewhere(monkeypatch):
    """The offline skip must never hide a broken pin from the pull request that broke it."""
    monkeypatch.setattr("tests.release_workflow._cli_unavailable", lambda pin: f"no {pin}")
    monkeypatch.setenv("CI", "true")
    with pytest.raises(pytest.fail.Exception, match="could not run"):
        require_cli("broken")
    monkeypatch.delenv("CI")
    with pytest.raises(pytest.skip.Exception, match="offline"):
        require_cli("broken")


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
    result, output = plan_release(workflow, tmp_path, mode=mode, buildable=buildable, private=private)
    assert result.returncode == 0, result.stderr
    assert output == _expected_plan(mode, buildable, private)


@pytest.mark.parametrize(("mode", "buildable", "private"), _UNBUILDABLE_CUSTOM)
def test_custom_publisher_cannot_silently_skip(workflow, tmp_path, mode, buildable, private):
    """A custom publisher on a non-buildable project fails rather than skipping."""
    result, output = plan_release(workflow, tmp_path, mode=mode, buildable=buildable, private=private)
    assert result.returncode != 0
    assert not output


@pytest.mark.parametrize("mode", ["unknown", "PyPI", "CUSTOM", " ", "custom\npypi", "$(touch injected)"])
def test_unknown_modes_fail_closed(workflow, tmp_path, mode):
    """Malformed mode values never default to public publishing or execute shell."""
    result, output = plan_release(workflow, tmp_path, mode=mode)
    assert result.returncode != 0
    assert not output
    assert not (tmp_path / "injected").exists()


@pytest.mark.parametrize("buildable", ["", "TRUE", "no", "true\n"])
def test_missing_build_output_fails(workflow, tmp_path, buildable):
    """An absent producer output is not equivalent to a non-package project."""
    result, output = plan_release(workflow, tmp_path, buildable=buildable)
    assert result.returncode != 0
    assert not output


@pytest.mark.parametrize("action", [None, "action.yml", "action.yaml", "README.txt"])
def test_custom_action_is_required(workflow, tmp_path, action):
    """Both Actions metadata filenames work; missing metadata is fatal."""
    result, output = plan_release(workflow, tmp_path, mode="custom", private=True, action=action)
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
    step = find_step(workflow, "pypi", "Validate publisher configuration")
    (tmp_path / "pyproject.toml").write_text('[project]\nname="demo"\n')
    result, text = run_step(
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
        assert parse_outputs(text)["public_pypi"] == "false"
        assert parse_outputs(text)["should_publish"] == "true"
    else:
        assert not text
        assert endpoint not in result.stdout + result.stderr


@pytest.mark.parametrize("mode", ["", "pypi"])
@pytest.mark.parametrize(("buildable", "private"), [("false", False), ("false", True), ("true", True)])
@pytest.mark.parametrize("endpoint", ["invalid unused endpoint", "https://packages.example.org/upload/"])
def test_skipped_pypi_does_not_validate_unused_endpoint(workflow, tmp_path, mode, buildable, private, endpoint):
    """Private and unbuildable packages skip without needing valid unused endpoint settings."""
    plan_release(workflow, tmp_path, mode=mode, buildable=buildable, private=private)
    if buildable == "false":
        (tmp_path / "pyproject.toml").unlink()
    result, output = run_step(
        find_step(workflow, "pypi", "Validate publisher configuration"),
        tmp_path,
        RELEASE_PUBLISHER=mode,
        BUILDABLE=buildable,
        TAG="v1.2.3",
        PYPI_REPOSITORY_URL=endpoint,
    )
    assert result.returncode == 0, result.stderr
    decision = parse_outputs(output)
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
    result, _ = run_step(find_step(workflow, "pypi", "Require built distributions"), tmp_path, ARTIFACTS_DIR=str(dist))
    assert (result.returncode == 0) == valid
    if files:
        assert all((dist / name).read_bytes() == b"already-built" for name in files)


def test_a_directory_is_not_a_distribution(workflow, tmp_path):
    """A wheel-shaped directory cannot satisfy the artifact check."""
    dist = tmp_path / "release-dist"
    (dist / "demo.whl").mkdir(parents=True)
    result, _ = run_step(find_step(workflow, "pypi", "Require built distributions"), tmp_path, ARTIFACTS_DIR=str(dist))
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
    result, output = run_step(
        find_step(workflow, "pypi", "Validate publisher artifact URL"), tmp_path, ARTIFACT_URL=url
    )
    assert result.returncode == 0, result.stderr
    assert parse_outputs(output) == ({"artifact_url": url} if url else {})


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
    result, output = run_step(
        find_step(workflow, "pypi", "Validate publisher artifact URL"), tmp_path, ARTIFACT_URL=url
    )
    assert result.returncode != 0
    assert not output
    assert url not in result.stdout + result.stderr


_GUARD_COMMANDS = (
    ("Validate publisher configuration", "validate-publisher"),
    ("Require built distributions", "require-distributions"),
    ("Validate publisher artifact URL", "validate-artifact-url"),
)


@pytest.mark.parametrize(("name", "command"), _GUARD_COMMANDS)
def test_publisher_guards_run_the_pinned_cli(workflow, name, command):
    """Each guard is a rhiza-task task at the workflow's own pin, unconditional on a skip."""
    assert find_step(workflow, "pypi", name)["run"].strip() == f'uvx "$RHIZA_TASK" {command} --strict'
    assert re.fullmatch(r"rhiza-task@\d+\.\d+\.\d+", workflow["env"]["RHIZA_TASK"])


@pytest.mark.parametrize(("mode", "buildable", "success"), [("", "false", True), ("none", "true", True)])
def test_no_package_metadata_is_required_when_disabled(workflow, tmp_path, mode, buildable, success):
    """Non-package projects can finalise without installing a Python project."""
    result, text = run_step(
        find_step(workflow, "pypi", "Validate publisher configuration"),
        tmp_path,
        RELEASE_PUBLISHER=mode,
        BUILDABLE=buildable,
        TAG="v1.2.3",
        PYPI_REPOSITORY_URL="",
        PYPI_TOKEN="",
    )
    assert (result.returncode == 0) == success
    assert parse_outputs(text)["should_publish"] == "false"
    finalise = workflow["jobs"]["finalise-release"]
    assert all("uv sync" not in step.get("run", "") for step in finalise["steps"])
    assert condition_holds(finalise["if"], {f"needs.{job}.result": "success" for job in finalise["needs"]})


_SAFE_ERROR = "::error::Missing or invalid publisher configuration or output file"


@pytest.mark.parametrize("contents", [None, "credential = [broken", "project = 1", "[project]\nclassifiers = 1"])
def test_bad_metadata_fails_without_echoing_it(workflow, tmp_path, contents):
    """Missing or malformed metadata stops a PyPI release and is never printed."""
    metadata = tmp_path / "pyproject.toml"
    metadata.unlink(missing_ok=True)  # the API suite's autouse sandbox may have written one
    if contents is not None:
        metadata.write_text(contents)
    step = find_step(workflow, "pypi", "Validate publisher configuration")
    result, output = run_step(
        step, tmp_path, RELEASE_PUBLISHER="", BUILDABLE="true", TAG="v1.2.3", PYPI_REPOSITORY_URL=""
    )
    assert result.returncode != 0
    assert not output
    assert "credential" not in result.stdout + result.stderr


@pytest.mark.parametrize("name", [name for name, _ in _GUARD_COMMANDS])
def test_a_guard_without_its_environment_fails(workflow, tmp_path, monkeypatch, name):
    """A step that lost its ``env:`` is a broken workflow, not a reason to publish unchecked."""
    step = find_step(workflow, "pypi", name)
    for variable in step["env"]:
        monkeypatch.delenv(variable, raising=False)
    result, output = run_step(step, tmp_path)
    assert result.returncode != 0
    assert not output
    assert _SAFE_ERROR in result.stdout + result.stderr


@pytest.mark.parametrize("mode", ["custom", "none"])
def test_other_modes_ignore_stale_pypi_settings(workflow, tmp_path, mode):
    """Unrelated legacy credentials/config cannot redirect custom uploads to PyPI."""
    plan_release(workflow, tmp_path, mode=mode)
    result, text = run_step(
        find_step(workflow, "pypi", "Validate publisher configuration"),
        tmp_path,
        RELEASE_PUBLISHER=mode,
        BUILDABLE="true",
        TAG="v1.2.3",
        PYPI_REPOSITORY_URL="invalid old feed",
        PYPI_TOKEN="",
    )
    assert result.returncode == 0
    assert parse_outputs(text)["publisher"] == mode
    assert parse_outputs(text)["public_pypi"] == "false"

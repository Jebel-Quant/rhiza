"""Conda-forge recipe generation: the ``github-conda`` bundle's workflow and script (#1701, #1746).

``rhiza_conda_recipe.yml`` runs after a successful release, or by hand for an existing tag,
and ``conda_recipe.py`` holds the check, generate and verify logic. Conda support is opt-in:
both files ship in ``github-conda`` alone, and the mother repo, which publishes no package,
runs neither.

The step-level tests below execute the workflow's own ``run:`` lines against a fake
grayskull and a ``file://`` PyPI, so they test what a consumer actually runs rather than
the presence of words in the YAML. The unit tests drive the module directly for the paths
a workflow run cannot reach cheaply, such as the retry loop's sleeps.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess  # nosec B404 - running the workflows' own shell against a fake grayskull
import sys
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT = _ROOT / "bundles" / "github-conda" / ".github" / "scripts" / "conda_recipe.py"
_LOCK = _SCRIPT.with_name("grayskull-requirements.txt")
_SPEC = importlib.util.spec_from_file_location("conda_recipe", _SCRIPT)
assert _SPEC is not None
assert _SPEC.loader is not None
conda_recipe = importlib.util.module_from_spec(_SPEC)
sys.modules["conda_recipe"] = conda_recipe
_SPEC.loader.exec_module(conda_recipe)

_RECIPE = Path("bundles") / "github-conda" / ".github" / "workflows" / "rhiza_conda_recipe.yml"
_RELEASE = Path("bundles") / "github" / ".github" / "workflows" / "rhiza_release.yml"
_JOB = "recipe"

_TOOLS = ".rhiza-conda-tools"
_CHECK = f"python3 {_TOOLS}/.github/scripts/conda_recipe.py check"
_GENERATE = f"python {_TOOLS}/.github/scripts/conda_recipe.py generate"
_VERIFY = f"python {_TOOLS}/.github/scripts/conda_recipe.py verify"

_RELEASED = "1.2.3"
_SDIST_SHA = "a" * 64

# Stands in for grayskull 3.2.0, reproducing the behaviours the script has to tell apart:
#
# * without ``--no-use-v1-format`` it writes a V1 ``recipe.yaml`` and then crashes, as the real
#   one does when conda-recipe-manager is not installed (the second half of #1701);
# * with ``CRASH`` set it fails outright, standing in for any other real error;
# * for its first ``MISSING`` calls it does what the real one does on a PyPI 404 -- prints the
#   error and exits 0 having written nothing -- then writes a ``meta.yaml``.
_FAKE_GRAYSKULL = """#!/usr/bin/env bash
calls=$(( $(cat "$STATE/calls" 2>/dev/null || echo 0) + 1 ))
echo "$calls" > "$STATE/calls"
if [[ -n "${CRASH:-}" ]]; then
  echo "Traceback (most recent call last):" >&2
  exit 1
fi
if [[ " $* " != *" --no-use-v1-format "* ]]; then
  mkdir -p "${2%%==*}" && echo "schema_version: 1" > "${2%%==*}/recipe.yaml"
  echo "ImportError: Please install conda-recipe-manager from conda-forge to enable support for the V1 format." >&2
  exit 1
fi
if [[ "$calls" -le "${MISSING:-0}" ]]; then
  echo "Package seems to be missing."
  echo "Error code: 404"
  exit 0
fi
echo "$2" >> "$STATE/requests"
name="${2%%==*}"
version="${RECIPE_VERSION:-${2#*==}}"
mkdir -p "$name"
cat > "$name/meta.yaml" <<RECIPE
{% set name = "$name" %}
{% set version = "$version" %}

package:
  name: {{ name|lower }}
  version: {{ version }}

source:
  url: https://pypi.org/packages/source/{{ name[0] }}/{{ name }}/{{ name|replace('-', '_') }}-{{ version }}.tar.gz
  sha256: ${RECIPE_SHA:-$SDIST_SHA}
RECIPE
"""

# The variables the fake grayskull reads; cleared so the developer's environment cannot leak in.
_FAKE_ENV = ("CRASH", "MISSING", "RECIPE_VERSION", "RECIPE_SHA")


def _load(relative: Path) -> dict:
    """Parse a workflow file relative to the repository root."""
    return yaml.safe_load((_ROOT / relative).read_text(encoding="utf-8"))


def _step(name: str) -> dict:
    """Return the recipe workflow's step called ``name``."""
    steps = _load(_RECIPE)["jobs"][_JOB]["steps"]
    found = [s for s in steps if s.get("name") == name]
    assert len(found) == 1, f"{_RECIPE.as_posix()}: expected one step {name!r}"
    return found[0]


def _pypi(tmp_path: Path, version: str = _RELEASED, sha: str = _SDIST_SHA, filename: str | None = None) -> str:
    """Write a PyPI JSON API response for ``ducktide`` and return a ``file://`` base URL serving it.

    Args:
        tmp_path: Scratch directory.
        version: The version PyPI reports as published for the requested release.
        sha: The SHA256 PyPI reports for the sdist.
        filename: The sdist filename PyPI reports; defaults to the one for ``version``.

    Returns:
        A ``file://`` URL standing in for ``https://pypi.org/pypi``.
    """
    api = tmp_path / "pypi"
    target = api / "ducktide" / _RELEASED / "json"
    target.parent.mkdir(parents=True)
    sdist = {"packagetype": "sdist", "filename": filename or f"ducktide-{version}.tar.gz", "digests": {"sha256": sha}}
    wheel = {"packagetype": "bdist_wheel", "filename": f"ducktide-{version}-py3-none-any.whl"}
    target.write_text(json.dumps({"info": {"version": version}, "urls": [wheel, sdist]}), encoding="utf-8")
    return api.as_uri()


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    """A checked-out release tag with the tooling beside it, and a fake grayskull and python on PATH.

    The workspace deliberately holds no ``.github/scripts/`` of its own: it stands for a release
    tagged before the script was synced, which is exactly the tag a regeneration targets. The
    script is reachable only through the tooling checkout, as in the workflows.
    """
    workspace, bin_dir, state = tmp_path / "workspace", tmp_path / "bin", tmp_path / "state"
    for d in (workspace, bin_dir, state):
        d.mkdir()
    (workspace / "pyproject.toml").write_text('[project]\nname = "ducktide"\n', encoding="utf-8")
    tools = workspace / _TOOLS / ".github" / "scripts"
    tools.mkdir(parents=True)
    shutil.copyfile(_SCRIPT, tools / "conda_recipe.py")

    fake = bin_dir / "grayskull"
    fake.write_text(_FAKE_GRAYSKULL, encoding="utf-8")
    python = bin_dir / "python"
    python.write_text(f'#!/usr/bin/env bash\nexec "{sys.executable}" "$@"\n', encoding="utf-8")
    python3 = bin_dir / "python3"
    shutil.copyfile(python, python3)
    for tool in (fake, python, python3):
        tool.chmod(0o755)

    for name in _FAKE_ENV:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("STATE", str(state))
    monkeypatch.setenv("SDIST_SHA", _SDIST_SHA)
    return workspace, state


def _run(command: str, cwd: Path, **env: str) -> subprocess.CompletedProcess[str]:
    """Run a workflow ``run:`` block the way the runner does (bash -eo pipefail)."""
    return subprocess.run(
        ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", command],
        cwd=cwd,
        env={**os.environ, **env},
        capture_output=True,
        text=True,
        check=False,
    )


def _generate_and_verify(sandbox, api, summary: Path | None = None, **recipe_env: str):
    """Run the generate step, then its verify step, as the workflow would.

    Returns:
        The generate and verify processes.
    """
    workspace, _ = sandbox
    generate = _step("Generate conda recipe with grayskull")
    verify = _step("Verify conda recipe against the published sdist")
    assert verify["env"]["PYPI_JSON_API"] == "https://pypi.org/pypi"
    tag = f"v{_RELEASED}"
    generated = _run(generate["run"], workspace, TAG=tag, **recipe_env)
    extra = {"GITHUB_STEP_SUMMARY": str(summary)} if summary else {}
    verified = _run(verify["run"], workspace, TAG=tag, PYPI_JSON_API=api, **extra)
    return generated, verified


# ---------------------------------------------------------------------------
# The steps
# ---------------------------------------------------------------------------


def test_workflow_runs_the_script():
    """One command each, and one tag for the whole job, whichever trigger supplied it."""
    generate = _step("Generate conda recipe with grayskull")
    verify = _step("Verify conda recipe against the published sdist")
    assert generate["run"].strip() == _GENERATE
    assert verify["run"].strip() == _VERIFY
    job = _load(_RECIPE)["jobs"][_JOB]
    assert job["env"] == {"TAG": "${{ inputs.tag || github.event.workflow_run.head_branch }}"}
    for step in job["steps"]:
        assert "TAG" not in step.get("env", {}), step["name"]


def test_tooling_comes_from_the_workflow_commit_not_the_tag():
    """The script is read from ``github.sha``, so an older release tag need not contain it.

    The ``github-conda`` bundle syncs the script together with the workflow, so the commit a
    workflow was read from always carries the matching script. Reading it from the release
    tag instead would make regenerating any release tagged before the sync impossible.
    """
    checkout = _step("Checkout conda recipe tooling")
    assert checkout["uses"].startswith("actions/checkout@")
    assert checkout["with"] == {"ref": "${{ github.sha }}", "path": _TOOLS, "persist-credentials": False}


def test_grayskull_is_hash_locked():
    """An unpinned grayskull changed the output format once already (#1701)."""
    install = _step("Install grayskull")["run"].strip()
    assert install == f"python -m pip install --require-hashes -r {_TOOLS}/.github/scripts/{_LOCK.name}"
    assert re.search(r"^grayskull==[\d.]+ ", _LOCK.read_text(encoding="utf-8"), re.MULTILINE)


def test_workflow_uploads_the_conda_recipe_artifact():
    """The artifact name and path the guide tells people to download."""
    upload = _step("Upload conda recipe artifact")
    assert upload["with"] == {"name": "conda-recipe", "path": "conda-recipe/meta.yaml"}


# ---------------------------------------------------------------------------
# Executing the steps
# ---------------------------------------------------------------------------


def test_matching_recipe_passes_and_says_it_was_not_published(sandbox, tmp_path):
    """The one passing case, and the summary that keeps generation apart from publication."""
    summary = tmp_path / "summary.md"
    generated, verified = _generate_and_verify(sandbox, _pypi(tmp_path), summary=summary)
    assert generated.returncode == 0, generated.stdout + generated.stderr
    assert verified.returncode == 0, verified.stdout + verified.stderr
    assert f"conda recipe matches ducktide-{_RELEASED}.tar.gz" in verified.stdout
    workspace, state = sandbox
    assert (state / "requests").read_text().split() == [f"ducktide=={_RELEASED}"]
    assert (workspace / "conda-recipe" / "meta.yaml").is_file()
    text = summary.read_text()
    assert "not published" in text
    assert "staged-recipes" in text


def test_recipe_for_an_older_release_fails(sandbox, tmp_path):
    """Stale metadata: a recipe for the previous release is not a success for this one (#1746)."""
    _, verified = _generate_and_verify(sandbox, _pypi(tmp_path), RECIPE_VERSION="1.2.2")
    assert verified.returncode == 1
    assert "version 1.2.2 != 1.2.3" in verified.stdout
    assert "source ducktide-1.2.2.tar.gz != published sdist ducktide-1.2.3.tar.gz" in verified.stdout


def test_recipe_with_the_wrong_checksum_fails(sandbox, tmp_path):
    """A recipe whose SHA256 is not the published sdist's would build something else."""
    _, verified = _generate_and_verify(sandbox, _pypi(tmp_path), RECIPE_SHA="b" * 64)
    assert verified.returncode == 1
    assert "sha256 " + "b" * 64 in verified.stdout


def test_recipe_pointing_at_another_source_fails(sandbox, tmp_path):
    """A source URL naming a file PyPI did not publish for this release fails, checksum aside."""
    api = _pypi(tmp_path, filename=f"ducktide-{_RELEASED}.zip")
    _, verified = _generate_and_verify(sandbox, api)
    assert verified.returncode == 1
    assert f"!= published sdist ducktide-{_RELEASED}.zip" in verified.stdout


def test_missing_pypi_release_fails(sandbox, tmp_path):
    """No PyPI metadata for the tagged version is an error, not a pass by default."""
    _, verified = _generate_and_verify(sandbox, (tmp_path / "nowhere").as_uri())
    assert verified.returncode == 1
    assert f"could not read PyPI metadata for ducktide {_RELEASED}" in verified.stdout


def test_regenerating_an_existing_release(sandbox, tmp_path):
    """Regenerate the recipe for an old tag after newer releases, without publishing anything.

    PyPI's "latest" is 2.0.0 here and the tag is 1.2.3. The tag's checkout has no script of its
    own (see the ``sandbox`` fixture). The regenerated recipe must still describe 1.2.3
    exactly, and the run must not touch the newer release.
    """
    api_root = tmp_path / "pypi"
    api = _pypi(tmp_path)
    latest = api_root / "ducktide" / "json"
    latest.write_text(json.dumps({"info": {"version": "2.0.0"}, "urls": []}), encoding="utf-8")
    workspace, state = sandbox
    assert not (workspace / ".github").exists()

    generated, verified = _generate_and_verify(sandbox, api)
    assert generated.returncode == 0, generated.stdout + generated.stderr
    assert verified.returncode == 0, verified.stdout + verified.stderr
    assert (state / "requests").read_text().split() == [f"ducktide=={_RELEASED}"]
    assert f'{{% set version = "{_RELEASED}" %}}' in (workspace / "conda-recipe" / "meta.yaml").read_text()


# ---------------------------------------------------------------------------
# Triggers and permissions
# ---------------------------------------------------------------------------


def _triggers(workflow: dict) -> dict:
    """Return ``on:``; pyyaml parses the bare key ``on`` as ``True``."""
    return workflow.get(True, workflow.get("on")) or {}


def test_recipe_workflow_follows_a_release_or_a_named_tag():
    """After the release workflow, matched by its real name, or by hand for a tag; nothing else.

    A ``workflow_run`` naming a workflow that does not exist is silently never triggered, so
    the name is read from the release workflow the ``github`` bundle ships.
    """
    triggers = _triggers(_load(_RECIPE))
    assert set(triggers) == {"workflow_run", "workflow_dispatch"}
    assert triggers["workflow_run"] == {"workflows": [_load(_RELEASE)["name"]], "types": ["completed"]}
    tag = triggers["workflow_dispatch"]["inputs"]["tag"]
    assert tag["required"] is True
    assert tag["type"] == "string"


def test_recipe_workflow_cannot_publish():
    """``contents: read`` and nothing else: no id-token, no environment, no secrets.

    This is what makes a retry safe to run at any time. Without OIDC or a token it cannot
    reach PyPI, and without a write scope it cannot touch the tag or the release.
    """
    workflow = _load(_RECIPE)
    assert workflow["permissions"] == {"contents": "read"}
    for job_id, job in workflow["jobs"].items():
        assert job.get("permissions", {"contents": "read"}) == {"contents": "read"}, job_id
        assert "environment" not in job, job_id
    text = (_ROOT / _RECIPE).read_text(encoding="utf-8")
    assert not re.search(r"secrets\.\w", text)
    assert "pypi-publish" not in text
    assert "gh release" not in text


def test_recipe_workflow_only_follows_a_successful_tag_push_of_this_repository():
    """A failed release has no recipe, and a run whose head is a fork must never start the job."""
    condition = _load(_RECIPE)["jobs"][_JOB]["if"]
    dispatched, _, released = condition.removeprefix("${{").removesuffix("}}").strip().partition(" || ")
    assert dispatched == "github.event_name == 'workflow_dispatch'"
    assert set(released.strip("()").split(" && ")) == {
        "github.event.workflow_run.conclusion == 'success'",
        "github.event.workflow_run.event == 'push'",
        "github.event.workflow_run.head_repository.full_name == github.repository",
    }


# (RELEASE_PUBLISHER, PYPI_REPOSITORY_URL, classifier, what the refusal names)
_DESTINATIONS = [
    ("", "", "", None),
    ("pypi", "", "", None),
    ("custom", "", "", "RELEASE_PUBLISHER"),
    ("none", "", "", "RELEASE_PUBLISHER"),
    ("", "https://packages.example.org/upload/", "", "PYPI_REPOSITORY_URL"),
    ("", "", "Private :: Do Not Upload", "marked"),
]


@pytest.mark.parametrize(("publisher", "endpoint", "classifier", "reason"), _DESTINATIONS)
def test_a_release_that_is_not_on_public_pypi_fails(sandbox, publisher, endpoint, classifier, reason):
    """A private package's name must never be looked up on public PyPI, where it can be anybody's.

    Only after a release: a run started by hand names a tag its user says is on PyPI.
    """
    workspace, _ = sandbox
    (workspace / "pyproject.toml").write_text(f'[project]\nname = "ducktide"\nclassifiers = ["{classifier}"]\n')
    step = _step("Require a public PyPI release")
    assert step["if"] == "github.event_name == 'workflow_run'"
    assert step["run"].strip() == _CHECK
    names = [s["name"] for s in _load(_RECIPE)["jobs"][_JOB]["steps"]]
    assert names.index(step["name"]) < names.index("Generate conda recipe with grayskull")
    result = _run(step["run"], workspace, RELEASE_PUBLISHER=publisher, PYPI_REPOSITORY_URL=endpoint)
    assert (result.returncode == 0) == (reason is None), result.stdout + result.stderr
    if reason:
        assert reason in result.stdout
        assert "example.org" not in result.stdout + result.stderr


@pytest.mark.parametrize(("publisher", "endpoint", "classifier", "reason"), _DESTINATIONS)
def test_check_decides_the_same_in_process(tmp_path, capsys, publisher, endpoint, classifier, reason):
    """The same decisions without a subprocess, where coverage sees them."""
    (tmp_path / "pyproject.toml").write_text(f'[project]\nname = "ducktide"\nclassifiers = ["{classifier}"]\n')
    env = {"RELEASE_PUBLISHER": publisher, "PYPI_REPOSITORY_URL": endpoint}
    assert conda_recipe.main(["check", "--project", str(tmp_path)], env) == (0 if reason is None else 1)
    assert (reason or "") in capsys.readouterr().out


def _validate(tmp_path: Path, tag: str, exists: bool) -> subprocess.CompletedProcess[str]:
    """Run the recipe workflow's tag validation against a fake ``gh`` that knows one tag."""
    bin_dir = tmp_path / "gh-bin"
    bin_dir.mkdir()
    gh = bin_dir / "gh"
    gh.write_text(f'#!/usr/bin/env bash\necho "$@" >> "{tmp_path}/gh-calls"\nexit {0 if exists else 1}\n')
    gh.chmod(0o755)
    step = _step("Validate tag")
    return _run(
        step["run"],
        tmp_path,
        TAG=tag,
        GITHUB_REPOSITORY="acme/ducktide",
        PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
    )


def test_recipe_workflow_accepts_an_existing_tag(tmp_path):
    """A well-formed tag that exists passes, and existence is asked of this repository."""
    result = _validate(tmp_path, "v1.2.3", exists=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "repos/acme/ducktide/git/ref/tags/v1.2.3" in (tmp_path / "gh-calls").read_text()


def test_recipe_workflow_refuses_a_tag_that_does_not_exist(tmp_path):
    """Regeneration is for an existing release; a typo must not fall through to grayskull."""
    result = _validate(tmp_path, "v9.9.9", exists=False)
    assert result.returncode == 1
    assert "does not exist" in result.stdout


@pytest.mark.parametrize("tag", ["1.2.3", "main", "v1.2.3; rm -rf /", ""])
def test_recipe_workflow_refuses_a_malformed_tag(tmp_path, tag):
    """The release workflow's tag pattern applies, before anything is checked out."""
    result = _validate(tmp_path, tag, exists=True)
    assert result.returncode == 1
    assert "Invalid release tag" in result.stdout
    assert not (tmp_path / "gh-calls").exists()


# ---------------------------------------------------------------------------
# The module itself
# ---------------------------------------------------------------------------


def test_generate_retries_when_grayskull_exits_zero_on_a_404(sandbox, monkeypatch):
    """A 404 that exits 0 must still be retried, a minute apart by default (#1701).

    ``grayskull pypi`` reports a missing package and exits 0, so a loop that trusted the
    exit status broke out on the first attempt -- the retry written for exactly this case
    never ran. ducktide v0.0.1 is the record of it.
    """
    workspace, state = sandbox
    monkeypatch.setenv("MISSING", "2")
    sleeps: list[float] = []
    recipe = conda_recipe.generate(workspace, f"v{_RELEASED}", sleep=sleeps.append)
    assert recipe == workspace / "conda-recipe" / "meta.yaml"
    assert (state / "calls").read_text().strip() == "3"
    assert sleeps == [60, 60]


def test_generate_gives_up_after_max_attempts(sandbox, monkeypatch):
    """Metadata that never appears fails after the last attempt, not before it."""
    workspace, state = sandbox
    monkeypatch.setenv("MISSING", "99")
    sleeps: list[float] = []
    with pytest.raises(conda_recipe.RecipeError, match=r"no meta\.yaml after 5 attempts"):
        conda_recipe.generate(workspace, f"v{_RELEASED}", sleep=sleeps.append)
    assert (state / "calls").read_text().strip() == "5"
    assert len(sleeps) == 4


def test_generate_fails_fast_when_grayskull_itself_fails(sandbox, monkeypatch):
    """A non-zero exit is a real error, not PyPI lag, so it is not retried (#1701)."""
    workspace, state = sandbox
    monkeypatch.setenv("CRASH", "1")
    with pytest.raises(conda_recipe.RecipeError, match="not a PyPI propagation delay"):
        conda_recipe.generate(workspace, f"v{_RELEASED}", sleep=pytest.fail)
    assert (state / "calls").read_text().strip() == "1"


def test_generate_asks_grayskull_for_a_meta_yaml():
    """Grayskull >= 3.2 writes a V1 ``recipe.yaml`` by default; the artifact is ``meta.yaml`` (#1701)."""
    assert "--no-use-v1-format" in conda_recipe.GRAYSKULL_FLAGS


def test_generate_without_grayskull_fails(tmp_path, monkeypatch):
    """A missing grayskull is reported as such rather than as a PyPI problem."""
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "ducktide"\n')
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    with pytest.raises(conda_recipe.RecipeError, match="grayskull is not installed"):
        conda_recipe.generate(tmp_path, "v1.2.3")


@pytest.mark.parametrize("tag", ["1.2.3", "main", ""])
def test_release_version_rejects_non_release_tags(tag):
    """The script enforces the tag pattern itself, whichever workflow called it."""
    with pytest.raises(conda_recipe.RecipeError, match="invalid release tag"):
        conda_recipe.release_version(tag)


@pytest.mark.parametrize(
    ("pyproject", "message"),
    [("[tool.x]\n", r"\[project\] table"), ("[project]\n", r"\[project\]\.name")],
)
def test_package_name_requires_a_named_project(tmp_path, pyproject, message):
    """A project without ``[project].name`` cannot have a PyPI recipe."""
    (tmp_path / "pyproject.toml").write_text(pyproject)
    with pytest.raises(conda_recipe.RecipeError, match=message):
        conda_recipe.package_name(tmp_path)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("{{ other }}", "unsupported expression"),
        ("{{ version|upper }}", "unsupported filter"),
        ("{{ version[9] }}", "reads past the end"),
    ],
)
def test_render_refuses_what_it_cannot_verify(text, message):
    """An expression outside the supported set fails as "cannot verify" rather than passing."""
    with pytest.raises(conda_recipe.RecipeError, match=message):
        conda_recipe._render(text, {"version": "1.2.3"})


def test_render_applies_the_lower_filter():
    """Grayskull lower-cases a name in the source URL with ``|lower``."""
    assert conda_recipe._render("{{ name|lower }}", {"name": "DuckTide"}) == "ducktide"


@pytest.mark.parametrize("metadata", [None, "not json"], ids=["missing", "malformed"])
def test_verify_with_unreadable_pypi_metadata_fails(tmp_path, metadata):
    """A release PyPI does not list, or answers with something else, is an error naming it."""
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "ducktide"\n')
    answer = tmp_path / "pypi" / "ducktide" / _RELEASED / "json"
    answer.parent.mkdir(parents=True)
    if metadata is not None:
        answer.write_text(metadata)
    with pytest.raises(conda_recipe.RecipeError, match=f"could not read PyPI metadata for ducktide {_RELEASED}"):
        conda_recipe.verify(tmp_path, f"v{_RELEASED}", (tmp_path / "pypi").as_uri())


def test_verify_without_a_recipe_fails(tmp_path):
    """Verify run before generate (or after a failed one) is an error."""
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "ducktide"\n')
    with pytest.raises(conda_recipe.RecipeError, match="no generated recipe"):
        conda_recipe.verify(tmp_path, f"v{_RELEASED}", _pypi(tmp_path))


def test_verify_without_a_field_fails(tmp_path):
    """A recipe missing a line it is checked on cannot pass."""
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "ducktide"\n')
    (tmp_path / "conda-recipe").mkdir()
    (tmp_path / "conda-recipe" / "meta.yaml").write_text("package:\n  version: 1.2.3\n")
    with pytest.raises(conda_recipe.RecipeError, match="no url: line"):
        conda_recipe.verify(tmp_path, f"v{_RELEASED}", _pypi(tmp_path))


def test_verify_needs_exactly_one_sdist(tmp_path):
    """Without exactly one sdist there is nothing unambiguous to verify against."""
    api = tmp_path / "pypi" / "ducktide" / _RELEASED / "json"
    api.parent.mkdir(parents=True)
    api.write_text(json.dumps({"info": {"version": _RELEASED}, "urls": []}))
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "ducktide"\n')
    with pytest.raises(conda_recipe.RecipeError, match="lists 0 sdists"):
        conda_recipe.verify(tmp_path, f"v{_RELEASED}", (tmp_path / "pypi").as_uri())


def test_main_generates_and_verifies_in_process(sandbox, tmp_path, capsys):
    """The passing case without a subprocess, where coverage sees it."""
    workspace, _ = sandbox
    summary = tmp_path / "summary.md"
    env = {"TAG": f"v{_RELEASED}", "PYPI_JSON_API": _pypi(tmp_path), "GITHUB_STEP_SUMMARY": str(summary)}
    assert conda_recipe.main(["generate", "--project", str(workspace)], env) == 0
    assert conda_recipe.main(["verify", "--project", str(workspace)], env) == 0
    matched = f"conda recipe matches ducktide-{_RELEASED}.tar.gz ({_RELEASED}, sha256 {_SDIST_SHA})"
    assert matched in capsys.readouterr().out
    text = summary.read_text(encoding="utf-8")
    assert f"**ducktide {_RELEASED}**" in text
    assert matched in text


@pytest.mark.parametrize(
    ("recipe_env", "filename", "problem"),
    [
        ({"RECIPE_VERSION": "1.2.2"}, None, "version 1.2.2 != 1.2.3 published for v1.2.3"),
        ({"RECIPE_SHA": "b" * 64}, None, f"sha256 {'b' * 64} != {_SDIST_SHA}"),
        ({}, "ducktide-1.2.3.zip", "source ducktide-1.2.3.tar.gz != published sdist ducktide-1.2.3.zip"),
    ],
    ids=["version", "sha256", "source"],
)
def test_verify_refuses_a_mismatch_in_process(sandbox, tmp_path, monkeypatch, recipe_env, filename, problem):
    """Each way a recipe can describe another release, without a subprocess, where coverage sees it."""
    workspace, _ = sandbox
    for name, value in recipe_env.items():
        monkeypatch.setenv(name, value)
    tag = f"v{_RELEASED}"
    conda_recipe.generate(workspace, tag)
    with pytest.raises(conda_recipe.RecipeError, match="does not match the published release") as caught:
        conda_recipe.verify(workspace, tag, _pypi(tmp_path, filename=filename))
    assert problem in str(caught.value)


def test_main_reports_errors_as_annotations(tmp_path, capsys):
    """Expected failures exit 1 with a workflow ``::error::`` line, not a traceback."""
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "ducktide"\n')
    assert conda_recipe.main(["verify", "--project", str(tmp_path)], {"TAG": "main"}) == 1
    assert "::error::invalid release tag 'main'" in capsys.readouterr().out


def test_defaults_wait_for_pypi_long_enough():
    """Five attempts a minute apart: a first release has nothing on PyPI to fall back on (#1537)."""
    assert conda_recipe.ATTEMPTS == 5
    assert conda_recipe.RETRY_SECONDS == 60

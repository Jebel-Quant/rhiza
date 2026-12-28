"""What the release workflow writes into the published release notes."""

from __future__ import annotations

import os

import pytest

from tests.release_workflow import condition_holds, find_step, run_step


@pytest.mark.parametrize("message", ["", "### Published Package\n\n<https://packages.example.org/demo>"])
def test_optional_notes_do_not_abort_finalisation(workflow, tmp_path, message):
    """Empty final notes still reach gh release edit under bash -e."""
    gh = tmp_path / "gh"
    gh.write_text(
        '#!/bin/bash\nif [[ "$2" == "view" ]]; then echo "Existing notes"; '
        'else printf "%s\\n" "$@" > gh-arguments; fi\n'
    )
    gh.chmod(0o755)
    result, _ = run_step(
        find_step(workflow, "finalise-release", "Publish Release"),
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
    step = find_step(workflow, "finalise-release", "Generate Custom Publisher Link")
    url = "https://packages.example.org/demo?a=b&version=1"
    result, output = run_step(step, tmp_path, ARTIFACT_URL=url)
    assert result.returncode == 0
    assert f"<{url}>" in output
    assert "pypi.org" not in output
    assert step["env"] == {"ARTIFACT_URL": "${{ needs.pypi.outputs.artifact_url }}"}
    pypi = find_step(workflow, "finalise-release", "Generate PyPI Link")
    for mode in ("custom", "none", "pypi"):
        values = {
            "needs.pypi.outputs.publisher": mode,
            "needs.pypi.outputs.should_publish": "true",
            "needs.pypi.result": "success",
            "needs.pypi.outputs.artifact_url": url,
        }
        assert condition_holds(pypi["if"], values) == (mode == "pypi")
        assert condition_holds(step["if"], values) == (mode == "custom")


@pytest.mark.parametrize("endpoint", ["", "https://packages.example.org/upload/"])
def test_legacy_and_public_pypi_notes(workflow, tmp_path, endpoint):
    """The legacy feed link remains compatible while default uploads link to PyPI."""
    (tmp_path / "pyproject.toml").write_text('[project]\nname="demo"\n')
    result, output = run_step(
        find_step(workflow, "finalise-release", "Generate PyPI Link"),
        tmp_path,
        TAG="v1.2.3",
        REPO_URL=endpoint,
    )
    assert result.returncode == 0
    assert (endpoint or "https://pypi.org/project/demo/1.2.3/") in output
    assert ("Custom Feed Package" if endpoint else "PyPI Package") in output

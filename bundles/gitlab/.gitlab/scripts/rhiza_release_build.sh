#!/usr/bin/env bash
# Copyright (c) 2025 Jebel Quant Research
# SPDX-License-Identifier: MIT
#
# This file is part of the jebel-quant/rhiza repository
# (https://github.com/jebel-quant/rhiza).
#
# Build and verify a release in every language layer, inside GitLab's release:build job
# (#1856). The job sources rhiza_toolchain.sh first, which installs the layer's toolchain
# and exports RHIZA_LAYER; this script then does what GitHub's rhiza_release.yml build job
# does:
#
# - python: check a written [project].version against the tag (a dynamic one is derived
#           from the VCS and checked on the built distribution instead), build with
#           `dist-check --strict` when there is a [build-system], and require every wheel
#           and sdist in dist/ to carry the tag's version.
# - rust:   `dist-check --strict` packages each publishable crate into dist/; every
#           `<name>-<version>.crate` must carry the tag's version.
# - go:     `dist-check --strict` verifies the module and builds every package. A Go module
#           is served from its tag, so dist/ stays empty; go-core's
#           internal/version/version.go, when present, must hold the tag's version.
#
# Every layer with a manifest then writes sbom.cdx.json with `sbom --strict`.
#
# Only a Python wheel or sdist is ever published from dist/ (release:pypi). A crate is
# kept as a release artifact; crates.io publishing is GitHub-only for now.
#
# Reads: CI_COMMIT_TAG, RHIZA_TASK, RHIZA_LAYER. Kept as a file, not inline YAML, so
# tests/bundles/test_gitlab_release.py runs this exact shell against fixture projects.

set -euo pipefail

TAG="${CI_COMMIT_TAG:?CI_COMMIT_TAG is not set}"
TAG_VERSION="${TAG#v}"
: "${RHIZA_TASK:?RHIZA_TASK is not set}"
LAYER="${RHIZA_LAYER:?RHIZA_LAYER is not set: source .gitlab/scripts/rhiza_toolchain.sh first}"

fail() {
  echo "❌ $*" >&2
  exit 1
}

mkdir -p dist

case "$LAYER" in
  python) MANIFEST=pyproject.toml ;;
  rust) MANIFEST=Cargo.toml ;;
  go) MANIFEST=go.mod ;;
  *) fail "Expected exactly one language layer (python, rust or go), got '$LAYER'" ;;
esac
# As on GitHub: without the layer's manifest there is nothing to build or describe.
if [ ! -f "$MANIFEST" ]; then
  echo "⏭️ No $MANIFEST: nothing to build, verify or describe for the $LAYER layer"
  exit 0
fi

case "$LAYER" in
  python)
    uv python install "$(cat .python-version)"
    uv sync --all-extras --all-groups --frozen

    # A project may derive its version from the VCS rather than write one: PEP 621's
    # `dynamic = ["version"]` with a backend plugin such as hatch-vcs. There is then no
    # number in the file to compare, and `uv version --short` does not return a differing
    # one -- it exits 2 ("We cannot get or set dynamic project versions"), which would fail
    # every release of such a project. The check moves to the built distribution below,
    # which is where a derived version can actually be wrong.
    DYNAMIC=$(uv run --with packaging==26.4 --no-project python3 -c "
import pathlib, tomllib
project = tomllib.loads(pathlib.Path('pyproject.toml').read_text()).get('project') or {}
print('dynamic' if 'version' in (project.get('dynamic') or []) else 'written')")
    case "$DYNAMIC" in
      dynamic)
        echo "ℹ️ [project].version is dynamic: derived from the VCS, so there is no written number to compare against $TAG_VERSION"
        ;;
      written)
        PROJECT_VERSION=$(uv version --short)
        NORMALIZED=$(uv run --with packaging==26.4 --no-project python3 -c \
          'import sys; from packaging.version import Version; print(Version(sys.argv[1]))' "$TAG_VERSION")
        [ "$PROJECT_VERSION" = "$NORMALIZED" ] ||
          fail "Version mismatch: pyproject.toml has '$PROJECT_VERSION' but tag is '$NORMALIZED' (from '$TAG')"
        echo "✅ Version verified: $PROJECT_VERSION matches tag"
        ;;
      *)
        # Never assume "written": that would call `uv version --short` on a dynamic
        # project and fail with an error about the probe, not about the release.
        fail "Could not tell whether [project].version is written or dynamic (probe returned '$DYNAMIC')"
        ;;
    esac

    if grep -q '^\[build-system\]' pyproject.toml; then
      echo "📦 Building and validating the distribution..."
      # `dist-check` builds into dist/ and reads the artifacts back before anything is
      # published (#1743). `--strict`: a skip would mean nothing was built.
      uvx "$RHIZA_TASK" dist-check --strict

      # The only place a version *derived* from the VCS can be caught being wrong:
      # hatch-vcs and setuptools-scm fall back rather than fail, so a shallow clone builds
      # `0.1.dev1+g<sha>` and publishes it with a green pipeline. GIT_DEPTH must reach the tag.
      uv run --with packaging==26.4 --no-project python3 -c '
import pathlib
import sys

from packaging.utils import parse_sdist_filename, parse_wheel_filename
from packaging.version import Version

expected = Version(sys.argv[1])
dist = pathlib.Path("dist")
built = sorted(dist.glob("*.whl")) + sorted(dist.glob("*.tar.gz"))
if not built:
    print("❌ dist-check produced no distribution in dist/ -- there is nothing to publish or verify")
    sys.exit(1)
mismatched = []
for artifact in built:
    parse = parse_wheel_filename if artifact.name.endswith(".whl") else parse_sdist_filename
    found = parse(artifact.name)[1]
    print(f"{artifact.name}: {found}")
    if found != expected:
        mismatched.append(f"{artifact.name} carries {found}")
if mismatched:
    print(
        f"❌ Built distribution does not carry the release version {expected}: "
        + ", ".join(mismatched)
        + ". A version derived from the VCS falls back to a dev version when the tag "
        "is not visible to the build -- check GIT_DEPTH and that tags were fetched."
    )
    sys.exit(1)
print(f"✅ Built distribution verified at {expected}")
' "$TAG_VERSION"
    else
      echo "⏭️ No [build-system] in pyproject.toml: nothing to build"
    fi
    ;;

  rust)
    uvx "$RHIZA_TASK" dist-check --strict
    # cargo names a package `{name}-{version}.crate`. Every publishable crate in a
    # workspace is checked, not just the root one.
    shopt -s nullglob
    CRATES=(dist/*.crate)
    shopt -u nullglob
    [ ${#CRATES[@]} -gt 0 ] || fail "dist-check produced no crate in dist/ -- there is nothing to verify"
    STATUS=0
    for CRATE in "${CRATES[@]}"; do
      case "$(basename "$CRATE")" in
        *-"$TAG_VERSION".crate) echo "$CRATE: $TAG_VERSION" ;;
        *)
          echo "❌ $(basename "$CRATE") does not carry the release version $TAG_VERSION -- bump Cargo.toml before tagging" >&2
          STATUS=1
          ;;
      esac
    done
    [ "$STATUS" -eq 0 ] || exit 1
    echo "✅ Every crate verified at $TAG_VERSION"
    ;;

  go)
    uvx "$RHIZA_TASK" dist-check --strict
    # A Go module's version is its tag; go-core's internal/version/version.go is the one
    # place the tree carries it. A project that deleted it has nothing to compare.
    if [ -f internal/version/version.go ]; then
      grep -Eq "^const Version = \"${TAG_VERSION//./\\.}\"$" internal/version/version.go ||
        fail "internal/version/version.go does not hold Version = \"$TAG_VERSION\": $(grep -E '^const Version' internal/version/version.go || echo 'no const Version line')"
      echo "✅ internal/version/version.go verified at $TAG_VERSION"
    fi
    ;;
esac

# rhiza-task's `sbom` describes the project in every layer: cyclonedx-py over its .venv,
# cargo-cyclonedx, cyclonedx-gomod. `--strict`: an SBOM that described nothing must not
# be released as one.
uvx "$RHIZA_TASK" sbom --strict
echo "✅ Release build for the $LAYER layer passed"

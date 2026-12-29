# Copyright (c) 2025 Jebel Quant Research
# SPDX-License-Identifier: MIT
#
# shellcheck shell=bash
# This file is part of the jebel-quant/rhiza repository
# (https://github.com/jebel-quant/rhiza).
#
# Make one leg of the ci:test matrix run on the Python version it names (#2056).
#
# Sourced by ci:test, after rhiza_toolchain.sh. GitLab fixes the matrix when it creates the
# pipeline, so the list cannot come from the project. Each leg asks here instead:
#
# - the project supports $PYTHON_VERSION: export UV_PYTHON, the variable uv reads. It
#   outranks .python-version; PYTHON_VERSION itself means nothing to uv or rhiza-task.
# - it does not: say so and end the job successfully.
# - it supports none of $PYTHON_VERSIONS, the whole matrix: fail, because every leg would
#   otherwise be green without running a test.
#
# The `Programming Language :: Python :: 3.x` classifiers decide, as they do on GitHub. A
# project without any is judged by requires-python.

_rhiza_supported_versions() {
  # shellcheck disable=SC2086 # one argument per version
  uv run --quiet --no-project --python '>=3.11' --with packaging==26.4 python3 -c '
import re, sys, tomllib
from packaging.specifiers import SpecifierSet

with open("pyproject.toml", "rb") as file:
    project = tomllib.load(file).get("project", {})
pattern = re.compile(r"Programming Language :: Python :: (3\.\d+)")
declared = {m[1] for m in map(pattern.fullmatch, project.get("classifiers", [])) if m}
requires = SpecifierSet(project.get("requires-python", ""))
for version in sys.argv[1:]:
    # A bound may name a patch release, so 3.12 counts when any 3.12.x is allowed.
    allowed = any(requires.contains(f"{version}.{patch}") for patch in range(100))
    if version in declared if declared else allowed:
        print(version)
' $PYTHON_VERSIONS
}

rhiza_python_version() {
  local supported
  supported="$(_rhiza_supported_versions)" || {
    echo "❌ could not read the supported Python versions from pyproject.toml" >&2
    return 1
  }
  if [ -z "$supported" ]; then
    echo "❌ the project supports none of the Python versions ci:test covers: ${PYTHON_VERSIONS}" >&2
    return 1
  fi
  if ! grep -qxF "$PYTHON_VERSION" <<<"$supported"; then
    echo "⏭️ the project does not support Python ${PYTHON_VERSION}; nothing to test in this job"
    exit 0
  fi
  export UV_PYTHON="$PYTHON_VERSION"
  echo "✅ testing with Python ${UV_PYTHON}"
}

# A pyproject.toml can sit in a Rust or Go project; its tests need no interpreter.
if [ "${RHIZA_LAYER:-}" = python ]; then
  rhiza_python_version
fi

# Copyright (c) 2025 Jebel Quant Research
# SPDX-License-Identifier: MIT
#
# shellcheck shell=bash
# This file is part of the jebel-quant/rhiza repository
# (https://github.com/jebel-quant/rhiza).
#
# Install the toolchain of the project's language layer, inside a GitLab job (#1856).
#
# Sourced, not executed, as the first `before_script` line of every job that runs a
# rhiza-task gate:
#
#     - source .gitlab/scripts/rhiza_toolchain.sh
#
# GitLab picks a job's image when it creates the pipeline, before anything can ask which
# language the project is, so every job runs on `$UV_IMAGE` and this script installs the
# rest. The layer comes from the same `rhiza-task` pin the gates run through, as on
# GitHub, so the two cannot disagree. It exports RHIZA_LAYER for the job's own script.
#
# - python: nothing to install; uv provisions the interpreter.
# - rust:   rustup-init, checked against the sha256 rust-lang publishes beside it, then
#           the toolchain `rust-toolchain.toml` names. rhiza-task installs the cargo
#           subcommands its gates need.
# - go:     the newest stable release matching go.mod's `go` line, checked against the
#           sha256 go.dev lists for it. A `toolchain` line is honoured by the go command.
#
# Nothing is piped from the network into a shell: every download is a file, verified
# before it runs. Toolchains live under the git-ignored .cache/, which `.gitlab-ci.yml`
# caches between jobs.

_rhiza_fail() {
  echo "❌ $*" >&2
  return 1
}

_rhiza_cache() {
  echo "${CI_PROJECT_DIR:-$PWD}/.cache"
}

# Download $1 to $2 and require its sha256 to be $3.
_rhiza_fetch_verified() {
  curl --proto '=https' --tlsv1.2 -sSfL --retry 3 -o "$2" "$1" || _rhiza_fail "could not download $1" || return 1
  echo "$3  $2" | sha256sum -c --quiet - || _rhiza_fail "checksum mismatch for $1" || return 1
}

_rhiza_install_rust() {
  local cache triple url expected tmp
  cache="$(_rhiza_cache)"
  export RUSTUP_HOME="${RUSTUP_HOME:-$cache/rustup}"
  export CARGO_HOME="${CARGO_HOME:-$cache/cargo}"
  export PATH="$CARGO_HOME/bin:$PATH"
  if ! command -v rustup >/dev/null 2>&1; then
    triple="$(uname -m)-unknown-linux-gnu"
    url="https://static.rust-lang.org/rustup/dist/${triple}/rustup-init"
    expected="$(curl --proto '=https' --tlsv1.2 -sSfL --retry 3 "${url}.sha256" | cut -d' ' -f1)" ||
      _rhiza_fail "could not fetch the rustup-init checksum" || return 1
    [ -n "$expected" ] || _rhiza_fail "empty rustup-init checksum" || return 1
    tmp="$(mktemp -d)"
    _rhiza_fetch_verified "$url" "$tmp/rustup-init" "$expected" || return 1
    chmod +x "$tmp/rustup-init"
    "$tmp/rustup-init" -y --no-modify-path --profile minimal --default-toolchain none >/dev/null ||
      _rhiza_fail "rustup-init failed" || return 1
  fi
  if [ -f rust-toolchain.toml ] || [ -f rust-toolchain ]; then
    rustup toolchain install || _rhiza_fail "could not install the toolchain rust-toolchain.toml names" || return 1
  else
    rustup default stable || return 1
  fi
  cargo --version
}

_rhiza_install_go() {
  local cache want arch index found file sha tmp
  cache="$(_rhiza_cache)"
  [ -f go.mod ] || _rhiza_fail "the go layer needs a go.mod" || return 1
  want="$(awk '$1 == "go" { print $2; exit }' go.mod)"
  [ -n "$want" ] || _rhiza_fail "go.mod has no 'go' line" || return 1
  case "$(uname -m)" in
    x86_64) arch=amd64 ;;
    aarch64 | arm64) arch=arm64 ;;
    *) _rhiza_fail "no Go download for $(uname -m)" || return 1 ;;
  esac
  # The JSON index is the only source of the expected checksum. `go 1.23` names a language
  # version, so it resolves to the newest 1.23.x; `go 1.23.4` names that release exactly.
  index="$(mktemp -d)/index.json"
  curl --proto '=https' --tlsv1.2 -sSfL --retry 3 -o "$index" 'https://go.dev/dl/?mode=json&include=all' ||
    _rhiza_fail "could not download the Go release index" || return 1
  found="$(python3 -c '
import json, sys
index, want, arch = sys.argv[1:]
def key(v):
    return tuple(int(p) for p in v.removeprefix("go").split("."))
for release in sorted(json.load(open(index, encoding="utf-8")), key=lambda r: key(r["version"]) if r["stable"] else (), reverse=True):
    v = release["version"].removeprefix("go")
    if release["stable"] and (v == want or v.startswith(want + ".")):
        for f in release["files"]:
            if f["os"] == "linux" and f["arch"] == arch and f["kind"] == "archive":
                print(f["filename"], f["sha256"])
                sys.exit(0)
sys.exit(1)
' "$index" "$want" "$arch")" || _rhiza_fail "no stable Go release for 'go ${want}' on linux/${arch}" || return 1
  file="${found% *}"
  sha="${found#* }"
  if [ ! -x "$cache/go-${want}/go/bin/go" ]; then
    tmp="$(mktemp -d)"
    _rhiza_fetch_verified "https://go.dev/dl/${file}" "$tmp/${file}" "$sha" || return 1
    mkdir -p "$cache/go-${want}"
    tar -C "$cache/go-${want}" -xzf "$tmp/${file}" || return 1
  fi
  export GOPATH="${GOPATH:-$cache/gopath}"
  export GOMODCACHE="${GOMODCACHE:-$cache/gomod}"
  export PATH="$cache/go-${want}/go/bin:$GOPATH/bin:$PATH"
  go version
}

rhiza_toolchain() {
  local layer
  [ -n "${RHIZA_TASK:-}" ] || _rhiza_fail "RHIZA_TASK is not set" || return 1
  layer="$(uvx "$RHIZA_TASK" print layers)" || _rhiza_fail "rhiza-task could not report the layer" || return 1
  case "$layer" in
    python) ;;
    rust) _rhiza_install_rust || return 1 ;;
    go) _rhiza_install_go || return 1 ;;
    # Guessing would run one language's gates against another's code.
    *) _rhiza_fail "Expected exactly one language layer from rhiza-task, got '${layer}'" || return 1 ;;
  esac
  export RHIZA_LAYER="$layer"
  echo "✅ language layer: ${layer}"
}

rhiza_toolchain

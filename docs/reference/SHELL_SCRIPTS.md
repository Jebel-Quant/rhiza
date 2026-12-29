# Shell Scripts

The shell scripts Rhiza ships into projects: what each one does, how it fails, and how it is
tested. The repository runs none of them itself.

| Script | Shipped by | Runs |
| --- | --- | --- |
| `bundles/devcontainer/.devcontainer/bootstrap.sh` | `devcontainer` | once, when a dev container or Codespace is created |
| `bundles/gitlab/.gitlab/scripts/rhiza_toolchain.sh` | `gitlab` | sourced at the start of every GitLab job that runs a gate |
| `bundles/gitlab-tests/.gitlab/scripts/rhiza_python_version.sh` | `gitlab-tests` | sourced by each GitLab `ci:test` job |
| `bundles/gitlab/.gitlab/scripts/rhiza_release_build.sh` | `gitlab` | in GitLab's `release:build` job |

A synced project has them without the `bundles/<name>/` prefix.

## `bootstrap.sh`

Prepares a dev container. It

1. reads the Python version from `.python-version`,
2. sets uv's environment variables, for itself and in `~/.bashrc`,
3. installs the project with `make install`,
4. installs the marimo notebook tool,
5. installs the pre-commit hook, if the project has a `.pre-commit-config.yaml`.

| Step that fails | Result |
| --- | --- |
| `.python-version` is missing | stops with exit code 1 and a suggested fix |
| `make install` fails | stops with exit code 1 and a suggested fix |
| marimo cannot be installed | warns and continues |
| the pre-commit hook cannot be installed | warns and continues |

Two environment variables change what it does:

| Variable | Default | Meaning |
| --- | --- | --- |
| `INSTALL_DIR` | `./bin` | Where uv is installed. The dev container sets `/home/vscode/.local/bin`, so the host's copy is left alone. |
| `UV_SYNC_ARGS` | `--group test` | The dependency groups `make install` installs. |

If the container starts without its dependencies, run `make install` in it to see the full
error. The usual causes are no network and a full disk (`df -h`).

## `rhiza_toolchain.sh`

GitLab chooses a job's image before the job can ask which language the project uses. Every job
therefore starts on the same image and sources this script, which asks `rhiza-task print layers`
and installs what is missing:

- **Python**: nothing, because uv provides the interpreter.
- **Rust**: `rustup-init`, then the toolchain `rust-toolchain.toml` names.
- **Go**: the newest stable release matching the `go` line in `go.mod`.

Downloads are checked against the published sha256 before they run. The script exports
`RHIZA_LAYER`. A failed download, a wrong checksum or an unknown language fails the job. It does
not set strict mode, because it is sourced and would change the job's own shell.

## `rhiza_python_version.sh`

Makes each GitLab `ci:test` job use the Python version it is named after, by exporting
`UV_PYTHON`. It reads `pyproject.toml` to see whether the project supports that version: the
`Programming Language :: Python :: 3.x` classifiers decide, or `requires-python` if there are
none.

| The project supports | Result |
| --- | --- |
| this version | the job tests on it |
| other versions of the matrix only | the job says so and passes without testing |
| no version of the matrix | the job fails, because no job would test anything |

Like `rhiza_toolchain.sh`, it is sourced and does not set strict mode.

## `rhiza_release_build.sh`

Builds a release and checks it against the tag:

- **Python**: the written version, then the version of every wheel and sdist built.
- **Rust**: the version of every packaged crate.
- **Go**: the version in `internal/version/version.go`, if the file exists.

It then writes a software bill of materials, `sbom.cdx.json`. Any mismatch stops the release.
A project without its language's manifest has nothing to build, and the script says so and
succeeds.

## Tests

All of these run in `make test`, except the last:

- `tests/bundles/test_shipped_shell_scripts.py` finds every `.sh` file in the bundles. It checks
  the syntax, strict mode, and that this page describes the script. It also runs `bootstrap.sh`
  with fake tools, including each failure in the table above.
- `tests/bundles/test_gitlab_release.py` runs `rhiza_release_build.sh` against fixture projects.
- `tests/bundles/test_gitlab_layers.py` covers how the GitLab jobs use `rhiza_toolchain.sh`.
- `tests/bundles/test_gitlab_python_matrix.py` runs the `ci:test` job with `rhiza_python_version.sh`.
- `tests/e2e/test_gitlab_toolchain_e2e.py` runs the toolchain script for real, in `make e2e`.

The `shellcheck` hook lints every script in `make fmt`.

To run the first file alone:

```bash
uv run pytest tests/bundles/test_shipped_shell_scripts.py -v
```

## Adding a script

- Put it in the bundle that ships it, starting with a bash shebang and the license header.
- Use `set -euo pipefail`, unless the script is sourced.
- Say in an error message what failed and what to do about it.
- Add it to the table at the top. The tests fail until you do.

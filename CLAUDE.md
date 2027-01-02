# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

It describes the repository **as it is today**. The reasons behind each rule — which
mechanisms were retired, what broke, and which test now pins the lesson — live in
[`docs/development/HISTORY.md`](docs/development/HISTORY.md). Read that before undoing a
rule that looks arbitrary; most of them were learned the hard way.

## What is Rhiza?

Rhiza is a **collection of reusable configuration templates** for Python, Rust and Go projects — not a runtime library. It has no `src/` directory and no runtime dependencies. Its purpose is to provide and continuously synchronize development infrastructure (the `Makefile` front door, CI workflows, linting configs, test setups) into downstream projects. The sync is performed by the `rhiza` Claude Code plugin ([rhiza-claude](https://github.com/Jebel-Quant/rhiza-claude)) — `/rhiza:update`. Nothing in this repo depends on the archived `rhiza-cli` package.

Downstream projects adopt Rhiza by adding a `.rhiza/template.yml` that lists which bundles to sync from this repository.

## Commands

```bash
make install      # Full setup: installs uv, Python from .python-version, creates .venv, installs deps
make test         # Run all tests with the coverage gate
make fmt          # Run all hooks via prek (ruff, markdownlint, bandit, arbitre, interrogate, ...)
make deps         # Check for unused/missing dependencies (deptry)
make docs-coverage  # Docstring coverage with interrogate (100% required)
make typecheck    # ty and mypy --strict over utils/ and the shipped scripts
make security     # bandit security scan
make rhiza-test   # Conformance checks from pytest-rhiza
make benchmark    # Performance benchmarks
make e2e          # Language-layer end-to-end suite (opt-in, real toolchains)
make book         # Build documentation
make sync-self    # Relink root dogfood files as symlinks into bundles/
make bundle-changes FROM=v1.14.0 TO=v1.15.0 SELECT=rust-local  # Commits between two tags that reach a selection
```

Run a single test with `uv run pytest tests/api/test_makefile_targets.py::TestClass::test_method -v`.

## Command Execution Policy

Follow this order strictly:

1. If a `make` target exists → use `make <target>`
2. No `make` target → use `uv run <command>`
3. Never invoke `.venv/bin/python`, `.venv/bin/pytest`, etc. directly

The virtual environment is managed automatically by `make` and `uv run`. No manual activation is needed.

## Architecture

### Template bundles

The core abstraction is the **bundle** — a named group of configuration files. All bundles
are defined in `.rhiza/template-bundles.yml` (the authoritative list) and live under
`bundles/<name>/`.

**Feature bundles:**

- `core` (required, language-neutral): `.editorconfig`, `cliff.toml`, `.gitignore`,
  `.rhiza/semgrep.yml`, and the `Makefile` front door. It defines no `install` and no `all`.
- `python-core`, `rust-core`, `go-core`: the **language layers** (see below).
- `benchmarks`: pytest-benchmark infrastructure and reporting.
- `github`, `gitlab`: platform configuration and core workflows.
- `docker`, `devcontainer`: containerisation.
- `vscode`: recommended extensions and workspace settings for local editing.
- `book`: documentation with MkDocs + zensical.
- `presentation`: Marp slides.
- `lfs`, `legal`, `renovate`: miscellaneous tooling.

**Platform overlay bundles** pair a feature with a CI platform: `github-tests`,
`github-book`, `github-marimo`, `github-docker`, `github-devcontainer`, `github-paper`,
`github-quality-review`, `gitlab-tests`, `gitlab-book`, `gitlab-marimo`,
`gitlab-quality-review`. They ship workflow stubs. `github-tests` and `gitlab-tests` run any
layer's gates, so they require no particular one.

**Language overlays** `github-python`, `github-rust` and `github-go` (layer group
`github-language`) each ship `.github/dependabot.yml` with their layer's ecosystem. Every
GitHub profile carries the one matching its layer (`tests/bundles/test_github_language_overlays.py`).
They ship no workflow.

**`github-conda`** is the whole of conda support, and opt-in: no profile carries it, and
nothing else rhiza ships may mention conda (`TestCondaIsOptIn`). It owns
`rhiza_conda_recipe.yml`, `conda_recipe.py` and the grayskull lock. The workflow starts on
`workflow_run` after a successful release and only generates a recipe. This repo publishes no
package, so it has no root copy.

**Profiles** (meta-bundles) are curated compositions: `github-project`,
`rust-github-project`, `go-github-project`, `gitlab-project`, `rust-gitlab-project`,
`go-gitlab-project`, `local` (no hosted CI), `rust-local` and `go-local`.

### Dogfooding: `bundles/` is the single source of truth

The files rhiza ships also live at the repo root so this repo runs on its own
infrastructure. Each root dogfood file is a **relative symlink into its owning bundle**
(e.g. `Makefile` → `bundles/core/Makefile`).

- **Edit the bundle file**, never the root path. The root follows automatically.
- After adding a bundle file, run `make sync-self` to create its root link;
  `make sync-self-check` is the local dry-run.
- In CI the invariant is guarded by `tests/bundles/test_bundle_dogfood_symlinks.py`, which
  reuses `utils/link_dogfood.py`'s own carve-out predicate.

Some files **cannot** be symlinks and stay real copies, kept in sync by
`tests/bundles/test_bundle_*_sync.py`:

- `.github/*` platform config and live `.github/workflows/*` — GitHub does not resolve
  symlinks there. Live workflows deliberately differ from the bundle stubs.
- `rulesets/main-branch-protection.json` — the bundle copy prefixes its required context
  with `ci /` because downstream stubs delegate through a `ci` job. Both copies require
  the aggregate `CI gate` check; the root copy also requires `E2E gate`, which consumers
  never run. Changing the file changes no live setting; re-apply
  it (see `docs/ops/BRANCH_PROTECTION.md`). `rhiza_weekly.yml`'s `ruleset-drift` job fails
  when the live required checks differ from the file (`tests/api/test_weekly_ruleset_drift.py`).
- `docs/CONTRIBUTING.md` and `docs/CODE_OF_CONDUCT.md` — GitHub looks them up by path. The `legal`
  bundle ships them to `docs/` because GitHub looks there last, after `.github/` and the root, so
  a consumer's own file always wins (#2092). `tests/bundles/test_bundle_content_validity.py`
  holds the copies identical.
- `.gitignore` / `.gitattributes` files — git opens these with `O_NOFOLLOW`.

Intentional mother-repo overrides that diverge from their bundle source: root `.gitignore`,
`.pre-commit-config.yaml`, `.python-version`, `SECURITY.md`, `renovate.json`. The
exclusion list lives in `utils/link_dogfood.py`. Synced consumers always receive real
files, never symlinks.

### Language layers

Every profile pairs `core` with exactly one language layer. CI workflows and the release
pipeline call targets by name without knowing the language, so the contract is a set of
target names:

| target | owned by | means |
| --- | --- | --- |
| `install` | the layer | make the project's dependencies available |
| `all` | the layer | run the language's full gate set locally |
| `install-uv`, `fmt`, `todos`, `semgrep`, `doctor`, `clean` | core | language-neutral |

Rules:

- **Core never defines `install` or `all`** (`tests/bundles/test_layer_contract.py`).
- Layers share deployment paths on purpose (`.pre-commit-config.yaml`, `.bumpversion.toml`)
  and declare `layer: language` in `template-bundles.yml`. A profile selecting two layers
  fails the tests.
- Each layer owns `test`, `coverage`, `typecheck`, `docs-coverage`, `security`, `license`
  and `deps` — same names, different engines:

| target | python-core | rust-core | go-core |
| --- | --- | --- | --- |
| `install` | `uv venv` + `uv sync` | `rustup show` + `cargo fetch` | `go mod download` |
| `test` | pytest | `cargo nextest` + doctests | `go test ./...` |
| `coverage` | pytest-cov | `cargo llvm-cov` | `go test -coverprofile` + `gocover-cobertura` |
| `typecheck` | ty / mypy | `cargo clippy -D warnings` | `go vet` + golangci-lint |
| `docs-coverage` | interrogate | `RUSTDOCFLAGS=-D missing_docs` | revive `exported` rule |
| `security` | bandit | `cargo deny check advisories` | `govulncheck` |
| `license` | pip-licenses | `cargo deny check licenses` | `go-licenses check` |
| `deps` | `deptry` | `cargo machete` | `go mod tidy -diff` |

- `python-core` and `go-core` ship a **starter test** (`tests/test_rhiza_packaging.py`,
  `internal/version/version_test.go`), because a freshly synced repo with no tests would
  otherwise pass `make test` while running nothing. `python-core` also ships
  `tests/test_rhiza_imports.py`, which imports every module under the source folder, so a
  module-level import of an optional package fails when run with core dependencies only (#1904).
  It walks namespace packages too, and fails if a built project's source folder holds Python but
  no module is found (`tests/bundles/test_import_test_discovery.py`, #1962).

**Two test suites cover the layers.** `tests/bundles/test_layer_contract.py` asserts the
contract from the pinned CLI's task registry — fast, never invokes a toolchain. `tests/e2e/`
syncs each layer into a temp scaffold and runs every gate for real. It is opt-in
(`RHIZA_E2E=1`, set by `make e2e`) and skips a layer whose toolchain is absent, so only
`.github/workflows/rhiza_e2e.yml` proves all three. Narrow a run with
`make e2e E2E_ARGS=tests/e2e/test_go_layer_e2e.py`.

### Where the version config lives

bump-my-version reads only `.bumpversion.toml`, `.bumpversion.cfg`, `setup.cfg` or
`pyproject.toml`; finding none it silently falls back to `git describe`.

- **python-core ships none.** The project's own `pyproject.toml` carries a
  `[tool.bumpversion]` table; pytest-rhiza's `test_pyproject` fails without it or when it
  sets `commit`/`tag` to true.
- **rust-core and go-core ship `.bumpversion.toml`** without `current_version`, so the
  version is read from the newest matching tag. go-core also ships
  `internal/version/version.go` as the file the release rewrites.
- `commit = false` and `tag = false` everywhere: `/rhiza:release` commits and tags itself.
- A Python project may derive its version from the tag (`dynamic = ["version"]`). This
  repo does. Any job building a distribution then needs `fetch-depth: 0`.
- `rhiza_release.yml` verifies a release in two steps: the declared version (skipped when
  dynamic), then the version of what `dist-check --strict` actually built in `dist/`.
  `tests/api/test_release_version_verification.py` runs both against fixture projects.
- The release build job serves every layer: it asks `rhiza-task print layers`, then runs
  `dist-check --strict` and `sbom --strict` whatever the language. Rust checks each packaged
  `.crate` against the tag, Go checks `internal/version/version.go`. Only a Python
  distribution reaches the publish job (`tests/api/test_release_layers.py`).

### The Makefile is a shim over a pinned CLI

There is no synced make layer: no `.rhiza/rhiza.mk`, no `.rhiza/make.d/`. The only make
file shipped is `bundles/core/Makefile`, a short shim whose `%:` catch-all forwards every
target to a pinned `rhiza-task` CLI. `RHIZA_TASK` in that file is the whole version
contract, and the file is template-owned, so a pin bump arrives with a sync.

- Repo-owned targets go in **`local.mk`**, which the Makefile `-include`s and core does
  not gitignore. This repo's `explain-bundles`, `bundle-changes`, `sync-self`, `sync-self-check` and `e2e`
  live there. `tests/api/test_makefile_targets.py` keeps the shim free of repo-owned rules.
- To add a hook around a CLI task, shadow the target with an explicit rule in `local.mk`.
- `tests/api/test_bundle_cli_targets.py` asks the pinned CLI version which tasks it has
  and requires every target the retired make fragments provided (needs network; skips
  offline).
- Docs must not spell a retired target as a `make <target>` code span:
  `tests/docs/test_doc_consistency.py` requires every such span to resolve.

### Settings

Project settings live in `[tool.rhiza-task]` in `pyproject.toml` (or a root `rhiza.toml`
for non-Python layers; `pyproject.toml` wins where both exist). Resolution order:
defaults → `.rhiza/.env` → `pyproject.toml` → `RHIZA_*` environment → CLI flags.

- `.rhiza/.env` is gitignored and developer-local; core ships none.
- This repo sets `source-folder = "utils"` and `layers = ["python"]`. **Leave
  `source-folder` alone**: without it gates resolve `src`, which does not exist, and the
  CLI *skips* a missing folder — `typecheck`, `security`, `docs-coverage`, `deps` and
  `semgrep` would all pass having measured nothing. `tests/utils/test_gate_scope.py`
  asserts the folder exists and holds Python.
- `extra-source-folders` puts the script a bundle ships (`conda_recipe.py` in `github-conda`)
  under the same gates (#1933).
  The same test fails if any Python a bundle ships, other than a test, sits outside both settings.

### The rhiza checks are a dependency

`make rhiza-test` runs [pytest-rhiza](https://github.com/jebel-quant/pytest-rhiza)
conformance checks against the repo — README fences, release tags, manifest and
bump-my-version wiring. The check set is derived from the `layers` setting: neutral
checks (`test_readme`, `test_release_tags`, `test_readme_validation`) plus the active
layer's (`test_pyproject`, `test_docstrings` for Python; `test_cargo_toml` for Rust;
`test_go_module` for Go). The version is pinned through the `pytest-rhiza` setting.

### Dependencies and code quality

- `.python-version` is the single source of truth for the Python version; `uv.lock` pins
  everything else. A dependency group earns its place only if `tests/` or `utils/`
  imports it — tools run through `uvx` or `--with` are not declared, and a notebook declares
  its imports in its own PEP 723 header (`[tool.deptry]` excludes `docs/notebooks`).
- **Ruff**: `ruff.toml` holds the authoritative rule set.
- **Docstrings**: 100% interrogate coverage over `utils`, the shipped scripts and `tests`.
- **Tests**: the coverage floor `make test` enforces, measured over `utils` and the shipped scripts.
- **Hooks**: the runner is [prek](https://github.com/j178/prek), reading
  `.pre-commit-config.yaml`. `make fmt` and every layer's `install` pass
  `--config .pre-commit-config.yaml` explicitly, because prek otherwise also runs the
  template configs nested under `bundles/*-core/`.
- prek's `--all-files` only sees tracked files: `git add` new files before `make fmt`.
- **Pins**: every remote hook, root and bundled, is pinned as `rev: <commit sha>  # frozen: <tag>`,
  the format Renovate rewrites. Renovate waits `minimumReleaseAge: 7 days` before proposing a
  release; only rhiza's own packages are exempt (`tests/api/test_supply_chain_pins.py`).
  A tool a workflow downloads (`uvx`, `--with`, `uv pip install`) and every `setup-uv` step name
  an exact version too, as do the downloads in `local.mk` and the devcontainer's `bootstrap.sh`
  (`tests/api/test_workflow_tool_pins.py`, #1988, #2039).
- **License headers**: every file under `bundles/` starts with the copyright and SPDX lines,
  below a shebang or a front matter's `---`. JSON, `.python-version` and `LICENSE` are exempt
  (`tests/bundles/test_license_headers.py`, #1956, #1957).
- **Spelling**: the [typos](https://github.com/crate-ci/typos) hook (mother repo only) checks
  every tracked text file except `CHANGELOG.md`. A real token typos mistakes for a
  misspelling goes in `[tool.typos]` in `pyproject.toml` with a comment; an entry nothing
  uses any more fails `tests/api/test_typos_gate.py`.

### Template ownership in consumers

All three layers run rhiza-hooks' `check-managed-files`, which rejects a commit changing a
file listed in `.rhiza/template.lock` (minus `exclude:` entries). Only the sync commit in
`/rhiza:update` bypasses it, with `SKIP=check-managed-files`; nothing else should. The
mother repo's root `.pre-commit-config.yaml` does not carry the hook, because there is no
lock here.

### CI/CD

This repo runs on **GitHub Actions only** (`.github/workflows/`). There is no root
`.gitlab-ci.yml`; GitLab support ships as the `gitlab` bundle for downstream consumers,
validated by `tests/bundles/test_gitlab_ci.py` without a GitLab host.
GitLab picks a job's image before any job runs, so every GitLab gate job sources
`.gitlab/scripts/rhiza_toolchain.sh`, which asks `rhiza-task print layers` and installs
Rust or Go from checksum-verified downloads. `release:build` then runs
`.gitlab/scripts/rhiza_release_build.sh`, and only a Python wheel or sdist reaches PyPI
(`tests/bundles/test_gitlab_layers.py`, `tests/bundles/test_gitlab_release.py`).

- `rhiza_ci.yml` runs every gate, plus `dist-check` and `license`, and rolls them into one
  `CI gate` job — a required check.
- `rhiza_ci.yml`, `rhiza_codeql.yml` and `rhiza_weekly.yml` serve every layer: each asks
  `rhiza-task print layers`. CI plans one toolchain entry instead of a Python matrix, with
  no `lowest-deps` or `minimal-deps`, and installs the Rust or Go toolchain in every gate job. CodeQL analyses
  the layer's language. The weekly `dep-compat-test`, `semgrep` and `advisories` jobs run for Python only
  (`tests/api/test_ci_layers.py`). A non-Python project sets its CI profile in `rhiza.toml`.
- `rhiza_ci.yml`'s `minimal-deps` job (Python, every profile) runs rhiza-task's
  `test-minimal`: `tests/test_rhiza_imports.py` in an `--isolated --no-default-groups`
  environment, so a module importing an optional package at load time fails `CI gate` (#1904).
- `rhiza_e2e.yml` is the only place the Rust and Go layers execute in this repo. Its `E2E gate` job is
  the mother repo's second required check, passing only when every job succeeded. Its `docs` job runs
  the gates only this repo has: `docs-examples`, `complexity` (ceiling 15, and 10 for `tests/`, #1998)
  and local links in `README.md` and `docs/` (#1977). Put a gate consumers must not inherit there, not in `rhiza_ci.yml`.
- Python dependency advisories are audited **weekly**, not gated: `rhiza_weekly.yml`'s
  `advisories` job (and GitLab's `weekly:advisories`) runs `pip-audit` over the committed
  `uv.lock`. The Python `security` task stays bandit-only, so an advisory published today
  never fails a pull request (`tests/api/test_weekly_advisories.py`).
- `rhiza_fleet.yml` (mother repo only; no bundle may ship it) runs `utils/fleet_report.py`
  weekly: every consumer found by code search, its synced ref and releases behind, open
  sync PR, `CI gate` state and bundle usage. Report-only, but it fails on zero consumers or
  an API error (`tests/utils/test_fleet_report.py`).
- `rhiza_release.yml`'s `Validate Tag` job refuses an existing release, a version not
  newer than every tag, and a tag on a commit no branch contains.
  `tests/api/test_release_tag_reachability.py` runs that guard's shell.
- Workflow stubs forward secrets **by name**; `secrets: inherit` is banned. Every secret a
  reusable workflow reads must be declared under `workflow_call.secrets` and mapped in its
  stub (`TestSecretForwarding` in `tests/api/test_workflow_hygiene.py`).
- `rhiza_docker.yml` passes `GH_PAT` and `UV_EXTRA_INDEX_URL` as BuildKit **secrets**,
  never build args (`tests/bundles/test_docker_build_secrets.py`).
- `rhiza_paper.yml` runs rhiza-task's `paper` task with `--strict`, using a pinned static
  tectonic binary. `rhiza_book.yml` installs the same engine when a `*.tex` exists (the
  `book` task builds the paper) and runs `book-nav` after the build.
- [arbitre](https://arbitre.jdx.dev) checks workflows and dependabot configs, as a local hook in the
  root config and in every language layer, all on one version (`tests/api/test_arbitre_gate.py`).
  The root `.github/arbitre.yaml` holds the live and the bundle files to the `default` profile; an
  exception goes there with its reason. Consumers get the `github` bundle's file: the same
  profile, for the workflows they wrote themselves too, with exceptions for `rhiza_*.yml` only.
- [zizmor](https://docs.zizmor.sh) audits the live and bundle workflows, actions, dependabot
  and pre-commit configs as a root `.pre-commit-config.yaml` hook, so a finding fails
  `CI gate`. Fix findings at the source; an exception goes in `.github/zizmor.yml` with
  its reason (`tests/api/test_zizmor_gate.py`). Mother repo only, not shipped. The hook runs
  `--offline`; `rhiza_weekly.yml`'s `zizmor-online` job adds the audits that need the GitHub
  API, with the hook's version and file set (`tests/api/test_weekly_zizmor.py`).
- `rhiza_weekly.yml`'s `link-check` job checks external links in `README.md`, and in this repo
  those in `docs/` and `bundles/` too (#2091, #2095).
- Every CI gate (GitHub and GitLab) runs with `--strict`, so a skipped gate fails `CI gate`.
  So do the weekly tasks. The only exemptions are `dist-check`, `book`, `book-nav`, `benchmark`
  and `print`. `tests/api/test_ci_strict.py` holds the list, with a reason for each, and scans
  every workflow but the release ones (#1990).
- When adding a gate, make sure it cannot pass by skipping: a green run that measured
  nothing is the failure this repo has hit most often (see
  [`docs/development/HISTORY.md`](docs/development/HISTORY.md)).

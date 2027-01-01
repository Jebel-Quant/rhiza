# Customization Guide

This guide covers how to extend and adapt Rhiza-based projects without breaking template sync.

## Safe Extension Points

Rhiza provides four extension mechanisms that survive every `/rhiza:update`. **Never edit template-managed files** — `.rhiza/`, the workflow stubs, and (since the make layer retired) the `Makefile` itself are overwritten on the next sync. `check-managed-files` refuses a commit that touches one, so this is enforced rather than merely advised.

| Extension point | Where to add | Committed? | Use for |
|-----------------|--------------|------------|---------|
| `local.mk` | Project root | Yes | Your own make targets, and extending a template task |
| `local-setup.sh` | Project root | Yes | Native binaries the project needs before any gate runs |
| `[tool.rhiza-task]` | `pyproject.toml` | Yes | Settings — `source-folder`, `coverage-fail-under`, … |
| `pyproject.toml` | Project root | Yes | Dependencies, scripts, tool configuration |
| `.rhiza/.env` | Project root | No (gitignored) | Per-developer setting overrides |

### `local.mk` — the project's own targets

The `Makefile` is template-owned and `-include`s `local.mk`, which no sync touches. It is deliberately **not** gitignored: commit it, because anything CI invokes has to be in the repository.

```makefile
# local.mk — committed
train-model: ## Train the ML model
	@uv run python scripts/train.py
```

Targets carrying a `##` comment are listed by `make help` under *Repo-owned targets*, so they stay discoverable next to the template's tasks.

## 🛠️ Extending a Template Task

The `pre-install::` / `post-install::` hooks the synced make layer anchored are **gone**: the tasks live in the pinned `rhiza-task` CLI, which knows nothing about make targets. The replacement is to **shadow** the target from `local.mk` — an explicit rule always beats the shim's `%:` catch-all, so the rule can call the task and then do the extra work.

```makefile
# local.mk
report: $(UVX)
	@$(UVX) $(RHIZA_TASK) test
	@./scripts/publish-test-report.sh
```

`RHIZA_TASK` and `UVX` are defined by the `Makefile` above the `-include`, so a shadowing rule runs the same pinned CLI the rest of the project does — and naming `$(UVX)` as a prerequisite keeps the bootstrap that installs `uv` on a runner without one.

**Shadowing only reaches a task that make resolves.** An explicit rule wins when you type its name, or when another make rule names it as a prerequisite. It does not win when the CLI reaches the task internally: `test` needs `install`, but the shim forwards the goal `test` to `rhiza-task`, which resolves `install` in its own task graph — no make rule of that name is consulted. And CI never invokes make at all; every workflow calls `uvx "$RHIZA_TASK" <gate>` directly.

So shadowing adds work around a task **you invoke**. Work that has to happen before every gate belongs in the setup hook.

## 🧰 Installing System Dependencies

A project may need a native binary before any gate can run — graphviz for a docs plugin, `libpq` for psycopg, pandoc, an ODBC driver. Put it in an executable `local-setup.sh` at the repository root:

```bash
#!/usr/bin/env bash
set -euo pipefail

if ! command -v dot >/dev/null 2>&1; then
    echo "Installing graphviz..."
    sudo apt-get update && sudo apt-get install -y graphviz
fi
```

```bash
chmod +x local-setup.sh
```

Every language layer's `install` runs it first, and `install` is the prerequisite of essentially every gate — so this one file covers a local `make test`, GitHub Actions, GitLab CI and the devcontainer, with no workflow edit anywhere. Commit it: `core` leaves it un-ignored for the same reason it leaves `local.mk` un-ignored — anything CI invokes has to be in the repository.

Three things worth knowing:

- **Guard the expensive part yourself**, as above. The hook runs on every fresh CI job and on every local invocation of a gate.
- **A non-executable hook fails**, with a `chmod +x` hint — a provisioning step someone wrote and believed was running is exactly what must not pass quietly. Having no hook at all simply succeeds, so a project that needs nothing pays nothing, `--strict` runs included.
- **It is a shell script rather than a list of package names**, because a list cannot survive contact with more than one package manager — `graphviz` is spelled the same on apt and brew, `libgl1-mesa-glx` is not — and cannot express "download this tarball" at all. The script puts platform detection with the people who know which platforms they build on.

> Releasing is not a `make` target at all. Releases are driven by the rhiza-claude
> `/rhiza:release` command, which bumps the version, regenerates `CHANGELOG.md`, and
> creates the tag locally; pushing the tag triggers the release workflow.

## 🔒 CodeQL Configuration

The CodeQL workflow (`.github/workflows/rhiza_codeql.yml`) performs security analysis on your code. However, **CodeQL requires GitHub Advanced Security**, which is:

- ✅ **Available for free** on public repositories
- ⚠️ **Requires GitHub Enterprise license** for private repositories

### Automatic Behavior

By default, the CodeQL workflow:
- **Runs automatically** on public repositories
- **Skips automatically** on private repositories (unless you have Advanced Security)

### Controlling CodeQL

You can override the default behavior using a repository variable:

1. Go to your repository → **Settings** → **Secrets and variables** → **Actions** → **Variables** tab
2. Create a new repository variable named `CODEQL_ENABLED`
3. Set the value:
   - `true` - Force CodeQL to run (use if you have Advanced Security on a private repo)
   - `false` - Disable CodeQL entirely (e.g., if it's causing issues)

### For Private Repositories with Advanced Security

If you have a GitHub Enterprise license with Advanced Security enabled:

```bash
# Enable CodeQL for your private repository
gh variable set CODEQL_ENABLED --body "true"
```

### For Users Without Advanced Security

No action needed! The workflow will automatically skip for private repositories. If you want to completely disable it:

```bash
# Disable CodeQL workflow
gh variable set CODEQL_ENABLED --body "false"
```

Or delete the workflow file:

```bash
# Remove CodeQL workflow
git rm .github/workflows/rhiza_codeql.yml
git commit -m "Remove CodeQL workflow"
```

## 🏃 Choosing CI Runners

The reusable CI workflow runs on GitHub-hosted `ubuntu-latest` by default. Two inputs
route its jobs elsewhere, for example to self-hosted or third-party runners:

| input | jobs it routes |
| --- | --- |
| `test-runner` | the Linux entries of the test matrix, `lowest-deps` and `minimal-deps` |
| `quality-runner` | `typecheck`, `deptry`, `rhiza-test`, `pre-commit`, `docs-coverage`, `security`, `dist-check`, `license`, and the lean profile's `quality` |

`generate-matrix` and `CI gate` always stay on `ubuntu-latest`, so planning never waits
for a private runner. macOS entries of the test matrix stay hosted too.

Each input takes either a bare label (`private-linux`) or JSON in any shape that
[`runs-on`](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idruns-on)
accepts: a label, a list of labels, or a `{"group": ..., "labels": ...}` object. Empty
means the default. The planner validates the value and fails with a clear error if it is
malformed. Runner selection changes nothing else: the CI profile still decides which
checks run and on which Python versions.

### Passing the inputs

The synced stub `.github/workflows/rhiza_ci.yml` is template-owned and passes no runner,
so a repository that wants custom runners owns its caller instead. Exclude the stub in
`.rhiza/template.yml`:

```yaml
exclude:
  - .github/workflows/rhiza_ci.yml
```

then keep the stub's content and add a `with:` block to the `ci` job. The values may be
computed from the workflow context, which is how routing by event is done:

```yaml
jobs:
  ci:
    if: github.event_name != 'push' || github.ref == format('refs/heads/{0}', github.event.repository.default_branch)
    uses: jebel-quant/rhiza/.github/workflows/rhiza_ci.yml@vX.Y.Z
    with:
      full-validation: ${{ inputs.full-validation || false }}
      # Same-repository PRs and pushes use an ephemeral private runner;
      # fork PRs keep GitHub-hosted runners, for tests and quality checks alike.
      test-runner: >-
        ${{ (github.event_name != 'pull_request'
             || github.event.pull_request.head.repo.full_name == github.repository)
            && format('["private-linux","ci-run-{0}-{1}"]', github.run_id, github.run_attempt)
            || '' }}
      quality-runner: >-
        ${{ (github.event_name != 'pull_request'
             || github.event.pull_request.head.repo.full_name == github.repository)
            && format('["private-linux","ci-run-{0}-{1}"]', github.run_id, github.run_attempt)
            || '' }}
    secrets:
      RHIZA_SETUP_CREDENTIALS: ${{ secrets.RHIZA_SETUP_CREDENTIALS }}
      GH_PAT: ${{ secrets.GH_PAT }}
      UV_EXTRA_INDEX_URL: ${{ secrets.UV_EXTRA_INDEX_URL }}
```

The condition is written out for each input because `with:` has no way to share a value
between them. Apply it to every input you set: an input left unconditional sends fork PRs
to your private runners, and every routed job, quality checks included, runs the PR's code.

Each label list pairs a static label (`private-linux`) with one derived from
`github.run_id` and `github.run_attempt`, so a re-run asks for fresh runners rather than
matching ones left over from the previous attempt. Every routed job requests exactly those
labels, so the runner provider must register a matching runner for each queued job: one
per Linux test-matrix entry, one each for `lowest-deps` and `minimal-deps` when they run,
and one per quality job.
Rhiza only passes the labels to `runs-on`. How runners are created and matched is up to the
provider.

Once excluded, the file no longer receives template updates, including the `@vX.Y.Z` pin,
and the synced Renovate and Dependabot configs do not bump workflow refs either: they
update only `pyproject.toml` and `uv.lock`. Move the pin when you sync a new rhiza
release, or enable Renovate's `github-actions` manager for that one file.

Things to know before routing jobs to your own runners:

- **The workflow runs untrusted code on whatever runner you pick.** A pull request
  from a fork runs its own code, and on `pull_request` events it can also edit the
  calling workflow. Keep fork PRs on hosted runners, require approval before fork
  workflows run, and restrict runner groups to the repositories that need them.
- **Jobs with no matching runner wait.** They stay in GitHub's normal queue until a
  runner with matching labels appears, or until GitHub's queue timeout cancels them.
- **What a routed job needs:** Linux, `bash`, `git`, `git-lfs` (checkout runs with
  `lfs: true`) and outbound network access. Everything else, including `uv` and Python,
  is installed by the job itself.

## 🔑 Using Your Own Secret Names

The synced workflows read their secrets under fixed names, such as
`RHIZA_SETUP_CREDENTIALS`. To store one under a name that says what it holds, map it in
`.rhiza/template.yml`:

```yaml
secrets:
  RHIZA_SETUP_CREDENTIALS: MOSEKLM_LICENSE
```

The left side is the template's name, the right side the name in your repository's settings.
Only names belong here, never a secret's value. The next sync writes your name into every
workflow that reads the secret:

```yaml
    secrets:
      RHIZA_SETUP_CREDENTIALS: ${{ secrets.MOSEKLM_LICENSE }}
```

The key keeps the template's name, because that is what the reusable workflow declares.

To switch a repository that already uses the old name:

1. Create the secret under its new name. GitHub can't rename one. If you use it for
   Dependabot PRs, create the Dependabot secret under the new name too.
2. Add the mapping and commit it, then sync. Changing the mapping needs no new template
   version.
3. Delete the old secret once the workflows pass.

Things to know:

- **All secrets the synced workflows read can be mapped**, for example `GH_PAT` or
  `UV_EXTRA_INDEX_URL`. `GITHUB_TOKEN` is GitHub's own and can't be.
- **Mistakes stop the sync.** It changes nothing if a name on the left is read by no synced
  workflow, or if a name isn't valid for a GitHub secret.
- **Excluded workflows are yours.** The sync doesn't touch them, so edit the names there.
- **`rhiza_release.yml` looks for both names**, yours first. Another workflow can call it, and
  then passes the secret under the template's name.
- **A mapped secret that doesn't exist is empty**, as an unmapped one is.

## ⚙️ Configuration Variables

Settings belong to the task runner, not to the `Makefile` — which is template-owned, so an assignment there would not survive a sync. `rhiza-task` resolves each one through five layers, later winning over earlier: its defaults, `.rhiza/.env`, `pyproject.toml`, the environment, then CLI flags.

### Project-wide configuration

A `[tool.rhiza-task]` table in `pyproject.toml`, typed by TOML rather than parsed out of strings:

```toml
[tool.rhiza-task]
source-folder = "src/my_package"
coverage-fail-under = 80
```

`uvx rhiza-task print coverage-fail-under` shows what a setting currently resolves to, which is the quickest way to tell whether an override is being read at all. A project with no Python manifest uses `.rhiza/.env`, or exports `RHIZA_*` from `local.mk` for anything that must be committed.

### Per-developer configuration

`.rhiza/.env` is gitignored and read as layer 2, so it is the place for values that should not travel with the repository.

### On-Demand Configuration

Environment variables outrank both files, so a one-off looks like:

```bash
RHIZA_COVERAGE_FAIL_UNDER=80 make test
```

## 🔍 Opt-in Checks

`make rhiza-test` runs the conformance checks that fit the project's language. Six more are off by default, because not every project wants them:

| Check | What it finds |
|-------|---------------|
| `test_workflows` | In GitHub workflows and actions: an action not pinned to a commit, a job without a time limit, `continue-on-error: true`, and outside text pasted into a script |
| `test_docs` | A page missing from the menu in `mkdocs.yml`, and a link to a heading that does not exist |
| `test_imports` | Python: a private name imported from another module, modules that import each other in a circle, and an import against the project's layers |
| `test_test_suite` | Python: a test that checks nothing, and one that is skipped or expected to fail |
| `test_code_size` | Python: a function, class or module that has grown too long |
| `test_public_api` | Python: a public name or parameter that differs from the recorded list |

Turn on the ones you want with `extra-rhiza-checks`. They run in addition to the default checks, and CI picks them up as well:

```toml
[tool.rhiza-task]
extra-rhiza-checks = [
    "pytest_rhiza.checks.test_imports",
    "pytest_rhiza.checks.test_code_size",
]
```

Limits, layers and exceptions go in a table of their own in `pyproject.toml`. All of them are optional:

```toml
[tool.pytest-rhiza]
import-layers = [          # lowest first; a module may import only from the layers below its own
    ["errors"],
    ["risk", "objective"],
    ["optimizer"],
]
max-function-lines = 70
max-class-methods = 35
max-module-statements = 350
tests-without-assertion = ["tests/test_solver.py::test_accepts_a_singular_matrix"]
tests-may-skip = ["tests/windows"]
```

The limits shown are the defaults. Without `import-layers`, only the layer rule is left out.

`test_public_api` compares with `tests/public_api.txt`, and skips until that file exists. Write it once, and again after each change you intend:

```bash
RHIZA_UPDATE_API=1 make rhiza-test
```

The [pytest-rhiza README](https://github.com/Jebel-Quant/pytest-rhiza#readme) describes every rule and setting.

## 🎨 Documentation Customization

You can customize the API documentation and companion book.

### Project Logo

The API documentation can show a logo in the sidebar. Set it in `mkdocs.yml`:

```yaml
theme:
  logo: assets/my-custom-logo.png
```

### Custom Templates

You can customise the look and feel of the documentation site by overriding MkDocs Material theme settings in `mkdocs.yml` (or `mkdocs-base.yml` if you use the split config approach). See the [MkDocs Material documentation](https://squidfunk.github.io/mkdocs-material/customization/) for available options.

For more details on customizing the documentation, see [docs/BOOK.md](BOOK.md).

## 📖 Complete Documentation

For detailed information about extending the task layer — adding targets, shadowing a task, and where settings live — see [Makefile Customisation](../../README.md#makefile-customisation).

For a tutorial walkthrough of these extension points — including the rule about template-managed files, the exclude mechanism, and forking the template for your organisation — see [rhiza-education Lesson 10: Customising Safely](https://github.com/Jebel-Quant/rhiza-education/blob/main/lessons/10-customizing-safely.md).

<!-- Copyright (c) 2025 Jebel Quant Research -->
<!-- SPDX-License-Identifier: MIT -->

# GitLab CI/CD Pipelines

`.gitlab-ci.yml` defines the pipeline and includes the files in `.gitlab/workflows/`. Which of
them your project has depends on the Rhiza bundles it syncs, and which run depends on the rules
in both places.

These files are owned by the template. Change them in
[jebel-quant/rhiza](https://github.com/Jebel-Quant/rhiza), not in your project, or the next sync
overwrites the change.

## Pipelines

| File | Bundle | Runs on | What it does |
| --- | --- | --- | --- |
| `rhiza_ci.yml` | `gitlab-tests` | branches, merge requests | Tests, type checking, security and license checks |
| `rhiza_quality.yml` | `gitlab` | branches, merge requests | Dependency check, pre-commit hooks, distribution check, docstring coverage |
| `rhiza_marimo.yml` | `gitlab-marimo` | default branch, merge requests | Runs every notebook |
| `rhiza_paper.yml` | `gitlab` | default branch, merge requests, when `docs/paper/` changes | Compiles the LaTeX paper to a PDF |
| `rhiza_book.yml` | `gitlab-book` | default branch | Builds the documentation and publishes it to GitLab Pages |
| `rhiza_release.yml` | `gitlab` | tags starting with `v` | Checks, builds and publishes a release |
| `rhiza_weekly.yml` | `gitlab` | schedules, or by hand | Semgrep and a dependency advisory audit, for Python projects |
| `rhiza_renovate.yml` | `gitlab` | schedules, or by hand | Opens merge requests for dependency updates |
| `rhiza_quality_review.yml` | `gitlab-quality-review` | merge requests | Advisory Claude design review (opt-in) |

A push to a branch with an open merge request starts only the merge request pipeline. The default
branch, `main` and `master` always get their own.

Every gate calls the pinned [rhiza-task](https://github.com/Jebel-Quant/rhiza-task) CLI, the same
one `make` runs on your machine. A gate that would skip fails instead.

A job first sources `.gitlab/scripts/rhiza_toolchain.sh`, which asks rhiza-task for the project's
language and installs Rust or Go when it needs to. On Python projects `ci:test` runs once for
each Python version in its matrix; on the others `ci:test:toolchain` runs the tests once. A
`ci:test` job whose version the project does not support says so and passes without testing. The
project's Python classifiers decide, or `requires-python` if it has none.

### Starting the scheduled jobs by hand

Under **Build > Pipelines**, choose **New pipeline**. On a Python project the pipeline offers
`weekly:semgrep` and `weekly:advisories` as manual jobs. To run Renovate as well, add the
variable `RENOVATE_RUN` with the value `true` in the same form.

### Notebooks

`marimo:notebooks` runs each notebook in the folder the `marimo-folder` setting names
(default: `docs/notebooks`). It runs them all even if one fails, and keeps `results/` for a week.

### Releases

Pushing a tag such as `v1.2.3` runs these jobs in order:

1. `release:validate-tag` refuses an existing release, a version that is not newer than every
   other tag, and a tag on a commit no branch contains.
2. `release:build` checks the version, builds the distribution and writes an SBOM.
3. `release:draft` creates the GitLab release.
4. `release:pypi` publishes a Python wheel or sdist. It skips a package marked
   `Private :: Do Not Upload`. Rust crates are kept as job artifacts, not published.
5. `release:finalize` completes the release description.

## Variables

Set these under **Settings > CI/CD > Variables**. Mark tokens as masked, and as protected where
only protected branches and tags need them.

| Variable | Needed for | Meaning |
| --- | --- | --- |
| `PYPI_TOKEN` | Python releases | Token that uploads the package |
| `PYPI_REPOSITORY_URL` | optional | Package index to upload to instead of PyPI |
| `UV_EXTRA_INDEX_URL` | optional | Extra package index for private dependencies |
| `RENOVATE_TOKEN` | Renovate | Project or group access token with the `api`, `read_repository` and `write_repository` scopes |
| `GITHUB_COM_TOKEN` | Renovate | GitHub token for looking up releases on github.com |
| `RENOVATE_ENABLED` | optional | Set to `false` to switch Renovate off |
| `GITHUB_TOKEN` | optional | Raises GitHub's rate limit when the paper and book jobs download the LaTeX engine |
| `CLAUDE_QUALITY_REVIEW_ENABLED` | design review | Set to `true` to switch the review on |
| `ANTHROPIC_API_KEY` | design review | API key the review runs with |
| `CLAUDE_REVIEW_GITLAB_TOKEN` | optional | Access token with the `api` scope. Without it the review stays in the job log |

## Setup

- [ ] Set the variables above that your project needs.
- [ ] Create a weekly schedule under **Build > Pipeline schedules**. Without one,
      `rhiza_weekly.yml` and `rhiza_renovate.yml` never run.
- [ ] For `rhiza_book.yml`, add a root `mkdocs.yml` and enable GitLab Pages.
- [ ] Try the release with a test tag, as [TESTING.md](TESTING.md) describes.

Template updates do not come from a pipeline. Run `/rhiza:update` locally; it opens the merge
request.

## Troubleshooting

| Problem | Check |
| --- | --- |
| The pipeline does not start | `.gitlab-ci.yml` is at the repository root and passes the pipeline editor's validation |
| Weekly checks or Renovate never run | A pipeline schedule exists |
| The book job fails at once | There is a root `mkdocs.yml` |
| The site is not published | GitLab Pages is enabled, and the `pages` job ran on the default branch |
| The release fails at validation | The tag starts with `v`, is newer than every other tag, and is on a branch |
| The upload to PyPI fails | `PYPI_TOKEN` is set, and available to the tag if it is protected |

[COMPARISON.md](COMPARISON.md) lists the differences from the GitHub workflows.

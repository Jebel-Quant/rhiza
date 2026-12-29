<!-- Copyright (c) 2025 Jebel Quant Research -->
<!-- SPDX-License-Identifier: MIT -->

# Testing the GitLab Pipelines

How to check that the synced pipelines work in your GitLab project. [README.md](README.md)
describes each pipeline and the variables it needs.

## Check the configuration

In your project, open **Build > Pipeline editor** and choose **Validate**. This resolves the
includes, which a plain YAML check cannot do.

The API does the same for the committed configuration:

```bash
curl --header "PRIVATE-TOKEN: <your_access_token>" \
  "https://gitlab.com/api/v4/projects/<project_id>/ci/lint"
```

## Run the gates locally

The jobs run the same tasks as `make`:

```bash
make fmt
make test
make typecheck
make deps
make docs-coverage
make security
make license
```

## Try each pipeline

| Pipeline | How to start it | What to expect |
| --- | --- | --- |
| `rhiza_ci.yml`, `rhiza_quality.yml` | Push a branch | Every `ci:` and `quality:` job passes; a Python project has one `ci:test` job for each Python version, and the log of each names the version it tested or skipped |
| `rhiza_marimo.yml` | Open a merge request | `marimo:notebooks` lists the notebooks it ran |
| `rhiza_paper.yml` | Change a file in `docs/paper/` in a merge request | `paper:build` keeps a PDF as an artifact |
| `rhiza_book.yml` | Merge to the default branch | The `pages` job publishes the site |
| `rhiza_weekly.yml`, `rhiza_renovate.yml` | Create a pipeline schedule and run it, or [start them by hand](README.md#starting-the-scheduled-jobs-by-hand) | `weekly:semgrep` and `weekly:advisories` run on a Python project; `renovate` runs on any |
| `rhiza_quality_review.yml` | Open a merge request with the review switched on | `quality-review:claude` posts a note, or prints the review in its log |
| `rhiza_release.yml` | Push a tag | The release appears, and a Python package is published |

A tag starts a real release. To test one without publishing to PyPI, point
`PYPI_REPOSITORY_URL` at a test index first, or do it in a fork without `PYPI_TOKEN`; there
`release:pypi` fails, and every job before it is still tested.

The version in the project has to match the tag, and the tag has to be newer than every other
tag. Change the version, commit it, then tag that commit, for example:

```bash
git tag v0.0.1rc1
git push origin v0.0.1rc1
```

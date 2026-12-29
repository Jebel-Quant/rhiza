<!-- Copyright (c) 2025 Jebel Quant Research -->
<!-- SPDX-License-Identifier: MIT -->

# GitHub Actions and GitLab CI Compared

Rhiza ships pipelines for both platforms. They run the same gates through the same pinned
rhiza-task CLI. This page lists what differs.

## Which file does what

| Purpose | GitHub | GitLab |
| --- | --- | --- |
| Entry point | each file in `.github/workflows/` | `.gitlab-ci.yml`, which includes `.gitlab/workflows/` |
| Tests and gates | `rhiza_ci.yml` | `rhiza_ci.yml` and `rhiza_quality.yml` |
| Notebooks | `rhiza_marimo.yml` | `rhiza_marimo.yml` |
| Paper | `rhiza_paper.yml` | `rhiza_paper.yml` |
| Documentation | `rhiza_book.yml` | `rhiza_book.yml` |
| Release | `rhiza_release.yml` | `rhiza_release.yml` |
| Weekly checks | `rhiza_weekly.yml` | `rhiza_weekly.yml` |
| Design review (opt-in) | `rhiza_quality_review.yml` | `rhiza_quality_review.yml` |
| Dependency updates | Dependabot, or the Renovate app | `rhiza_renovate.yml` |
| Template updates | `rhiza_sync.yml`, or `/rhiza:update` | `/rhiza:update` |
| CodeQL | `rhiza_codeql.yml` | not available |
| OpenSSF Scorecard | `rhiza_scorecard.yml` | not available |
| Benchmarks | `rhiza_benchmark.yml` | not available |
| Docker image | `rhiza_docker.yml` | not available |
| Dev container | `rhiza_devcontainer.yml` | not available |

## How they behave differently

| | GitHub | GitLab |
| --- | --- | --- |
| Python versions | read from the project when the workflow runs | a fixed list in `rhiza_ci.yml`, skipping versions the project does not support |
| Where the logic lives | most workflows call a reusable workflow in jebel-quant/rhiza | complete files, synced into the project |
| PyPI login | trusted publishing, no stored token | the `PYPI_TOKEN` variable |
| Release | a draft until the last job publishes it | visible as soon as `release:draft` creates it |
| Documentation output | `_book/` | `public/`, which GitLab Pages requires |
| Compiled paper | an artifact and the `paper` branch | an artifact |
| Weekly link check | yes | no |
| Schedules | in the workflow file | set up in the project, under **Build > Pipeline schedules** |

## The same thing in both syntaxes

| GitHub Actions | GitLab CI |
| --- | --- |
| `on: pull_request` | `rules: - if: $CI_PIPELINE_SOURCE == "merge_request_event"` |
| `runs-on:` and `container:` | `image:` |
| `strategy: matrix:` | `parallel: matrix:` |
| `actions/upload-artifact` | `artifacts: paths:` |
| `${{ secrets.NAME }}` | `$NAME` |
| `needs:` | `needs:` |

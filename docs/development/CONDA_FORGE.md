# Conda-forge Recipes

Conda support is opt-in. It ships in the `github-conda` bundle, which no profile includes;
without it nothing in a project deals with conda. Add it to `.rhiza/template.yml` and run
`/rhiza:update`:

```yaml
profiles:
  - github-project
templates:
  - github-conda
```

With the bundle, Rhiza **generates** a conda-forge recipe for each public PyPI release. It
does **not publish** anything to conda-forge. A package reaches conda-forge only through a
*feedstock*, a repository in the `conda-forge` organisation that conda-forge's
infrastructure builds and uploads from. Changes to a feedstock are reviewed and merged by
its maintainers. The recipe Rhiza produces is an input to that process: the first
submission of a new package, or a reference when you review an update.

| Step | Who does it | Where |
| --- | --- | --- |
| Generate `meta.yaml` with grayskull, verified against the PyPI sdist | Rhiza (`rhiza_conda_recipe.yml`) | `conda-recipe` workflow artifact |
| Submit the first recipe | You | PR to [conda-forge/staged-recipes](https://github.com/conda-forge/staged-recipes) |
| Review and merge the first recipe | conda-forge reviewers | `staged-recipes` |
| Propose each later version | conda-forge's autotick bot (`regro-cf-autotick-bot`) | PR to `conda-forge/<name>-feedstock` |
| Review and merge updates | Feedstock maintainers (you) | `<name>-feedstock` |
| Build and upload packages | conda-forge CI | the `conda-forge` channel |

## What the workflow does

`.github/workflows/rhiza_conda_recipe.yml` starts when the `(RHIZA) RELEASE` workflow
succeeds for a pushed tag. It fails, before asking PyPI anything, when the package did not
go to **public PyPI**: `RELEASE_PUBLISHER` is set to something other than `pypi`,
`PYPI_REPOSITORY_URL` points at another index, or the project is classified
`Private :: Do Not Upload`. Such a project should not select the bundle.

GitHub reads the workflow from the default branch, so automatic runs begin with the first
release after the bundle is merged. A repository that calls `rhiza_release.yml` from a
workflow with another name has to start it by hand.

The workflow runs `.github/scripts/conda_recipe.py`, which:

1. asks grayskull (pinned, `meta.yaml` format) for exactly `<name>==<tag version>`, never
   for whatever PyPI currently calls "latest";
2. retries for up to five attempts, a minute apart, while PyPI's metadata for the
   just-published version propagates (a grayskull crash is not retried);
3. verifies the recipe's `version`, source filename and `sha256` against PyPI's record of
   that release. A recipe for an older release fails here, it does not count as success;

It then uploads `conda-recipe/meta.yaml` as the `conda-recipe` artifact of the run.

The release is finished before this starts, so a failure here never affects it.

### Upgrading from v1.16.0 or earlier

Until v1.16.0 every GitHub project had a `conda` job in its release, switched off with the
repository variable `PUBLISH_CONDA`. That job, the variable and the note in the release text
are gone. Add `github-conda` to keep generating recipes; delete the variable either way.

## Regenerating the recipe for an existing release

To regenerate a recipe without rebuilding, re-tagging or republishing the package, for
example when the run failed or its artifact has expired, start the same workflow by hand:

```bash
gh workflow run rhiza_conda_recipe.yml -f tag=v1.2.3
gh run list --workflow rhiza_conda_recipe.yml --limit 1   # find the run id
gh run download <run-id> -n conda-recipe
```

or **Actions → (RHIZA) CONDA RECIPE → Run workflow** in the GitHub UI.

The tag must exist and its version must already be on PyPI. Its only permission is `contents: read`, so
it cannot publish, tag or edit a release. It reads the script from the commit you run the
workflow from, not from the tag. You can therefore regenerate a recipe for a release
that was tagged before the script was synced into your repository.

## First release: submitting to `staged-recipes`

A package that is not on conda-forge yet is added once, by pull request:

1. Download the `conda-recipe` artifact for the release you want to submit.
2. Fork [conda-forge/staged-recipes](https://github.com/conda-forge/staged-recipes) and
   copy the file to `recipes/<name>/meta.yaml`.
3. Review what grayskull produced. It is a draft, not a finished recipe:
    - `extra.recipe-maintainers` lists the GitHub handles who will maintain the
      feedstock. Add yourself and any co-maintainers.
    - Check `requirements` against `pyproject.toml`. Optional dependencies, extras and
      platform markers often need adjusting.
    - Check that `license` and `license_file` name the licence file that is actually in the
      sdist.
    - Keep the `test` section meaningful: `imports` plus `pip check` at minimum.
4. Open the pull request and follow the staged-recipes checklist. conda-forge reviewers
   will comment, and the recipe is merged once they approve.
5. On merge, conda-forge creates `conda-forge/<name>-feedstock` and grants the listed
   maintainers access. That feedstock is the recipe's home from then on.

## Later releases: the feedstock's bot

After the feedstock exists you do not need to submit Rhiza's recipe again. conda-forge's
autotick bot watches PyPI. When a new version appears, it opens a pull request on the
feedstock that bumps `version`, updates `sha256` and resets the build number to 0.

Review that PR as a maintainer before merging:

- **Version and checksum.** Compare with the `conda-recipe` artifact from your release
  run, whose `version` and `sha256` were checked against PyPI. They should agree.
- **Dependencies.** The bot does not always update `requirements`. Diff the artifact's
  `requirements` against the feedstock's recipe and port any new, removed or re-pinned
  dependency to the bot's branch.
- **Rerender.** If conda-forge's linter or CI asks for it, comment
  `@conda-forge-admin, please rerender` on the PR.

### Preserve feedstock-specific changes

The feedstock's recipe is the source of truth for conda-forge, not Rhiza's artifact. Over
time it collects changes grayskull cannot know about: patches, `skip` selectors, extra
test commands, `noarch` choices, extra maintainers and feedstock settings in
`conda-forge.yml`. **Never overwrite the feedstock's `meta.yaml` with a regenerated
recipe.** Treat the artifact as a reference. Diff it, and carry over only what actually
changed upstream, usually version, checksum and dependencies.

## Not covered yet

Optional conda build or install checks, and the newer v1 `recipe.yaml` format built with
`rattler-build`, are possible follow-ups. Rhiza currently generates the `meta.yaml`
format, which `staged-recipes` and existing feedstocks accept.

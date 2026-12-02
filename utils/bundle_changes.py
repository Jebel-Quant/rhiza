# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml"]
# ///
"""List the changes between two rhiza releases that reach one consumer's bundles (#1850).

A sync PR jumps between template releases, and ``CHANGELOG.md`` describes the whole
repository: a Rust project on ``rust-local`` has to read about ``github-book`` and
``gitlab-marimo`` to find the two lines that concern it. This answers the narrower
question -- *given two tags and a bundle selection, which commits changed something that
consumer receives?* -- so ``/rhiza:update`` can put only those in the PR body.

The answer comes from the paths each bundle delivers, not from commit scopes: it holds
whatever the commit messages say. A bundle delivers

* every file under ``bundles/<name>/``, which is what a sync copies; and
* every reusable workflow its stubs call. A ``github-tests`` stub runs
  ``jebel-quant/rhiza/.github/workflows/rhiza_ci.yml@<tag>``, so a change to that live file
  reaches the consumer with no change under ``bundles/github-tests/`` at all.

The selection is resolved the way a sync resolves it: profiles expand to their bundles, and
``requires`` is followed transitively, both read from ``.rhiza/template-bundles.yml`` at the
*newer* tag. A bundle that existed only at the older tag still reports its removal.

Example:
    For a consumer's ``.rhiza/template.yml``::

        $ uv run utils/bundle_changes.py v1.14.0 v1.15.0 --template path/to/template.yml

    or for an explicit selection, as JSON::

        $ uv run utils/bundle_changes.py v1.14.0 v1.15.0 --select rust-local --json
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess  # nosec B404  # read-only git queries on a local repository
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml  # type: ignore[import-untyped]

_ROOT = Path(__file__).resolve().parents[1]
_CONFIG = ".rhiza/template-bundles.yml"
_GIT = shutil.which("git") or "/usr/bin/git"
# A stub's call into this repository's reusable workflows.
_CALLS = re.compile(r"uses:\s*jebel-quant/rhiza/(\.github/workflows/[^@\s]+)@", re.IGNORECASE)
# A release commit rewrites every stub's `@vX.Y.Z` and the changelog: it touches every
# bundle with workflows and says nothing about any of them.
_RELEASE = re.compile(r"^chore: release v\d")


class SelectionError(ValueError):
    """A profile or bundle name that the newer release does not define."""


@dataclass(frozen=True)
class Commit:
    """One commit that changed something a bundle delivers."""

    sha: str
    subject: str


@dataclass
class BundleChanges:
    """The commits that touched one bundle, and the paths that made them count."""

    bundle: str
    paths: list[str] = field(default_factory=list)
    commits: list[Commit] = field(default_factory=list)


def _git(repo: Path, *args: str) -> str:
    """Run a read-only git command.

    Args:
        repo: The repository.
        *args: git's arguments.

    Returns:
        Its standard output.
    """
    return subprocess.run(  # noqa: S603  # nosec B603  # resolved git path, fixed subcommands, no shell
        [_GIT, *args], cwd=repo, capture_output=True, text=True, check=True
    ).stdout


def _show(repo: Path, ref: str, path: str) -> str | None:
    """Return a file's content at a ref, or ``None`` when it does not exist there.

    Args:
        repo: The repository.
        ref: The tag or commit.
        path: Repo-relative path.

    Returns:
        The content, or ``None``.
    """
    try:
        return _git(repo, "show", f"{ref}:{path}")
    except subprocess.CalledProcessError:
        return None


def _expand(bundles: dict[str, Any], profiles: dict[str, Any], name: str) -> list[str]:
    """Return the bundles one selected name stands for.

    Args:
        bundles: The ``bundles`` table.
        profiles: The ``profiles`` table.
        name: A profile or bundle name.

    Returns:
        A profile's bundles, or the bundle itself.

    Raises:
        SelectionError: When *name* is neither a profile nor a bundle.
    """
    if name in profiles:
        return list(profiles[name].get("bundles") or [])
    if name in bundles:
        return [name]
    message = f"'{name}' is neither a profile nor a bundle in this release"
    raise SelectionError(message)


def resolve(config: dict[str, Any], selected: list[str]) -> list[str]:
    """Expand profiles and follow ``requires``, as a sync does.

    Args:
        config: The parsed ``template-bundles.yml``.
        selected: Profile and bundle names.

    Returns:
        Every bundle the selection delivers, sorted.

    Raises:
        SelectionError: When a selected name is neither a profile nor a bundle, or a
            profile or ``requires`` names a bundle that does not exist.

    Example:
        >>> cfg = {"profiles": {"p": {"bundles": ["a"]}},
        ...        "bundles": {"a": {"requires": ["b"]}, "b": {}, "c": {}}}
        >>> resolve(cfg, ["p", "c"])
        ['a', 'b', 'c']
    """
    bundles, profiles = config.get("bundles") or {}, config.get("profiles") or {}
    queue = [bundle for name in selected for bundle in _expand(bundles, profiles, name)]
    seen: set[str] = set()
    while queue:
        name = queue.pop()
        if name in seen:
            continue
        if name not in bundles:
            message = f"'{name}' is required but is not a bundle in this release"
            raise SelectionError(message)
        seen.add(name)
        queue.extend((bundles[name] or {}).get("requires") or [])
    return sorted(seen)


def _delivered_paths(repo: Path, refs: tuple[str, str], bundle: str) -> list[str]:
    """Return the paths whose changes reach a consumer of one bundle.

    The bundle's folder, plus each reusable workflow a stub in it calls -- read at both
    refs, so a stub added or dropped between them still counts.

    Args:
        repo: The repository.
        refs: The older and newer ref.
        bundle: The bundle.

    Returns:
        Repo-relative paths, sorted.
    """
    folder = f"bundles/{bundle}"
    paths = {folder + "/"}
    for ref in refs:
        listing = _git(repo, "ls-tree", "-r", "--name-only", ref, "--", folder)
        for path in listing.splitlines():
            if "/.github/workflows/" in path:
                paths.update(_CALLS.findall(_show(repo, ref, path) or ""))
    return sorted(paths)


def changes(repo: Path, old: str, new: str, selected: list[str]) -> list[BundleChanges]:
    """Return, per delivered bundle, the commits between two refs that touched it.

    Args:
        repo: The rhiza repository.
        old: The release the consumer is on.
        new: The release it is moving to.
        selected: Its profiles and bundles.

    Returns:
        One entry per bundle with at least one commit, in bundle order.
    """
    # Both refs first: an unknown tag would otherwise read as an empty config, and every
    # name would be reported as unknown instead of the tag.
    for ref in (old, new):
        _git(repo, "rev-parse", "--verify", f"{ref}^{{commit}}")
    config = yaml.safe_load(_show(repo, new, _CONFIG) or "{}") or {}
    result = []
    for bundle in resolve(config, selected):
        paths = _delivered_paths(repo, (old, new), bundle)
        log = _git(repo, "log", "--no-merges", "--format=%h%x09%s", f"{old}..{new}", "--", *paths)
        commits = [
            Commit(*line.split("\t", 1))
            for line in log.splitlines()
            if "\t" in line and not _RELEASE.match(line.split("\t", 1)[1])
        ]
        if commits:
            result.append(BundleChanges(bundle, paths, commits))
    return result


def to_markdown(entries: list[BundleChanges], old: str, new: str) -> str:
    """Render the changes for a sync PR body: one section per bundle, nothing else.

    Args:
        entries: What :func:`changes` returned.
        old: The older ref.
        new: The newer ref.

    Returns:
        Markdown.

    Example:
        >>> print(to_markdown([BundleChanges("core", ["bundles/core/"], [Commit("abc1234", "fix: x")])], "v1", "v2"))
        ## Template changes v1 → v2
        <BLANKLINE>
        ### core
        <BLANKLINE>
        - fix: x (abc1234)
        >>> print(to_markdown([], "v1", "v2"))
        ## Template changes v1 → v2
        <BLANKLINE>
        No changes to the selected bundles.
    """
    lines = [f"## Template changes {old} → {new}", ""]
    if not entries:
        lines.append("No changes to the selected bundles.")
    for entry in entries:
        lines += [f"### {entry.bundle}", ""]
        lines += [f"- {c.subject} ({c.sha})" for c in entry.commits]
        lines.append("")
    return "\n".join(lines).rstrip("\n")


def _selection(args: argparse.Namespace) -> list[str]:
    """Return the profiles and bundles the command line names.

    Args:
        args: The parsed arguments.

    Returns:
        The names, from ``--template`` and ``--select`` together.
    """
    names = list(args.select or [])
    if args.template:
        declared = yaml.safe_load(Path(args.template).read_text(encoding="utf-8")) or {}
        names += list(declared.get("profiles") or []) + list(declared.get("templates") or [])
    return names


def main(argv: list[str] | None = None) -> int:
    """Print the changes between two releases for one consumer's selection.

    Args:
        argv: Arguments; the process's own when ``None``.

    Returns:
        The exit status.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("old", help="the release the consumer is on, e.g. v1.14.0")
    parser.add_argument("new", help="the release it moves to, e.g. v1.15.0")
    parser.add_argument("--template", help="a consumer's .rhiza/template.yml")
    parser.add_argument("--select", nargs="+", help="profiles or bundles, instead of or besides --template")
    parser.add_argument("--repo", type=Path, default=_ROOT, help="the rhiza checkout (default: this one)")
    parser.add_argument("--json", action="store_true", help="print JSON instead of markdown")
    args = parser.parse_args(argv)
    selected = _selection(args)
    if not selected:
        parser.error("name a selection with --template or --select")
    try:
        entries = changes(args.repo, args.old, args.new, selected)
    except SelectionError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as error:
        print(f"error: git failed: {error.stderr.strip()}", file=sys.stderr)
        return 1
    if args.json:
        payload = [
            {"bundle": e.bundle, "paths": e.paths, "commits": [{"sha": c.sha, "subject": c.subject} for c in e.commits]}
            for e in entries
        ]
        print(json.dumps({"from": args.old, "to": args.new, "bundles": payload}, indent=2))
    else:
        print(to_markdown(entries, args.old, args.new))
    return 0


if __name__ == "__main__":
    sys.exit(main())

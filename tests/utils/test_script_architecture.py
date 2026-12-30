"""The shape of the scripts this repository runs and ships, measured instead of judged.

``/rhiza:quality`` scores architecture and size by having a model read the import graph and
the line counts on every run. Both are facts, so they are asserted here instead. Block
complexity is not repeated: rhiza-task's ``complexity`` gate measures it.

Each script runs on its own, most of them as ``uv run utils/<name>.py`` and the shipped one
inside a consumer's workflow, where no sibling module exists. That is why the rule is "imports
no other script" rather than only "no cycles".
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPTS = sorted([*_ROOT.glob("utils/*.py"), *_ROOT.glob("bundles/*/.github/scripts/*.py")])

# Third-party packages a script may import. PyYAML is the only one `utils/` needs.
_THIRD_PARTY = {"yaml"}

# The largest today are fleet_report.py (510 lines) and conda_recipe.py's `generate` (38 lines
# below its docstring). The ceilings leave room to edit, not room to double.
_MAX_MODULE_LINES = 600
_MAX_BODY_LINES = 45


def _imports(tree: ast.AST) -> set[str]:
    """Return the top-level name of every import, those inside a function included.

    Args:
        tree: A parsed module.

    Returns:
        Top-level package names; a relative import is reported as ``.``.
    """
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            names.add("." if node.level else str(node.module).split(".")[0])
    return names


def _deferred_imports(tree: ast.AST) -> list[int]:
    """Return the line of every import inside a function, where a cycle can hide.

    Args:
        tree: A parsed module.

    Returns:
        Line numbers, sorted.
    """
    functions = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)]
    return sorted(
        {node.lineno for fn in functions for node in ast.walk(fn) if isinstance(node, ast.Import | ast.ImportFrom)}
    )


def _body_lines(function: ast.FunctionDef | ast.AsyncFunctionDef) -> int:
    """Return a function's length without its signature and docstring.

    Args:
        function: The function node.

    Returns:
        The number of source lines the body spans.
    """
    body = function.body[1:] if ast.get_docstring(function) is not None else function.body
    return int(body[-1].end_lineno or 0) - body[0].lineno + 1 if body else 0


def _parse(script: Path) -> ast.Module:
    """Return a script's syntax tree."""
    return ast.parse(script.read_text(encoding="utf-8"))


def _rel(path: Path) -> str:
    """Return a path relative to the repository root."""
    return path.relative_to(_ROOT).as_posix()


def test_the_scan_finds_the_scripts() -> None:
    """An empty glob would pass every assertion below."""
    names = {script.name for script in _SCRIPTS}
    assert {"link_dogfood.py", "fleet_report.py", "conda_recipe.py"} <= names


@pytest.mark.parametrize("script", _SCRIPTS, ids=_rel)
def test_a_script_imports_only_the_standard_library_and_yaml(script: Path) -> None:
    """No script imports another, so there is no layering to break and no cycle to hide."""
    unexpected = _imports(_parse(script)) - set(sys.stdlib_module_names) - _THIRD_PARTY
    assert not unexpected, f"{_rel(script)} imports {sorted(unexpected)}; each script must run on its own"


@pytest.mark.parametrize("script", _SCRIPTS, ids=_rel)
def test_a_script_has_no_deferred_import(script: Path) -> None:
    """An import inside a function hides a dependency from anyone reading the top of the file."""
    assert not _deferred_imports(_parse(script)), f"{_rel(script)} imports inside a function"


@pytest.mark.parametrize("script", _SCRIPTS, ids=_rel)
def test_a_script_stays_small(script: Path) -> None:
    """Size is what the complexity gate cannot see: a long run of simple lines scores 1."""
    lines = len(script.read_text(encoding="utf-8").splitlines())
    assert lines <= _MAX_MODULE_LINES, f"{_rel(script)} has {lines} lines; the ceiling is {_MAX_MODULE_LINES}"
    functions = [node for node in ast.walk(_parse(script)) if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)]
    long = {fn.name: _body_lines(fn) for fn in functions if _body_lines(fn) > _MAX_BODY_LINES}
    assert not long, f"{_rel(script)} has functions above {_MAX_BODY_LINES} lines: {long}"


def test_the_import_scan_sees_inside_functions() -> None:
    """The control: a sibling import is found at the top, in a function and in relative form."""
    tree = ast.parse("import fleet_report\ndef f():\n    from link_dogfood import relink\nfrom . import x\n")
    assert _imports(tree) == {"fleet_report", "link_dogfood", "."}
    assert _deferred_imports(tree) == [3]


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ('def f():\n    """Say.\n\n    More.\n    """\n    a = 1\n    return a\n', 2),
        ("def f():\n    a = 1\n\n    return a\n", 3),
        ('def f():\n    """Only a docstring."""\n', 0),
    ],
    ids=["docstring excluded", "blank line counted", "docstring only"],
)
def test_body_lines_counts_code_not_prose(source: str, expected: int) -> None:
    """The control for the length ceiling, which must not punish a long docstring."""
    function = ast.parse(source).body[0]
    assert isinstance(function, ast.FunctionDef)
    assert _body_lines(function) == expected

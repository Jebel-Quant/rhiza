"""Every test here must be able to fail.

A test that asserts nothing passes whatever the code does, and coverage counts it all the
same. ``/rhiza:quality`` samples the suite for this by reading; this reads all of it.

A test qualifies when it holds an ``assert``, calls ``pytest.raises`` or ``pytest.fail``, or
calls a helper named ``assert_*``, whose own body must then hold one of those.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
_MODULES = sorted(
    path for path in [*_ROOT.glob("tests/**/*.py"), *_ROOT.glob("bundles/**/tests/*.py")] if not path.is_symlink()
)

# Tests that can only pass or skip, and why each is tolerated.
_CANNOT_FAIL = {
    "test_the_action_pin_still_names_a_hadolint_image": "its skip separates an outage from a lint failure",
    "test_the_docker_folder_setting_resolves_to_something": "its skip separates an outage from a wrong folder",
}

_Function = ast.FunctionDef | ast.AsyncFunctionDef


def _can_fail(function: _Function) -> bool:
    """Report whether a function holds something that can fail a test.

    Args:
        function: The function node.

    Returns:
        True for an ``assert``, ``pytest.raises``, ``pytest.fail`` or an ``assert_*`` helper.
    """
    for node in ast.walk(function):
        if isinstance(node, ast.Assert):
            return True
        if isinstance(node, ast.Call):
            called = ast.unparse(node.func)
            if called in {"pytest.raises", "pytest.fail"} or called.rpartition(".")[2].startswith("assert_"):
                return True
    return False


def _functions(prefix: str) -> list[tuple[str, _Function]]:
    """Return ``(module, function)`` for every function whose name starts with ``prefix``.

    Args:
        prefix: The start of the function name.

    Returns:
        One entry per function, fixtures left out.
    """
    return [
        (path.relative_to(_ROOT).as_posix(), node)
        for path in _MODULES
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, _Function)
        and node.name.startswith(prefix)
        and not any("fixture" in ast.unparse(decorator) for decorator in node.decorator_list)
    ]


def test_the_scan_finds_the_suite() -> None:
    """An empty scan would pass every assertion below."""
    assert len(_functions("test_")) > 1000


def test_every_test_can_fail() -> None:
    """A test without an assertion is a green tick over nothing."""
    inert = [f"{module}::{fn.name}" for module, fn in _functions("test_") if not _can_fail(fn)]
    unexplained = [name for name in inert if name.rpartition("::")[2] not in _CANNOT_FAIL]
    assert not unexplained, f"these tests assert nothing: {unexplained}"


def test_every_assert_helper_can_fail() -> None:
    """A helper named ``assert_*`` that asserts nothing would excuse every test calling it."""
    inert = [f"{module}::{fn.name}" for module, fn in _functions("assert_") if not _can_fail(fn)]
    assert not inert, f"these helpers assert nothing: {inert}"


@pytest.mark.parametrize("name", sorted(_CANNOT_FAIL))
def test_every_exemption_is_still_needed(name: str) -> None:
    """An exemption for a test that was fixed or removed would hide the next one."""
    assert [fn.name for _, fn in _functions("test_") if fn.name == name and not _can_fail(fn)] == [name]


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("assert x", True),
        ("with pytest.raises(ValueError): f()", True),
        ("harness.assert_passed(x)", True),
        ("pytest.skip('offline')", False),
        ("f()", False),
    ],
)
def test_the_detector_tells_them_apart(body: str, expected: bool) -> None:
    """The control for the detector."""
    function = ast.parse(f"def test_x():\n    {body}\n").body[0]
    assert isinstance(function, ast.FunctionDef)
    assert _can_fail(function) is expected

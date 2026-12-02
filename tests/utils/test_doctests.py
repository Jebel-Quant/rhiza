"""Run the doctests in ``utils/``, and fail if there are none to run.

The mother repo had 100% docstring coverage and zero executable examples (#1512).
``make docs-coverage`` asks whether a docstring *exists*; nothing asked whether what it
claims is still true. When this runner was written, the gate that would — the rhiza
checks' ``test_docstrings`` — could not reach this repo's Python: it resolved its search
root from ``SOURCE_FOLDER`` (default ``src``), which does not exist here, and it walked
only *packages*, while ``utils/`` holds loose scripts with no ``__init__.py``.

Both reasons have since gone. ``[tool.rhiza-task] source-folder = "utils"`` points
``make rhiza-test`` at ``utils/``, and pytest-rhiza now collects loose modules too. This
runner stays because it is still the stricter of the two: it fails on a module that
cannot be imported, where pytest-rhiza only warns and skips it. Up to pytest-rhiza 0.7.1
that skip silently covered the two dataclass-bearing modules here (#1879).

The second assertion is the load-bearing one. ``doctest.testmod`` reports success on a
module with no examples, so a runner that only checked for failures would have passed
just as happily before #1512 as after it — measuring nothing, which is the exact failure
mode being closed.
"""

from __future__ import annotations

import doctest
import importlib.util
import sys
from pathlib import Path

import pytest

# Every module in utils/, globbed rather than listed: a hand-kept list silently left
# bundle_changes.py's examples unrun (#1867). A new module without examples still fails
# `test_module_carries_examples`, so adding one remains a deliberate choice.
_MODULES = tuple(sorted(p.stem for p in (Path(__file__).resolve().parents[2] / "utils").glob("*.py")))


def _load(root: Path, name: str):  # type: ignore[no-untyped-def]
    """Load ``utils/<name>.py`` as an importable module."""
    module_path = root / "utils" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, module_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("name", _MODULES)
def test_doctests_pass(root: Path, name: str) -> None:
    """Every doctest example in the module must evaluate to its documented output."""
    module = _load(root, name)
    results = doctest.testmod(
        module,
        verbose=False,
        optionflags=(doctest.ELLIPSIS | doctest.NORMALIZE_WHITESPACE),
    )
    assert results.failed == 0, f"{name}: {results.failed}/{results.attempted} doctests failed"


@pytest.mark.parametrize("name", _MODULES)
def test_module_carries_examples(root: Path, name: str) -> None:
    """Each module must carry at least one example, or the check above measures nothing."""
    module = _load(root, name)
    results = doctest.testmod(module, verbose=False)
    assert results.attempted > 0, (
        f"utils/{name}.py has no doctest examples. `make docs-coverage` will still report "
        f"100% — it only checks that docstrings exist — so nothing would verify that this "
        f"module's documented behaviour is still accurate (#1512)."
    )

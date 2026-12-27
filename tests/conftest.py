"""Pytest configuration for rhiza tests.

Security: this conftest takes no security exceptions. It spawns no subprocess and needs no
``S603``/``S607`` suppressions.
"""

import logging
import pathlib

import pytest


def pytest_configure(config: pytest.Config) -> None:
    """Register the mother-repo-only marker not shipped in the tests bundle's pytest.ini."""
    config.addinivalue_line(
        "markers",
        "e2e: language-layer tests that run real toolchains (opt-in via RHIZA_E2E=1, or `make e2e`)",
    )


@pytest.fixture(scope="session")
def logger() -> logging.Logger:
    """Provide a session-scoped logger for tests."""
    return logging.getLogger(__name__)


@pytest.fixture(scope="session")
def root() -> pathlib.Path:
    """Return the repository root directory."""
    return pathlib.Path(__file__).parent.parent


@pytest.fixture(scope="session")
def test_data_dir(root: pathlib.Path) -> pathlib.Path:
    """Return the directory containing test data."""
    return root / "tests" / "resources"

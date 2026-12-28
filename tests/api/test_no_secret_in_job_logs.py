"""No shipped or live job prints any part of a secret (#2046).

The GitLab Renovate job logged the length and the first ten characters of its access token.
GitLab masks a variable's whole value in a log, not a part of it, so four secret characters
stayed readable. A job that wants to know whether a token works can print the API's status.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_JOBS = sorted(
    path.relative_to(_ROOT).as_posix()
    for pattern in (
        ".github/workflows/*.yml",
        "bundles/*/.github/**/*.yml",
        "bundles/*/.gitlab-ci.yml",
        "bundles/*/.gitlab/**/*.yml",
        "bundles/*/.gitlab/**/*.sh",
    )
    for path in _ROOT.glob(pattern)
)

# `echo` or `printf` followed by a secret's expansion: `$X`, `${X:0:4}` or the length `${#X}`,
# or GitHub's `${{ secrets.X }}`.
_PRINTS_SECRET = re.compile(
    r"\b(?:echo|printf)\b.*"
    r"(?:\$\{?#?[A-Z_]*(?:TOKEN|SECRET|PASSWORD|API_KEY|CREDENTIALS|_PAT)\b|\$\{\{\s*secrets\.)"
)


def _printed(text: str) -> list[str]:
    """Return the lines of a job that print a secret, leaving out comments."""
    lines = (line.strip() for line in text.splitlines())
    return [line for line in lines if not line.startswith("#") and _PRINTS_SECRET.search(line)]


@pytest.mark.parametrize(
    "line",
    [
        'echo "Token length: ${#RENOVATE_TOKEN}"',
        'echo "Token prefix: $(echo $RENOVATE_TOKEN | cut -c1-10)..."',
        "- printf '%s' \"${PYPI_TOKEN:0:4}\"",
        'echo "$ANTHROPIC_API_KEY"',
        'echo "${{ secrets.GH_PAT }}"',
    ],
)
def test_the_scan_catches_a_printed_secret(line):
    """Positive control, starting with the two lines the job carried."""
    assert _printed(line) == [line]


@pytest.mark.parametrize(
    "line", ['echo "RENOVATE_TOKEN is not set"', '--header "PRIVATE-TOKEN: $RENOVATE_TOKEN"', 'echo "$TAG"']
)
def test_the_scan_allows_naming_or_sending_a_secret(line):
    """A message may name the variable, and a request has to carry its value."""
    assert _printed(line) == []


def test_the_scan_reads_the_job_that_leaked():
    """Positive control: an empty scan would pass the test below."""
    assert "bundles/gitlab/.gitlab/workflows/rhiza_renovate.yml" in _JOBS


@pytest.mark.parametrize("path", _JOBS)
def test_no_job_prints_a_secret(path):
    """Not its value, a part of it, or its length."""
    assert _printed((_ROOT / path).read_text(encoding="utf-8")) == []

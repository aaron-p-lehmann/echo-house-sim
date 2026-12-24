"""pytest setup for the whole repo (python3 -m pytest, or ./run_tests.sh).

- The repo root is on the import path (pytest.ini's pythonpath), so tests import the packages:
  import lib.engine.
- The test labels are the markers listed in pytest.ini. --strict-markers there makes a misspelt one
  on a test an error, and this file makes a misspelt one after -m an error too (pytest would just
  run nothing).
"""

import re

import pytest


def pytest_configure(config: pytest.Config) -> None:
    known = {line.split(":")[0].split("(")[0].strip() for line in config.getini("markers")}
    words = set(re.findall(r"[\w-]+", config.option.markexpr or "")) - {"and", "or", "not"}
    unknown = words - known
    if unknown:
        raise pytest.UsageError(
            f"Unknown test label(s) in -m: {', '.join(sorted(unknown))}. Run ./run_tests.sh"
            " --labels for the list."
        )

"""pytest setup for the whole repo (python3 -m pytest, or ./run_tests.sh).

- lib/ and party/ go on the path, as each sim puts them there itself.
- The test labels are the markers listed in pytest.ini. --strict-markers there makes a misspelt one
  on a test an error, and this file makes a misspelt one after -m an error too (pytest would just
  run nothing).
"""

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for folder in ("party", "lib"):
    if os.path.join(HERE, folder) not in sys.path:
        sys.path.insert(0, os.path.join(HERE, folder))
import pytest


def pytest_configure(config):
    known = {line.split(":")[0].split("(")[0].strip() for line in config.getini("markers")}
    words = set(re.findall(r"[\w-]+", config.option.markexpr or "")) - {"and", "or", "not"}
    unknown = words - known
    if unknown:
        raise pytest.UsageError(
            f"Unknown test label(s) in -m: {', '.join(sorted(unknown))}. Run ./run_tests.sh"
            " --labels for the list."
        )

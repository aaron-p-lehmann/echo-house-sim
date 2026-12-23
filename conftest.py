"""pytest setup for the whole repo (python3 -m pytest, or ./run_tests.sh).

- lib/ and party/ go on the path, as each sim puts them there itself.
- Every test label in lib/labels.py is registered as a marker, so a misspelt marker on a test is an error
  (--strict-markers in pytest.ini), and so is a misspelt one in -m."""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
for d in ("party", "lib"):
    if os.path.join(HERE, d) not in sys.path: sys.path.insert(0, os.path.join(HERE, d))
import pytest
import labels


def pytest_configure(config):
    for name, what in labels.described().items(): config.addinivalue_line("markers", f"{name}: {what}")
    words = set(re.findall(r"[\w-]+", config.option.markexpr or "")) - {"and", "or", "not"}
    unknown = words - set(labels.described())
    if unknown:
        raise pytest.UsageError(f"Unknown test label(s) in -m: {', '.join(sorted(unknown))}. Run ./run_tests.sh --labels for the list.")


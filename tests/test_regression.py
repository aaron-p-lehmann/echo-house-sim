"""Every scenario's results (60 seeds each) must match tests/golden.json.

A failure means fight behavior changed. If that was intended (a new rule), refresh the golden file:
    .venv/bin/python -m tests.update_golden
"""
import json

from tests.update_golden import GOLDEN, fingerprints


def test_all_scenarios_unchanged():
    expected = json.loads(GOLDEN.read_text())
    actual = fingerprints()
    changed = sorted(k for k in expected.keys() | actual.keys() if expected.get(k) != actual.get(k))
    assert changed == [], "results changed for: " + ", ".join(changed)

"""Every scenario's results (60 seeds each) must match tests/golden.json.

A failure means fight behavior changed. If that was intended (a new rule), refresh the golden file:
    ../.venv/bin/python -m tests.update_golden   (and tests.levels_golden for higher levels)
"""
import json

from tests.update_golden import GOLDEN, fingerprints

import labels  # noqa: E402  (../lib, put on the path by conftest)

pytestmark = labels.marks('golem', 'room-31', 'present')   # see ../../lib/labels.py


def test_all_scenarios_unchanged():
    expected = json.loads(GOLDEN.read_text())
    actual = fingerprints()
    changed = sorted(k for k in expected.keys() | actual.keys() if expected.get(k) != actual.get(k))
    assert changed == [], "results changed for: " + ", ".join(changed)


def test_higher_levels_unchanged():
    # subclasses, spell loadouts and the blood options (tests/levels_golden.py)
    from tests.levels_golden import GOLDEN as LG, fingerprints as level_prints
    expected = json.loads(LG.read_text())
    actual = level_prints()
    changed = sorted(k for k in expected.keys() | actual.keys() if expected.get(k) != actual.get(k))
    assert changed == [], "results changed for: " + ", ".join(changed) + " (refresh: python -m tests.levels_golden)"

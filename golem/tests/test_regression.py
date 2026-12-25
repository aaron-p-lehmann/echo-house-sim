"""Every scenario's results (60 seeds each) must match tests/golden.json.

A failure means fight behavior changed. If that was intended (a new rule), refresh the golden file:
    python3 -m golem.tests.update_golden   (and golem.tests.levels_golden for higher levels)
"""

import json

import pytest

import golem.tests.update_golden
import golem.tests.levels_golden

pytestmark = [pytest.mark.end_to_end, pytest.mark.golem, pytest.mark.room_31, pytest.mark.present]


def test_all_scenarios_unchanged() -> None:
    expected = json.loads(golem.tests.update_golden.GOLDEN.read_text())
    actual = golem.tests.update_golden.fingerprints()
    changed = sorted(
        key for key in expected.keys() | actual.keys() if expected.get(key) != actual.get(key)
    )
    assert changed == [], "results changed for: " + ", ".join(changed)


def test_higher_levels_unchanged() -> None:
    # subclasses, spell loadouts and the blood options (tests/levels_golden.py)
    expected = json.loads(golem.tests.levels_golden.GOLDEN.read_text())
    actual = golem.tests.levels_golden.fingerprints()
    changed = sorted(
        key for key in expected.keys() | actual.keys() if expected.get(key) != actual.get(key)
    )
    assert changed == [], (
        "results changed for: " + ", ".join(changed) + " (refresh: python -m tests.levels_golden)"
    )

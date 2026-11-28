"""Regression test: every scenario's results (60 seeds each) must match tests/golden.json.

A failure means the engine's behavior changed. If the change was intended (a new rule), refresh
the golden file with:  python3 -m tests.update_golden
"""
import json
import unittest

from tests.update_golden import fingerprints, GOLDEN


class Regression(unittest.TestCase):
    def test_all_scenarios_unchanged(self):
        expected = json.loads(GOLDEN.read_text())
        actual = fingerprints()
        changed = sorted(k for k in expected.keys() | actual.keys() if expected.get(k) != actual.get(k))
        self.assertEqual(changed, [], "results changed for: " + ", ".join(changed))


if __name__ == "__main__":
    unittest.main()

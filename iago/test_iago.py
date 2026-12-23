import unittest
import iago

class Smoke(unittest.TestCase):
    def test_batch_runs_and_repeats(self):
        a = iago.batch(n=50, seed=3); b = iago.batch(n=50, seed=3)
        self.assertEqual(a, b); self.assertEqual(a["fights"], 50)
    def test_log(self):
        r = iago.one_fight(seed=2); self.assertIn(r["result"], ("win", "loss", "timeout", "escaped")); self.assertTrue(r["log"])

    def test_versions_run(self):
        for v in iago.VERSIONS:
            r = iago.batch({"version": v, "hunt_casters": True}, n=30, seed=2); self.assertEqual(r["fights"], 30)
    def test_sheet_unchanged(self):   # the doc's stat block still behaves as before (Dec 22 numbers: 2.0 rounds, 4.0 HP over 2000)
        r = iago.batch(n=2000, seed=1); self.assertEqual(r["avg_rounds_to_win"], 2.0); self.assertEqual(r["avg_pc_hp_lost"], 4.0)

if __name__ == "__main__": unittest.main()

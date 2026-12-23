import unittest
import spirits

class Smoke(unittest.TestCase):
    def test_batch_runs_and_repeats(self):
        a = spirits.batch(n=50, seed=3); b = spirits.batch(n=50, seed=3)
        self.assertEqual(a, b); self.assertEqual(a["fights"], 50)
    def test_log(self):
        r = spirits.one_fight(seed=2); self.assertIn(r["result"], ("win", "loss", "timeout", "escaped")); self.assertTrue(r["log"])

if __name__ == "__main__": unittest.main()

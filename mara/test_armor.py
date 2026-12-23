import unittest
import armor

class Smoke(unittest.TestCase):
    def test_batch_runs_and_repeats(self):
        a = armor.batch(n=50, seed=3); self.assertEqual(a, armor.batch(n=50, seed=3))
    def test_freed_and_iago(self):
        self.assertEqual(armor.batch({"held": False, "iago": True}, n=20)["fights"], 20)

if __name__ == "__main__": unittest.main()

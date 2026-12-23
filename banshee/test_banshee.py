import unittest
import banshee

class Smoke(unittest.TestCase):
    def test_batch_runs_and_repeats(self):
        a = banshee.batch(n=50, seed=3); b = banshee.batch(n=50, seed=3)
        self.assertEqual(a, b); self.assertEqual(a["fights"], 50)
    def test_log(self):
        r = banshee.one_fight(seed=2); self.assertIn(r["result"], ("win", "loss", "timeout", "escaped")); self.assertTrue(r["log"])

class BelladonnaDrop(unittest.TestCase):
    STAIRS = {"place": "stairs", "belladonna": False, "pattern": True, "catch": True, "flier": "Nokka", "hover": True,
              "visage_start": True, "hp": 80, "scream_min_dice": 3, "descend": True, "last_flight": 2, "belladonna_drop": 1}
    def test_she_falls_and_the_fight_moves_to_the_base(self):
        log = "\n".join(banshee.one_fight(self.STAIRS, seed=3)["log"])
        self.assertIn("pulls out her belladonna", log); self.assertIn("reaches the base of the stairs", log)
    def test_drop_helps(self):
        off = {k: v for k, v in self.STAIRS.items() if k != "belladonna_drop"}
        self.assertGreater(banshee.batch(self.STAIRS, 300, 1)["win"], banshee.batch(off, 300, 1)["win"])

if __name__ == "__main__": unittest.main()

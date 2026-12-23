import unittest
import lineup

LABELS = ("lineup",)

class Smoke(unittest.TestCase):
    def test_runs_and_repeats(self):
        a = lineup.report("gallery, short rest, gremlins, ghouls", n=20, seed=3); b = lineup.report("gallery, short rest, gremlins, ghouls", n=20, seed=3)
        self.assertEqual(a, b); self.assertIn("Gallery", a)
    def test_every_fight_runs(self):
        for name in lineup.FIGHTS:
            if name != "golem": lineup.runs(name, n=2, seed=1)
    def test_log(self):
        self.assertIn("Round 1", lineup.one_log("scullery, long rest, iago", seed=2))
    def test_bad_name(self):
        with self.assertRaises(SystemExit): lineup.parse("gallery, nap")

if __name__ == "__main__": unittest.main()

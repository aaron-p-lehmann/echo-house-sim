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

class DropRulings(unittest.TestCase):
    """Joseph's Dec 23 ruling, checked one rule at a time on a fight that's set up but not run."""
    def fight(self, **over):
        cfg, t = banshee.setup({**BelladonnaDrop.STAIRS, **over})
        f = banshee.Hooked(*banshee.units(cfg), t, seed=5, log=True)
        by = {u.name: u for u in f.units}
        return f, by["Mara's Banshee"], by
    def test_belladonna_makes_her_solid_and_drops_her_to_the_base(self):
        f, b, by = self.fight()
        self.assertTrue(b.d["incorporeal"])
        f.drop(b, by["G'Norma"])
        self.assertFalse(b.d["incorporeal"]); self.assertFalse(b.d["resist_nonmagical"]); self.assertEqual(b.d["resist_words"], ())
        self.assertIn(list(b.pos), [list(c) for c in banshee.LANDING])   # the base of the stairs, still Room 30
        self.assertLess(b.hp, 80); self.assertGreaterEqual(b.hp, 80 - 12)  # the fall: 2d6
        self.assertEqual(b.d["speed_sq"], 0)                               # her legs are broken: she can't move
    def test_no_resistance_once_solid(self):
        f, b, by = self.fight(drop_fall="0")
        f.drop(b, by["G'Norma"]); hp = b.hp
        f.hurt(b, 10, "Thun's quarterstaff"); self.assertEqual(b.hp, hp - 10)
    def test_without_the_flower_she_still_resists(self):
        f, b, by = self.fight()
        f.hurt(b, 10, "Thun's quarterstaff"); self.assertEqual(b.hp, 75)
    def test_she_only_touches_whoever_is_beside_her(self):
        f, b, by = self.fight(drop_fall="0")
        f.drop(b, by["G'Norma"]); b.turns = 3; b.d["wailed"] = True; b.recharge = {}
        f.t = dict(f.t, scream=False)
        hp = {u.name: u.hp for u in f.units if u.pc}
        banshee.patterned(f, b)
        self.assertEqual(hp, {u.name: u.hp for u in f.units if u.pc})   # nobody beside her yet: no touch
        self.assertIsNone(b.target)
    def test_she_leaves_the_fallen_alone_and_touches_who_came_down(self):
        f, b, by = self.fight(drop_fall="0")
        f.drop(b, by["G'Norma"]); b.turns = 3; b.d["wailed"] = True; f.t = dict(f.t, scream=False)
        fell, came = by["Iver"], by["Thun"]
        spots = [c for c in [(b.pos[0] - 1, 3), (b.pos[0] + 1, 3)]]
        fell.pos, came.pos = spots; fell.d = dict(fell.d, fallen=True); came.d = dict(came.d, in_well=True)
        banshee.patterned(f, b); self.assertIs(b.target, came)
    def test_melee_jump_down_from_the_last_flight_unhurt(self):
        f, b, by = self.fight(drop_fall="0")
        f.drop(b, by["G'Norma"]); thun = by["Thun"]; hp = thun.hp
        thun.move = 0; thun.brain(f, thun)
        self.assertTrue(thun.d.get("in_well")); self.assertLessEqual(f.dist(thun, b), 1); self.assertEqual(thun.hp, hp)
    def test_ranged_stay_on_the_steps(self):
        f, b, by = self.fight(drop_fall="0")
        f.drop(b, by["G'Norma"]); iver = by["Iver"]; at = iver.pos
        iver.brain(f, iver); self.assertEqual(iver.pos, at)
    def test_gnorma_pulls_it_on_her_turn_in_the_set_round(self):
        f, b, by = self.fight(belladonna_drop=2)
        f.round = 1; f.turn(by["G'Norma"]); self.assertTrue(b.d["incorporeal"])
        f.round = 2; f.turn(by["G'Norma"]); self.assertTrue(b.d.get("solid"))

if __name__ == "__main__": unittest.main()

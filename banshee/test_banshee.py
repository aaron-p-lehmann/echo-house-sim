"""python3 -m unittest test_banshee  (Joseph's rulings for the banshee on the face-stairs, Room 30, as lineup.py runs it)"""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import banshee, haunts, lineup

STAIRS = lineup.BANSHEE_STAIRS   # the tuned stairs fight (Dec 22)

def fight(over=None, seed=1):
    cfg, t = banshee.setup({**STAIRS, **(over or {})}); us, g = banshee.units(cfg)
    f = banshee.Hooked(us, g, t, seed=seed, log=True); f.order = list(us); f.round = 3
    by = {u.name: u for u in us}; return f, by, by["Mara's Banshee"]

def logs(over=None, seeds=range(1, 41)):
    return [banshee.one_fight({**STAIRS, **(over or {})}, seed=s)["log"] for s in seeds]

class Smoke(unittest.TestCase):
    def test_batch_runs_and_repeats(self):
        a = banshee.batch(n=50, seed=3); b = banshee.batch(n=50, seed=3)
        self.assertEqual(a, b); self.assertEqual(a["fights"], 50)
    def test_log(self):
        r = banshee.one_fight(seed=2); self.assertIn(r["result"], ("win", "loss", "timeout", "escaped")); self.assertTrue(r["log"])
    def test_stairs_fight_runs(self):
        r = banshee.one_fight(STAIRS, seed=2); self.assertEqual(r["log"][0], "On the face-stairs")

class Waits(unittest.TestCase):   # Joseph, Dec 23: she waits until the characters are all on the stairs
    def test_everyone_is_on_the_stairs_when_it_starts(self):
        f, by, b = fight()
        steps = sorted(u.pos[0] for u in f.units if u.pc and u.name != STAIRS["flier"])
        self.assertEqual(steps, [1, 2, 3, 4])   # single file on the steps, nobody still up top
        self.assertTrue(all(u.pos[1] == 0 for u in f.units if u.pc and u.name != STAIRS["flier"]))
        self.assertTrue(by[STAIRS["flier"]].d["flying"])   # Nokka, down in the well with them
    def test_whoever_comes_down_in_a_lineup(self):   # after earlier fights, only those still standing come down
        cfg, t = banshee.setup({**STAIRS, "party": ["Thun", "G'Norma", "Iver"], "file": ["Thun", "G'Norma", "Iver"]})
        us, g = banshee.units(cfg)
        self.assertEqual(sorted(u.pos for u in us if u.pc), [(1, 0), (2, 0), (3, 0)])
    def test_she_first_acts_in_round_1_with_all_of_them_there(self):
        for log in logs(seeds=range(1, 11)):
            first = next(i for i, l in enumerate(log) if "Mara's Banshee" in l)
            self.assertGreater(first, log.index("-- Round 1"))

class Numbers(unittest.TestCase):   # NPCs & Entities, Mara's banshee (Joseph, Dec 21 and 22)
    def test_80_hp(self):
        self.assertEqual((fight()[2].hp, fight()[2].max), (80, 80))
    def test_wail_is_once_a_day(self):
        self.assertFalse(STAIRS.get("wail_recharge", banshee.SCENE["wail_recharge"]))
        for log in logs(): self.assertLessEqual(sum("she WAILS" in l for l in log), 1)
        f, by, b = fight(); b.turns = 3; b.d["wailed"] = True; f.t["wail_at"] = 1; banshee.patterned(f, b)
        self.assertFalse(any("WAILS" in l for l in f.lines))   # with everyone in earshot, she still doesn't wail again

class Scream(unittest.TestCase):   # Joseph, Dec 21 and 22: recharge 6, held until it would roll 3d10
    def setUp(self):
        self.f, self.by, self.b = fight(); self.hearing = [x for x in self.f.units if x.pc]
    def test_held_until_she_has_lost_60(self):
        self.b.hp = 21; self.assertFalse(haunts.agonized_scream(self.f, self.b, self.hearing))
        self.b.hp = 20; self.assertTrue(haunts.agonized_scream(self.f, self.b, self.hearing))
        self.assertTrue(any("AGONIZED SCREAM (3d10)" in l for l in self.f.lines))
    def test_never_more_than_3d10_in_this_fight(self):   # at 80 HP she's gone before she has lost 80
        for log in logs():
            self.assertTrue(all(l.strip() == "AGONIZED SCREAM (3d10)" for l in log if "AGONIZED SCREAM" in l))
    def test_recharges_on_a_6(self):
        back = 0
        for _ in range(3000):
            self.b.d["scream_ready"] = False; haunts.agonized_scream(self.f, self.b, []); back += self.b.d["scream_ready"]
        self.assertAlmostEqual(back / 3000, 1 / 6, delta=0.03)

class Wax(unittest.TestCase):   # Joseph, Dec 22: wax in the ears gives advantage on the save, not immunity
    def setUp(self):
        self.f, self.by, self.b = fight({"muffled": ["Thun"]}); self.calls = []
        self.f.save = lambda t, ab, dc, adv=0: self.calls.append((t.name, ab, adv)) or True
    def test_on_the_wail(self):
        hp = self.by["Thun"].hp; self.f.t["wail_at"] = 1; haunts.banshee(self.f, self.b)
        self.assertIn(("Thun", "con", 1), self.calls); self.assertIn(("Blaze", "con", 0), self.calls)
        self.assertLess(self.by["Thun"].hp, hp)   # still 3d6 on a save
    def test_on_the_scream(self):
        self.b.hp = 20; haunts.agonized_scream(self.f, self.b, [x for x in self.f.units if x.pc])
        self.assertIn(("Thun", "wis", 1), self.calls); self.assertIn(("Blaze", "wis", 0), self.calls)

class Fallen(unittest.TestCase):   # Joseph, Dec 22
    def setUp(self):
        self.f, self.by, self.b = fight(); self.b.turns = 2; self.b.d.update(wailed=True, scream_ready=False)
        self.f.d20 = lambda adv=0: 1   # every touch misses
    def drop(self, *names):
        for n in names: u = self.by[n]; u.d = dict(u.d, fallen=True); u.pos = (0, 3)
    def test_she_leaves_the_fallen_alone(self):
        self.drop("Blaze", "G'Norma", "Nokka", "Iver"); banshee.patterned(self.f, self.b)
        self.assertIs(self.b.target, self.by["Thun"])   # the one still on the steps, though she'd rather hit a ranged one
    def test_unless_told_to_chase_them(self):
        self.f.t["chase_fallen"] = True; self.drop("Blaze", "G'Norma", "Nokka", "Iver"); banshee.patterned(self.f, self.b)
        self.assertIsNot(self.b.target, self.by["Thun"])
    def test_a_fall_from_the_last_flight_does_no_damage(self):
        for x, hurt in ((1, False), (2, False), (3, True)):
            f, by, _ = fight({"catch": False}); u = next(u for u in f.units if u.pc and u.pos == (x, 0)); hp = u.hp
            f.fall(u, "the quake")
            self.assertTrue(u.d["fallen"]); self.assertEqual(u.hp < hp, hurt, f"from step {x}")
    def test_a_healer_on_the_last_flight_jumps_down_unhurt(self):
        f, by, _ = fight(); thun = by["Thun"]; blaze = by["Blaze"]   # Thun leads, Blaze is second, on the last flight
        thun.hp = 0; thun.d = dict(thun.d, fallen=True); thun.pos = (0, 3); hp = blaze.hp
        blaze.brain(f, blaze)
        self.assertTrue(any("Blaze jumps off the last flight" in l for l in f.lines))
        self.assertEqual(blaze.hp, hp); self.assertTrue(blaze.d["in_well"]); self.assertGreater(thun.hp, 0)   # and heals him

class Standard(unittest.TestCase):   # Joseph, Dec 22 pick: about 61% wins in about 6 rounds
    def test_close_to_the_standard(self):
        r = banshee.batch(STAIRS, n=1000, seed=11)
        self.assertTrue(540 <= r["win"] <= 680, r["win"]); self.assertTrue(5 <= r["avg_rounds_to_win"] <= 7)

if __name__ == "__main__": unittest.main()

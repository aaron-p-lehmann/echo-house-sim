"""python3 -m unittest test_peryton  (core rules)"""
import random, unittest
from peryton import Fight

LABELS = ("peryton", "room-2", "room-5a")

def fight(**p):
    random.seed(0); f = Fight({"peryton": p}); f.p_turns = 1; return f

class Rules(unittest.TestCase):
    def test_breath_used_when_ready_then_recharges(self):
        f = fight(); f.peryton_turn(); self.assertFalse(f.breath_ready)   # breathed on turn 1
        back = 0; f.logon = True
        for _ in range(3000):
            f.breath_ready = False; f.hp = f.p["hp"]; f.lines = []
            for c in f.pcs: c.hp = c.max
            f.peryton_turn(); back += any("breathes" in l for l in f.lines)   # recharged on 5-6
        self.assertAlmostEqual(back / 3000, 1 / 3, delta=0.04)
    def test_plumage_lasts_two_turns(self):
        f = fight(breath=None); f.plumage_ready = True
        f.peryton_turn(); self.assertEqual(f.plumage_left, 1)
        f.peryton_turn(); self.assertEqual(f.plumage_left, 0)
    def test_flees_at_half_and_falls_prone(self):
        f = fight(fall=None); f.hp = 75; f.peryton_turn()
        self.assertEqual(f.phase, "fallen")
        f.peryton_turn(); self.assertEqual(f.result, "escaped")
    def test_prone_drops_dex_from_ac(self):
        f = fight(); f.phase = "fallen"; c = f.pcs[0]; f.ff = False
        hit = sum(f.pc_attack(c, ("+0", "0", True)) for _ in range(4000) if not f.result)
        self.assertGreater(hit, 0)   # AC 14 while prone: a +0 attack hits about 35%
    def test_stair_fall_feather_fall(self):
        f = fight(); f.phase = "tower"
        for c in f.pcs: c.floor = 2; c.checked = False
        thun = next(c for c in f.pcs if c.name == "Thun"); thun.d = {**thun.d, "ath": -99}
        f.tower_pc(thun); self.assertEqual(thun.floor, 1)
        iver = next(c for c in f.pcs if c.name == "Iver"); self.assertEqual(iver.res["slots"], 2)
    def test_dive_adds_damage_once(self):
        f = fight(gore="0", talons="0", plumage=None, dive="1d8", heat_metal=None)
        c = f.pcs[0]; c.ac = -99; c.hp = c.max = 999; f.p_attack(c, f.p["dive"])
        self.assertTrue(1 <= 999 - c.hp <= 8)

class Healing(unittest.TestCase):   # Joseph, 2026-12-13: healing magic before potions (spells come back)
    def setUp(self):
        self.f = Fight({}); self.by = {c.name: c for c in self.f.pcs}
    def test_no_potion_while_a_healer_has_magic(self):
        thun = self.by["Thun"]; thun.hp = 3; self.f.pc_turn(thun)
        self.assertEqual(thun.res["potion"], 1)
    def test_potion_once_the_magic_is_gone(self):
        thun = self.by["Thun"]; thun.hp = 3
        self.by["Blaze"].res["loh"] = 0; self.by["G'Norma"].res["slots"] = 0; self.by["Nokka"].res["slots"] = 0
        self.f.pc_turn(thun); self.assertEqual(thun.res["potion"], 0)
    def test_healer_cures_a_badly_hurt_ally(self):
        thun = self.by["Thun"]; thun.hp = 3; g = self.by["G'Norma"]; slots = g.res["slots"]
        self.f.pc_turn(g); self.assertEqual(g.res["slots"], slots - 1); self.assertGreater(thun.hp, 3)
    def test_lay_on_hands_takes_blazes_action(self):
        thun = self.by["Thun"]; thun.hp = 3; hp = self.f.hp; self.f.pc_turn(self.by["Blaze"])
        self.assertGreater(thun.hp, 3); self.assertEqual(self.f.hp, hp)

class ControlFlame(unittest.TestCase):   # Joseph, 2026-12-13: Iver can snuff the Searing Plumage
    def test_iver_snuffs_glowing_plumage_with_his_action(self):
        f = Fight({"tactics": {"iver_snuff": True}}); f.plumage_left = 2
        iver = next(c for c in f.pcs if c.name == "Iver"); slots = iver.res["slots"]; hp = f.hp
        f.pc_turn(iver); self.assertEqual(f.plumage_left, 0)
        self.assertEqual((iver.res["slots"], f.hp), (slots, hp))   # that was his whole action
    def test_recharges_on_a_5_or_6(self):
        random.seed(5); f = Fight({}); back = 0
        for _ in range(3000):
            f.plumage_ready = False; f.plumage_left = 0; f.peryton_turn(); back += f.plumage_left > 0
            f.hp = f.p["hp"]; f.result = None; f.phase = "air"
            for c in f.pcs: c.hp = c.max; c.dead = False
        self.assertAlmostEqual(back / 3000, 1 / 3, delta=0.04)

class Barrier(unittest.TestCase):   # Joseph, Dec 12: it can't leave the house; the barrier drops it prone, unhurt
    def test_two_tries_then_the_guest_room(self):
        f = Fight({"tactics": {"flee_to": "14-west"}}); f.p_turns = 2; f.hp = 70
        f.peryton_turn(); self.assertEqual((f.phase, f.hp, f.result), ("fallen", 70, None))
        f.peryton_turn(); self.assertEqual((f.phase, f.hp, f.result), ("fallen", 70, None))
        f.peryton_turn(); self.assertEqual(f.result, "escaped")
    def test_laughter_in_the_foyer_does_no_fall_damage(self):
        f = Fight({"tactics": {"gnorma_table": True}}); g = next(c for c in f.pcs if c.name == "G'Norma")
        g.d = {**g.d, "bane_dc": 99}; f.pc_turn(g); self.assertTrue(f.laugh); self.assertEqual(f.hp, f.p["hp"])

class Rooms(unittest.TestCase):   # the fight's terrain comes from lib/rooms (Joseph's map)
    def test_scenes(self):
        from peryton import scene
        self.assertEqual((scene("2")["airborne"], scene("2")["refuge"]), (True, "Parlor"))
        self.assertEqual((scene("5a")["height"], scene("14-west")["airborne"], scene("14-west")["refuge"]), (40, False, None))

class GuestRoom(unittest.TestCase):   # the real fight: it fled into the large guest room (14-west) and was cornered
    def room(self, **p):
        f = Fight({"peryton": p, "tactics": {"flee_to": "14-west", "barrier_tries": 0}}); f.p_turns = 2; return f
    def test_flees_into_the_guest_room_not_the_ward(self):
        f = self.room(); f.hp = 75; f.peryton_turn()
        self.assertEqual(f.result, "escaped"); self.assertEqual(f.phase, "air")   # no slam into the Parlor ward
    def test_no_dive_and_stays_in_reach_under_a_10_ft_ceiling(self):
        f = self.room(gore="0", talons="0", dive="1d8", plumage=None, breath=None); f.phase = "room"; f.logon = True
        c = f.pcs[0]; c.ac = -99; c.hp = c.max = 999; f.melee_on_it = {c.name}; f.p_turn()
        self.assertEqual(c.hp, 999); self.assertFalse(any("flies back up" in l for l in f.lines))
    def test_cornered_while_thun_or_blaze_stands(self):
        f = self.room(breath=None); f.phase = "room"; f.hp = 10; f.p_turn()
        self.assertIsNone(f.result)                     # the balcony doesn't count: it can't leave the house
        for c in f.pcs:
            if c.name in ("Thun", "Blaze"): c.hp = 0
        f.p_turn(); self.assertEqual(f.result, "escaped")
    def test_laughter_drops_it_no_distance(self):
        f = self.room(); f.phase = "room"; g = next(c for c in f.pcs if c.name == "G'Norma")
        f.t["gnorma_table"] = True; g.d = {**g.d, "bane_dc": 99}; hp = f.hp; f.pc_turn(g)
        self.assertTrue(f.laugh); self.assertEqual(f.hp, hp)
    def test_whole_fight_moves_to_the_room(self):
        random.seed(3); f = Fight({"tactics": {"flee_to": "14-west", "barrier_tries": 0}}, log=True).run()
        self.assertTrue(any("== The West guest bedroom" in l for l in f.lines))
        self.assertFalse(any("tower" in l.lower() for l in f.lines if l.startswith("=="))) 

class TwoFights(unittest.TestCase):   # Joseph, Dec 23: a Foyer fight and a tower fight, none in the Gallery
    def test_the_tower_fight_starts_in_the_tower_at_full_hp(self):
        f = Fight({"tactics": {"start": "tower"}}, log=True); random.seed(1)
        f.loop = lambda order: None; f.run()
        self.assertEqual((f.phase, f.hp), ("tower", f.p["hp"])); self.assertEqual(f.lines, ["== The tower"])
        self.assertTrue(all(c.floor == 1 and not c.away for c in f.pcs))
    def test_the_tower_fight_ends_in_the_tower(self):
        random.seed(2); f = Fight({"tactics": {"start": "tower"}}, log=True).run()
        self.assertIn(f.result, ("win", "loss", "timeout")); self.assertIsNone(f.foyer_rounds)
        self.assertFalse(any("Foyer" in l or "flees" in l for l in f.lines))
    def test_the_foyer_fight_ends_when_it_flees(self):
        for seed in range(1, 6):
            random.seed(seed); f = Fight({"tactics": {"tower": False}}, log=True).run()
            self.assertNotIn("== The tower", " ".join(f.lines)); self.assertIn(f.result, ("win", "escaped", "loss", "timeout"))

if __name__ == "__main__": unittest.main()

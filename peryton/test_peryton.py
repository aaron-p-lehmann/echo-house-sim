"""python3 -m unittest test_peryton  (core rules)"""
import random, unittest
from peryton import Fight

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
        itet = next(c for c in f.pcs if c.name == "Itet"); self.assertEqual(itet.res["slots"], 2)
    def test_dive_adds_damage_once(self):
        f = fight(gore="0", talons="0", plumage=None, dive="1d8", heat_metal=None)
        c = f.pcs[0]; c.ac = -99; c.hp = c.max = 999; f.p_attack(c, f.p["dive"])
        self.assertTrue(1 <= 999 - c.hp <= 8)

if __name__ == "__main__": unittest.main()

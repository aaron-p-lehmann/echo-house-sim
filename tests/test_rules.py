"""Unit tests for key rules (RULES.md). Run: python3 -m unittest discover tests"""
import unittest

from golem_sim.settings import ZONES, route
from tests.helpers import make_fight, pc

Z = ZONES.index


class Climbing(unittest.TestCase):
    def test_route_branches_at_the_shoulders(self):
        self.assertEqual([ZONES[z] for z in route(None, Z("Head"))], ["Legs", "Torso", "Shoulders", "Head"])
        self.assertEqual([ZONES[z] for z in route(Z("Palm"), Z("Head"))], ["Shoulders", "Head"])

    def test_catching_a_lower_zone(self):
        f = make_fight(dice=[20])                     # Dex save to catch: natural 20
        thun = pc(f, "Thun"); thun.zone = Z("Head")
        f.fall(thun, "test")
        self.assertEqual(ZONES[thun.zone], "Shoulders")   # highest catch from the head
        self.assertEqual(thun.hp, thun.max_hp)

    def test_no_catch_from_the_legs(self):
        f = make_fight(dice=[4])                      # 1d6 fall damage from 10 ft
        thun = pc(f, "Thun"); thun.zone = Z("Legs")
        f.fall(thun, "test")
        self.assertIsNone(thun.zone)
        self.assertTrue(thun.prone)
        self.assertEqual(thun.hp, thun.max_hp - 4)

    def test_nokka_flutters_down(self):
        f = make_fight()
        nokka = pc(f, "Nokka"); nokka.zone = Z("Shoulders")
        f.fall(nokka, "test")
        self.assertIsNone(nokka.zone)
        self.assertEqual(nokka.hp, nokka.max_hp)


class Palm(unittest.TestCase):
    def test_climber_on_the_palm_is_thrown(self):
        # first smash: no separate crush, 2d6 throw, DC 13 Dex for half
        f = make_fight(strategies={"Thun": {"role": "climb"}}, dice=[6, 6, 1])   # throw 2d6 = 12, Dex save 1
        thun = pc(f, "Thun"); thun.zone = Z("Palm")
        f.round = 1                                   # odd round: no shake-off in the package
        f.golem_turn()
        self.assertIsNone(thun.zone)
        self.assertTrue(thun.prone)
        self.assertEqual(thun.hp, thun.max_hp - 12)

    def test_swat_jumper_is_not_thrown(self):
        f = make_fight(strategies={"Thun": {"role": "climb"}})
        thun = pc(f, "Thun"); thun.zone = Z("Palm"); thun.on_hand = True
        f.round = 1
        f.golem_turn()
        self.assertEqual(ZONES[thun.zone], "Palm")


class Swat(unittest.TestCase):
    def test_reach(self):
        f = make_fight(rules={"seals": ["palm", "shoulder", "back"]}, strategies={"Thun": {"role": "climb"}})
        thun = pc(f, "Thun")
        thun.zone = Z("Shoulders")                    # working the shoulder seal: out of reach
        self.assertFalse(f.swattable(thun))
        f.seals["shoulder"] = 0
        f.seals["back"] = 0                           # shoulder broken: just passing through
        self.assertTrue(f.swattable(thun))
        thun.on_hand = True
        self.assertFalse(f.swattable(thun))


class Stagger(unittest.TestCase):
    def test_twelve_to_the_body_staggers(self):
        f = make_fight()
        blaze = pc(f, "Blaze")
        f.damage_target(blaze, "body", 11)
        self.assertFalse(f.sweep_block)
        f.damage_target(blaze, "body", 1)
        self.assertTrue(f.sweep_block and f.skip_shake)
        self.assertEqual(f.result["staggers"], 1)

    def test_staggered_seals_take_double(self):
        f = make_fight()
        f.sweep_block = True
        thun = pc(f, "Thun"); thun.zone = Z("Palm")
        f.damage_target(thun, "palm", 5)
        self.assertEqual(f.seals["palm"], 18 - 10)


class GroundDamage(unittest.TestCase):
    def test_half_damage_to_high_targets_from_the_ground(self):
        f = make_fight()
        nokka = pc(f, "Nokka")
        f.damage_target(nokka, "forehead", 10)
        self.assertEqual(f.seals["forehead"], 18 - 5)

    def test_back_seal_hidden_from_cover(self):
        f = make_fight(rules={"seals": ["back"]}, strategies={"Nokka": {"position": "covered"}})
        self.assertEqual(f.pick_target(pc(f, "Nokka")), "body")


class Death(unittest.TestCase):
    def test_hit_while_down_is_a_failed_save(self):
        f = make_fight()
        g = pc(f, "G'Norma"); g.hp = 0
        for _ in range(3):
            f.hurt(g, 3, "sweep")
        self.assertTrue(g.dead)


class BoomingBlade(unittest.TestCase):
    def test_sword_swing_sets_off_the_crystal(self):
        f = make_fight(dice=[5])                      # 1d8 thunder
        thun = pc(f, "Thun"); thun.bb_mark = "crystal"; thun.zone = Z("Blade")   # a climber: full damage
        f.seals = {"palm": 0, "forehead": 0}
        f.booming("crystal")
        self.assertEqual(f.crystal, 25 - 5)
        self.assertIsNone(thun.bb_mark)


class Blood(unittest.TestCase):
    def test_draw_heals_crystal_at_most_half(self):
        f = make_fight(stage="first_smash_blood")
        blood = f.mutations[0]
        f.seals = {"palm": 0, "forehead": 0}
        f.crystal = 5
        blood.heal(40)
        self.assertEqual(f.crystal, 5 + 12)           # half of 25, rounded down

    def test_web_restrains_and_gives_disadvantage(self):
        f = make_fight(stage="first_smash_blood", dice=[1])   # Dex save natural 1
        blood = f.mutations[0]
        blood.blood_up = True
        blaze = pc(f, "Blaze")
        blood.pc_turn_start(blaze)
        self.assertTrue(blaze.restrained)


if __name__ == "__main__":
    unittest.main()

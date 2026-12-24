"""python3 -m pytest test_peryton.py  (core rules)"""

import pytest
import random
from peryton import Fight

pytestmark = [pytest.mark.peryton, pytest.mark.room_2, pytest.mark.room_5a, pytest.mark.present]


def fight(**p):
    random.seed(0)
    f = Fight({"peryton": p})
    f.p_turns = 1
    return f


class TestRules:
    """The peryton's core rules: its breath, its plumage, fleeing at half HP, falling prone and
    diving."""
    def test_breath_used_when_ready_then_recharges(self):
        """The peryton breathes on its first turn while the breath is ready, then it recharges on a
        5 or 6."""
        f = fight()
        f.peryton_turn()
        assert not f.breath_ready  # breathed on turn 1
        back = 0
        f.logon = True
        for _ in range(3000):
            f.breath_ready = False
            f.hp = f.p["hp"]
            f.lines = []
            for c in f.pcs:
                c.hp = c.max
            f.peryton_turn()
            back += any("breathes" in line for line in f.lines)  # recharged on 5-6
        assert abs(back / 3000 - 1 / 3) <= 0.04

    def test_plumage_lasts_two_turns(self):
        f = fight(breath=None)
        f.plumage_ready = True
        f.peryton_turn()
        assert f.plumage_left == 1
        f.peryton_turn()
        assert f.plumage_left == 0

    def test_at_half_hp_it_flees_hits_the_parlor_ward_and_falls_prone_then_escapes(self):
        f = fight(fall=None)
        f.hp = 75
        f.peryton_turn()
        assert f.phase == "fallen"
        f.peryton_turn()
        assert f.result == "escaped"

    def test_prone_drops_dex_from_ac(self):
        f = fight()
        f.phase = "fallen"
        c = f.pcs[0]
        f.ff = False
        hit = sum(f.pc_attack(c, ("+0", "0", True)) for _ in range(4000) if not f.result)
        assert hit > 0  # AC 14 while prone: a +0 attack hits about 35%

    def test_stair_fall_feather_fall(self):
        """A character pushed off the tower stairs drops back to the first floor, and Iver spends a
        slot on Feather Fall."""
        f = fight()
        f.phase = "tower"
        for c in f.pcs:
            c.floor = 2
            c.checked = False
        thun = next(c for c in f.pcs if c.name == "Thun")
        thun.d = {**thun.d, "ath": -99}
        f.tower_pc(thun)
        assert thun.floor == 1
        iver = next(c for c in f.pcs if c.name == "Iver")
        assert iver.res["slots"] == 2

    def test_dive_adds_damage_once(self):
        f = fight(gore="0", talons="0", plumage=None, dive="1d8", heat_metal=None)
        c = f.pcs[0]
        c.ac = -99
        c.hp = c.max = 999
        f.p_attack(c, f.p["dive"])
        assert 1 <= 999 - c.hp <= 8


class TestHealing:  # Joseph, 2026-12-13: healing magic before potions (spells come back)
    """Healing magic comes before potions."""
    def setup_method(self):
        self.f = Fight({})
        self.by = {c.name: c for c in self.f.pcs}

    def test_no_potion_while_a_healer_has_magic(self):
        thun = self.by["Thun"]
        thun.hp = 3
        self.f.pc_turn(thun)
        assert thun.res["potion"] == 1

    def test_potion_once_the_magic_is_gone(self):
        thun = self.by["Thun"]
        thun.hp = 3
        self.by["Blaze"].res["loh"] = 0
        self.by["G'Norma"].res["slots"] = 0
        self.by["Nokka"].res["slots"] = 0
        self.f.pc_turn(thun)
        assert thun.res["potion"] == 0

    def test_healer_cures_a_badly_hurt_ally(self):
        thun = self.by["Thun"]
        thun.hp = 3
        g = self.by["G'Norma"]
        slots = g.res["slots"]
        self.f.pc_turn(g)
        assert g.res["slots"] == slots - 1
        assert thun.hp > 3

    def test_lay_on_hands_takes_blazes_action(self):
        thun = self.by["Thun"]
        thun.hp = 3
        hp = self.f.hp
        self.f.pc_turn(self.by["Blaze"])
        assert thun.hp > 3
        assert self.f.hp == hp


class TestControlFlame:  # Joseph, 2026-12-13: Iver can snuff the Searing Plumage
    """Iver's Control Flame snuffing the Searing Plumage, and how the plumage recharges."""
    def test_iver_snuffs_glowing_plumage_with_his_action(self):
        f = Fight({"tactics": {"iver_snuff": True}})
        f.plumage_left = 2
        iver = next(c for c in f.pcs if c.name == "Iver")
        slots = iver.res["slots"]
        hp = f.hp
        f.pc_turn(iver)
        assert f.plumage_left == 0
        assert (iver.res["slots"], f.hp) == (slots, hp)  # that was his whole action

    def test_recharges_on_a_5_or_6(self):
        """The Searing Plumage recharges on a 5 or 6."""
        random.seed(5)
        f = Fight({})
        back = 0
        for _ in range(3000):
            f.plumage_ready = False
            f.plumage_left = 0
            f.peryton_turn()
            back += f.plumage_left > 0
            f.hp = f.p["hp"]
            f.result = None
            f.phase = "air"
            for c in f.pcs:
                c.hp = c.max
                c.dead = False
        assert abs(back / 3000 - 1 / 3) <= 0.04


class TestBarrier:  # Joseph, Dec 12: it can't leave the house; the barrier drops it prone, unhurt
    """The barrier that keeps the peryton in the house: it drops the peryton prone, unhurt."""
    def test_two_tries_then_the_guest_room(self):
        f = Fight({"tactics": {"flee_to": "14-west"}})
        f.p_turns = 2
        f.hp = 70
        f.peryton_turn()
        assert (f.phase, f.hp, f.result) == ("fallen", 70, None)
        f.peryton_turn()
        assert (f.phase, f.hp, f.result) == ("fallen", 70, None)
        f.peryton_turn()
        assert f.result == "escaped"

    def test_laughter_in_the_foyer_does_no_fall_damage(self):
        f = Fight({"tactics": {"gnorma_table": True}})
        g = next(c for c in f.pcs if c.name == "G'Norma")
        g.d = {**g.d, "bane_dc": 99}
        f.pc_turn(g)
        assert f.laugh
        assert f.hp == f.p["hp"]


class TestRooms:  # the fight's terrain comes from lib/rooms (Joseph's map)
    def test_scenes(self):
        from peryton import scene

        assert (scene("2")["airborne"], scene("2")["refuge"]) == (True, "Parlor")
        assert (
            (scene("5a")["height"], scene("14-west")["airborne"], scene("14-west")["refuge"])
            == (40, False, None)
        )


# the real fight: it fled into the large guest room (14-west) and was cornered
class TestGuestRoom:
    """The real fight: the peryton flees into the large guest room (14-west) and is cornered."""
    def room(self, **p):
        f = Fight({"peryton": p, "tactics": {"flee_to": "14-west", "barrier_tries": 0}})
        f.p_turns = 2
        return f

    def test_flees_into_the_guest_room_not_the_ward(self):
        f = self.room()
        f.hp = 75
        f.peryton_turn()
        assert f.result == "escaped"
        assert f.phase == "air"  # no slam into the Parlor ward

    def test_no_dive_and_stays_in_reach_under_a_10_ft_ceiling(self):
        """Under the guest room's 10 ft ceiling, the peryton doesn't dive and doesn't fly back up
        out of reach."""
        f = self.room(gore="0", talons="0", dive="1d8", plumage=None, breath=None)
        f.phase = "room"
        f.logon = True
        c = f.pcs[0]
        c.ac = -99
        c.hp = c.max = 999
        f.melee_on_it = {c.name}
        f.p_turn()
        assert c.hp == 999
        assert not any("flies back up" in line for line in f.lines)

    def test_cornered_while_thun_or_blaze_stands(self):
        """In the guest room the peryton stays cornered while Thun or Blaze stands, and escapes once
        both are down."""
        f = self.room(breath=None)
        f.phase = "room"
        f.hp = 10
        f.p_turn()
        # the balcony doesn't count: it can't leave the house
        assert f.result is None
        for c in f.pcs:
            if c.name in ("Thun", "Blaze"):
                c.hp = 0
        f.p_turn()
        assert f.result == "escaped"

    def test_laughter_drops_it_no_distance(self):
        f = self.room()
        f.phase = "room"
        g = next(c for c in f.pcs if c.name == "G'Norma")
        f.t["gnorma_table"] = True
        g.d = {**g.d, "bane_dc": 99}
        hp = f.hp
        f.pc_turn(g)
        assert f.laugh
        assert f.hp == hp

    def test_whole_fight_moves_to_the_room(self):
        random.seed(3)
        f = Fight({"tactics": {"flee_to": "14-west", "barrier_tries": 0}}, log=True).run()
        assert any("== The West guest bedroom" in line for line in f.lines)
        assert not any("tower" in line.lower() for line in f.lines if line.startswith("=="))


class TestTwoFights:  # Joseph, Dec 23: a Foyer fight and a tower fight, none in the Gallery
    """The Foyer fight and the tower fight, each run on its own."""
    def test_the_tower_fight_starts_in_the_tower_at_full_hp(self):
        f = Fight({"tactics": {"start": "tower"}}, log=True)
        random.seed(1)
        f.loop = lambda order: None
        f.run()
        assert (f.phase, f.hp) == ("tower", f.p["hp"])
        assert f.lines == ["== The tower"]
        assert all(c.floor == 1 and not c.away for c in f.pcs)

    def test_the_tower_fight_ends_in_the_tower(self):
        random.seed(2)
        f = Fight({"tactics": {"start": "tower"}}, log=True).run()
        assert f.result in ("win", "loss", "timeout")
        assert f.foyer_rounds is None
        assert not any("Foyer" in line or "flees" in line for line in f.lines)

    def test_the_foyer_fight_ends_when_it_flees(self):
        for seed in range(1, 6):
            random.seed(seed)
            f = Fight({"tactics": {"tower": False}}, log=True).run()
            assert "== The tower" not in " ".join(f.lines)
            assert f.result in ("win", "escaped", "loss", "timeout")

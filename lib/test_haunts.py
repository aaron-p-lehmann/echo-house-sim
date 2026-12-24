"""python3 -m pytest lib/test_haunts.py   (what lib/haunts.py adds to the engine, one rule at a
                                          time, with the dice fixed)"""

import pytest
import engine
import haunts
from testkit import foe, hero, room, d20s, damage

pytestmark = [pytest.mark.haunts, pytest.mark.engine]


def fight(*units, cls=haunts.HauntFight, **tactics):
    return cls(list(units), room(), tactics, seed=1, log=True)


class TestResistance:
    """Monster resistance and immunity to damage, by kind or by name."""
    def setup_method(self):
        self.ghost = foe(
            "Ghost",
            resist_nonmagical=True,
            resist_words=("Booming Blade",),
            immune_words=("Vicious Mockery",),
        )
        self.f = fight(hero(), self.ghost)

    def test_nonmagical_damage_is_halved_rounding_down(self):
        self.f.hurt(self.ghost, 9, "Thun's quarterstaff")
        assert self.ghost.hp == 26

    def test_magic_goes_through(self):
        self.f.hurt(self.ghost, 9, "Magic Missile", magic=True)
        assert self.ghost.hp == 21

    def test_named_damage_it_resists_is_halved_even_when_magical(self):
        self.ghost.d["resist_nonmagical"] = False
        self.f.hurt(self.ghost, 9, "Booming Blade", magic=True)
        assert self.ghost.hp == 26

    def test_immunity_by_name(self):
        self.f.hurt(self.ghost, 9, "Vicious Mockery", magic=True)
        assert self.ghost.hp == 30

    def test_characters_dont_get_monster_resistances(self):
        thun = self.f.units[0]
        thun.d = dict(thun.d, resist_nonmagical=True)
        self.f.hurt(thun, 4, "a claw")
        assert thun.hp == thun.max - 4


class TestParts:
    """A monster whose life is in its parts, one at a time (the warden: palm seal, forehead seal,
    then the crystal)."""

    def setup_method(self):
        parts = [
            {"name": "palm", "hp": 5, "ac": 13},
            {"name": "forehead", "hp": 5, "ac": 14},
            {"name": "crystal", "hp": 8, "ac": 12},
        ]
        self.w = foe("Warden", hp=18, ac=13, parts_left=parts)
        self.thun = hero()
        self.f = fight(self.thun, self.w)
        self.f.acting = self.thun

    def test_damage_goes_to_the_first_part_and_the_rest_of_a_big_hit_is_wasted(self):
        self.f.hurt(self.w, 9, "Thun's quarterstaff")
        assert [part["name"] for part in self.w.d["parts_left"]] == ["forehead", "crystal"]
        assert self.w.hp == 13

    def test_its_ac_becomes_the_next_parts(self):
        self.f.hurt(self.w, 5, "Thun's quarterstaff")
        assert self.w.ac == 14

    def test_a_smite_on_the_hit_that_broke_a_part_is_wasted(self):
        self.f.hurt(self.w, 5, "Blaze's quarterstaff +1")
        self.f.hurt(self.w, 8, "Blaze's smite")
        assert self.w.d["parts_left"][0]["hp"] == 5

    def test_it_crumbles_when_the_last_part_breaks(self):
        for amount in (5, 5, 8):
            self.f.hurt(self.w, amount, "Thun's quarterstaff")
        assert self.w.hp == 0
        assert not self.w.up

    def test_it_remembers_who_hurt_it_most(self):
        self.f.hurt(self.w, 3, "Thun's quarterstaff")
        assert self.w.d["hurt_by"] == {"Thun": 3}


class TestFear:
    """Being frightened: disadvantage on attacks, and a Wis save at the end of each turn to end
    it."""
    def setup_method(self):
        self.thun = hero(at=(1, 1))
        self.m = foe(at=(2, 1))
        self.f = fight(self.thun, self.m)
        self.thun.fx.add("frightened")

    def test_frightened_attacks_have_disadvantage(self):
        seen = d20s(self.f, 10)
        self.f.attack(self.thun, self.m, engine.weapon(self.thun.d["melee"], True))
        assert seen[0] == -1

    def test_a_wisdom_save_at_the_end_of_each_turn_shakes_it_off(self):
        # 9 + 3 < 13
        self.f.order = list(self.f.units)
        d20s(self.f, 9)
        self.f.turn(self.thun)
        assert "frightened" in self.thun.fx
        d20s(self.f, 10)
        self.f.turn(self.thun)
        assert "frightened" not in self.thun.fx


class TestLoop:
    """What the haunted fight loop adds: lair actions, units that join, and noting who cast a
    spell."""
    def test_lair_actions_come_first_each_round(self):
        """Lair actions come first in each round, before anyone's turn."""
        seen = []

        class Lair(haunts.HauntFight):
            def lair(self):
                seen.append(("lair", self.round))

        thun, monster = hero(), foe()
        thun.brain = lambda f, me: seen.append((me.name, f.round))
        monster.brain = lambda f, me: seen.append((me.name, f.round))
        fight(thun, monster, cls=Lair, max_rounds=2).run()
        assert [entry for entry in seen if entry[0] == "lair"] == [("lair", 1), ("lair", 2)]
        assert seen.index(("lair", 2)) == 3  # after both turns of round 1

    def test_a_unit_that_joins_acts_right_after_the_one_it_follows(self):
        thun, first, late = hero(), foe("First"), foe("Late", at=(8, 8))
        battle = fight(thun, first)
        battle.order = [thun, first]
        battle.join(late, thun)
        assert [unit.name for unit in battle.order] == ["Thun", "Late", "First"]

    def test_a_spell_tells_the_fight_who_cast_it(self):
        """A character casting a spell tells the fight who cast it, and the fight adds them to its
        casters."""
        iver, monster = hero("Iver"), foe(at=(4, 1))
        casts = []

        class Watch(haunts.HauntFight):
            def on_cast(self, caster):
                casts.append(caster.name)

        battle = fight(iver, monster, cls=Watch)
        battle.order = [iver, monster]
        battle.turn(iver)
        assert casts == ["Iver"]
        assert "Iver" in battle.casters


class Stairs(haunts.EdgeFight):
    boss_name = "Boss"


class TestEdge:
    """Fights at an edge: falls to the landing, catching the edge, Feather Fall, the boss's
    legendary actions and Undead Fortitude."""
    def setup_method(self):
        self.thun, self.iver = hero(at=(1, 1)), hero("Iver", (8, 8))
        self.boss = foe("Boss", at=(2, 1))
        self.f = fight(
            self.thun,
            self.iver,
            self.boss,
            cls=Stairs,
            landing=[(5, 5)],
            fall_dice="2d6",
            catch_dc=None,
        )

    def test_going_over_the_edge_is_a_fall_to_the_landing(self):
        damage(self.f, 7)
        self.f.over_edge(self.thun, "a kick")
        assert self.thun.pos == (5, 5)
        assert "prone" in self.thun.fx
        assert self.thun.hp == self.thun.max - 7

    def test_with_nowhere_to_fall_its_just_prone(self):
        battle = fight(self.thun, self.boss, cls=Stairs)
        battle.over_edge(self.thun, "a kick")
        assert (self.thun.pos, self.thun.hp) == ((1, 1), self.thun.max)
        assert "prone" in self.thun.fx

    def test_a_good_dex_save_catches_the_edge(self):
        self.f.t["catch_dc"] = 10
        self.f.save = lambda *a, **k: True
        self.f.over_edge(self.thun, "a kick")
        assert self.thun.pos == (1, 1)
        assert "prone" in self.thun.fx

    def test_feather_fall_saves_the_damage_for_a_slot(self):
        self.f.t["feather_fall"] = True
        slots = self.iver.res["slots"]
        self.f.fall(self.thun, "a kick")
        assert self.thun.hp == self.thun.max
        assert self.iver.res["slots"] == slots - 1
        assert self.iver.reacted

    def test_quake_when_three_or_more_stand(self):
        blaze = hero("Blaze", (3, 1))
        self.f.units.append(blaze)
        self.boss.d["la_left"] = 2
        d20s(self.f, 1)
        self.f.save = lambda *a, **k: True
        self.f.legendary(self.boss)
        assert self.boss.d["la_left"] == 0
        assert all("prone" in unit.fx for unit in (self.thun, self.iver, blaze))

    def test_otherwise_a_kick_at_whoever_is_beside_it(self):
        self.boss.d["la_left"] = 2
        self.f.save = lambda *a, **k: False
        damage(self.f, 3)
        self.f.legendary(self.boss)
        assert self.boss.d["la_left"] == 1
        assert self.thun.pos == (5, 5)

    def test_undead_fortitude_leaves_it_at_1(self):
        self.f.t["fortitude"] = True
        self.f.save = lambda *a, **k: True
        self.f.hurt(self.boss, 40, "Thun's quarterstaff")
        assert self.boss.hp == 1

    def test_radiant_damage_gets_past_undead_fortitude(self):
        self.f.t["fortitude"] = True
        self.f.save = lambda *a, **k: True
        self.f.hurt(self.boss, 40, "Blaze's smite", magic=True)
        assert self.boss.hp == 0


class TestBansheeCries:
    """The banshee's Wail and Agonized Scream."""
    def setup_method(self):
        self.thun, self.gn = hero(at=(1, 1)), hero("G'Norma", (2, 1))
        self.b = foe("Banshee", hp=80, at=(4, 1))
        self.f = fight(self.thun, self.gn, self.b, wail_at=2, scream=True, scream_min_dice=2)

    def test_the_wail_drops_whoever_fails_and_hurts_whoever_saves(self):
        saves = iter([False, True])
        self.f.save = lambda *a, **k: next(saves)
        damage(self.f, 9)
        haunts.banshee(self.f, self.b)
        assert (self.thun.hp, self.gn.hp) == (0, self.gn.max - 9)

    def test_the_deaf_cant_hear_it_and_wax_gives_advantage(self):
        self.thun.fx.add("deaf")
        self.gn.fx.add("muffled")
        seen = []
        self.f.t["wail_at"] = 1
        self.f.save = lambda t, ab, dc, adv=0: seen.append((t.name, adv)) or True
        damage(self.f, 1)
        haunts.banshee(self.f, self.b)
        assert seen == [("G'Norma", 1)]

    def test_the_scream_rolls_a_d10_for_every_20_hp_she_has_lost(self):
        self.b.d["wailed"] = True
        self.b.hp = 30
        rolls = damage(self.f, 10)
        self.f.save = lambda *a, **k: False
        haunts.agonized_scream(self.f, self.b, [self.thun, self.gn])
        assert rolls[0] == ("2d10", False)

    def test_half_on_a_save(self):
        self.b.hp = 30
        damage(self.f, 10)
        self.f.save = lambda *a, **k: True
        haunts.agonized_scream(self.f, self.b, [self.thun])
        assert self.thun.hp == self.thun.max - 5

    def test_held_until_she_has_lost_enough(self):
        # 30 lost is 1d10, under the 2 it waits for
        self.b.hp = 50
        assert not haunts.agonized_scream(self.f, self.b, [self.thun])

    def test_iagos_aura_halves_it_or_soaks_it_on_a_save(self):
        """Iago's aura halves the Scream's damage for a character who fails the save, and the aura
        is then used up."""
        iago = foe("Iago Drastrom", at=(1, 2))
        iago.side = "party"
        iago.d["dampener_ready"] = True
        self.f.units.append(iago)
        self.b.hp = 30
        damage(self.f, 10)
        self.f.save = lambda *a, **k: False
        haunts.agonized_scream(self.f, self.b, [self.thun])
        assert self.thun.hp == self.thun.max - 5
        assert not iago.d["dampener_ready"]

"""python3 -m pytest lib/test_haunts.py   (what lib/haunts.py adds to the engine, one rule at a
                                          time, with the dice fixed)"""

import pytest
import lib.engine
import lib.haunts
import lib.settings
import lib.testkit

pytestmark = [pytest.mark.haunts, pytest.mark.engine]


def fight[FightKind: lib.haunts.HauntFight](
    *units: lib.engine.Unit, cls: type[FightKind], **tactics: lib.settings.JsonValue
) -> FightKind:
    return cls(list(units), lib.testkit.room(), tactics, seed=1, log=True)


class TestResistance:
    """Monster resistance and immunity to damage, by kind or by name."""
    def setup_method(self) -> None:
        self.ghost = lib.testkit.foe(
            "Ghost",
            resist_nonmagical=True,
            resist_words=("Booming Blade",),
            immune_words=("Vicious Mockery",),
        )
        self.fight = fight(lib.testkit.hero(), self.ghost, cls=lib.haunts.HauntFight)

    def test_nonmagical_damage_is_halved_rounding_down(self) -> None:
        self.fight.hurt(self.ghost, 9, "Thun's quarterstaff")
        assert self.ghost.hp == 26

    def test_magic_goes_through(self) -> None:
        self.fight.hurt(self.ghost, 9, "Magic Missile", magic=True)
        assert self.ghost.hp == 21

    def test_named_damage_it_resists_is_halved_even_when_magical(self) -> None:
        self.ghost.data["resist_nonmagical"] = False
        self.fight.hurt(self.ghost, 9, "Booming Blade", magic=True)
        assert self.ghost.hp == 26

    def test_immunity_by_name(self) -> None:
        self.fight.hurt(self.ghost, 9, "Vicious Mockery", magic=True)
        assert self.ghost.hp == 30

    def test_characters_dont_get_monster_resistances(self) -> None:
        thun = self.fight.units[0]
        thun.data = dict(thun.data, resist_nonmagical=True)
        self.fight.hurt(thun, 4, "a claw")
        assert thun.hp == thun.max - 4


class TestParts:
    """A monster whose life is in its parts, one at a time (the warden: palm seal, forehead seal,
    then the crystal)."""

    def setup_method(self) -> None:
        parts = [
            {"name": "palm", "hp": 5, "ac": 13},
            {"name": "forehead", "hp": 5, "ac": 14},
            {"name": "crystal", "hp": 8, "ac": 12},
        ]
        self.warden = lib.testkit.foe("Warden", hp=18, ac=13, parts_left=parts)
        self.thun = lib.testkit.hero()
        self.fight = fight(self.thun, self.warden, cls=lib.haunts.HauntFight)
        self.fight.acting = self.thun

    def test_damage_goes_to_the_first_part_and_the_rest_of_a_big_hit_is_wasted(self) -> None:
        self.fight.hurt(self.warden, 9, "Thun's quarterstaff")
        assert [part["name"] for part in self.warden.data["parts_left"]] == ["forehead", "crystal"]
        assert self.warden.hp == 13

    def test_its_ac_becomes_the_next_parts(self) -> None:
        self.fight.hurt(self.warden, 5, "Thun's quarterstaff")
        assert self.warden.ac == 14

    def test_a_smite_on_the_hit_that_broke_a_part_is_wasted(self) -> None:
        self.fight.hurt(self.warden, 5, "Blaze's quarterstaff +1")
        self.fight.hurt(self.warden, 8, "Blaze's smite")
        assert self.warden.data["parts_left"][0]["hp"] == 5

    def test_it_crumbles_when_the_last_part_breaks(self) -> None:
        for amount in (5, 5, 8):
            self.fight.hurt(self.warden, amount, "Thun's quarterstaff")
        assert self.warden.hp == 0
        assert not self.warden.up

    def test_it_remembers_who_hurt_it_most(self) -> None:
        self.fight.hurt(self.warden, 3, "Thun's quarterstaff")
        assert self.warden.data["hurt_by"] == {"Thun": 3}


class TestFear:
    """Being frightened: disadvantage on attacks, and a Wis save at the end of each turn to end
    it."""
    def setup_method(self) -> None:
        self.thun = lib.testkit.hero(at=(1, 1))
        self.monster = lib.testkit.foe(at=(2, 1))
        self.fight = fight(self.thun, self.monster, cls=lib.haunts.HauntFight)
        self.thun.fx.add("frightened")

    def test_frightened_attacks_have_disadvantage(self) -> None:
        seen = lib.testkit.d20s(self.fight, 10)
        staff = lib.engine.make_weapon(self.thun.data["melee"], True)
        self.fight.attack(self.thun, self.monster, staff)
        assert seen[0] == -1

    def test_a_wisdom_save_at_the_end_of_each_turn_shakes_it_off(self) -> None:
        # 9 + 3 < 13
        self.fight.order = list(self.fight.units)
        lib.testkit.d20s(self.fight, 9)
        self.fight.turn(self.thun)
        assert "frightened" in self.thun.fx
        lib.testkit.d20s(self.fight, 10)
        self.fight.turn(self.thun)
        assert "frightened" not in self.thun.fx


class TestLoop:
    """What the haunted fight loop adds: lair actions, units that join, and noting who cast a
    spell."""
    def test_lair_actions_come_first_each_round(self) -> None:
        """Lair actions come first in each round, before anyone's turn."""
        seen: list[tuple[str, int]] = []

        class Lair(lib.haunts.HauntFight):
            def lair(self) -> None:
                seen.append(("lair", self.round))

        thun, monster = lib.testkit.hero(), lib.testkit.foe()
        thun.brain = lambda fight, me: seen.append((me.name, fight.round))
        monster.brain = lambda fight, me: seen.append((me.name, fight.round))
        fight(thun, monster, cls=Lair, max_rounds=2).run()
        assert [entry for entry in seen if entry[0] == "lair"] == [("lair", 1), ("lair", 2)]
        assert seen.index(("lair", 2)) == 3  # after both turns of round 1

    def test_a_unit_that_joins_acts_right_after_the_one_it_follows(self) -> None:
        thun, first, late = (
            lib.testkit.hero(),
            lib.testkit.foe("First"),
            lib.testkit.foe("Late", at=(8, 8)),
        )
        battle = fight(thun, first, cls=lib.haunts.HauntFight)
        battle.order = [thun, first]
        battle.join(late, thun)
        assert [unit.name for unit in battle.order] == ["Thun", "Late", "First"]

    def test_a_spell_tells_the_fight_who_cast_it(self) -> None:
        """A character casting a spell tells the fight who cast it, and the fight adds them to its
        casters."""
        iver, monster = lib.testkit.hero("Iver"), lib.testkit.foe(at=(4, 1))
        casts: list[str] = []

        class Watch(lib.haunts.HauntFight):
            def on_cast(self, caster: lib.engine.Unit) -> None:
                casts.append(caster.name)

        battle = fight(iver, monster, cls=Watch)
        battle.order = [iver, monster]
        battle.turn(iver)
        assert casts == ["Iver"]
        assert "Iver" in battle.casters


class Stairs(lib.haunts.EdgeFight):
    boss_name = "Boss"


class TestEdge:
    """Fights at an edge: falls to the landing, catching the edge, Feather Fall, the boss's
    legendary actions and Undead Fortitude."""
    def setup_method(self) -> None:
        self.thun, self.iver = lib.testkit.hero(at=(1, 1)), lib.testkit.hero("Iver", (8, 8))
        self.boss = lib.testkit.foe("Boss", at=(2, 1))
        self.fight = fight(
            self.thun,
            self.iver,
            self.boss,
            cls=Stairs,
            landing=[(5, 5)],
            fall_dice="2d6",
            catch_dc=None,
        )

    def test_going_over_the_edge_is_a_fall_to_the_landing(self) -> None:
        lib.testkit.damage(self.fight, 7)
        self.fight.over_edge(self.thun, "a kick")
        assert self.thun.pos == (5, 5)
        assert "prone" in self.thun.fx
        assert self.thun.hp == self.thun.max - 7

    def test_a_fall_is_published_before_the_landing(self) -> None:
        heard = lib.testkit.listen(self.thun, "fall", "moved")
        lib.testkit.damage(self.fight, 7)
        self.fight.over_edge(self.thun, "a kick")
        assert heard[:2] == [
            ("fall", {"why": "a kick"}),
            ("moved", {"from": (1, 1), "to": (5, 5)}),
        ]

    def test_with_nowhere_to_fall_its_just_prone(self) -> None:
        battle = fight(self.thun, self.boss, cls=Stairs)
        battle.over_edge(self.thun, "a kick")
        assert (self.thun.pos, self.thun.hp) == ((1, 1), self.thun.max)
        assert "prone" in self.thun.fx

    def test_a_good_dex_save_catches_the_edge(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.fight.tactics["catch_dc"] = 10
        monkeypatch.setattr(self.fight, "save", lambda *args, **kwargs: True)
        self.fight.over_edge(self.thun, "a kick")
        assert self.thun.pos == (1, 1)
        assert "prone" in self.thun.fx

    def test_feather_fall_saves_the_damage_for_a_slot(self) -> None:
        self.fight.tactics["feather_fall"] = True
        slots = self.iver.res["slots"]
        self.fight.fall(self.thun, "a kick")
        assert self.thun.hp == self.thun.max
        assert self.iver.res["slots"] == slots - 1
        assert self.iver.reacted

    def test_quake_when_three_or_more_stand(self, monkeypatch: pytest.MonkeyPatch) -> None:
        blaze = lib.testkit.hero("Blaze", (3, 1))
        self.fight.units.append(blaze)
        self.boss.data["la_left"] = 2
        lib.testkit.d20s(self.fight, 1)
        monkeypatch.setattr(self.fight, "save", lambda *args, **kwargs: True)
        self.fight.legendary(self.boss)
        assert self.boss.data["la_left"] == 0
        assert all("prone" in unit.fx for unit in (self.thun, self.iver, blaze))

    def test_otherwise_a_kick_at_whoever_is_beside_it(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self.boss.data["la_left"] = 2
        monkeypatch.setattr(self.fight, "save", lambda *args, **kwargs: False)
        lib.testkit.damage(self.fight, 3)
        self.fight.legendary(self.boss)
        assert self.boss.data["la_left"] == 1
        assert self.thun.pos == (5, 5)

    def test_undead_fortitude_leaves_it_at_1(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.fight.tactics["fortitude"] = True
        monkeypatch.setattr(self.fight, "save", lambda *args, **kwargs: True)
        self.fight.hurt(self.boss, 40, "Thun's quarterstaff")
        assert self.boss.hp == 1

    def test_radiant_damage_gets_past_undead_fortitude(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self.fight.tactics["fortitude"] = True
        monkeypatch.setattr(self.fight, "save", lambda *args, **kwargs: True)
        self.fight.hurt(self.boss, 40, "Blaze's smite", magic=True)
        assert self.boss.hp == 0


class TestBansheeCries:
    """The banshee's Wail and Agonized Scream."""
    def setup_method(self) -> None:
        self.thun, self.gn = lib.testkit.hero(at=(1, 1)), lib.testkit.hero("G'Norma", (2, 1))
        self.banshee = lib.testkit.foe("Banshee", hp=80, at=(4, 1))
        self.fight = fight(
            self.thun,
            self.gn,
            self.banshee,
            cls=lib.haunts.HauntFight,
            wail_at=2,
            scream=True,
            scream_min_dice=2,
        )

    def test_the_wail_drops_whoever_fails_and_hurts_whoever_saves(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        saves = iter([False, True])
        monkeypatch.setattr(self.fight, "save", lambda *args, **kwargs: next(saves))
        lib.testkit.damage(self.fight, 9)
        lib.haunts.banshee(self.fight, self.banshee)
        assert (self.thun.hp, self.gn.hp) == (0, self.gn.max - 9)

    def test_the_deaf_cant_hear_it_and_wax_gives_advantage(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Deaf characters can't hear the banshee's wail, and wax in the ears gives advantage on the
        save."""
        self.thun.fx.add("deaf")
        self.gn.fx.add("muffled")
        seen: list[tuple[str, int]] = []
        self.fight.tactics["wail_at"] = 1

        def save(target: lib.engine.Unit, _ab: str, _dc: int, adv: int = 0) -> bool:
            seen.append((target.name, adv))
            return True
        monkeypatch.setattr(self.fight, "save", save)
        lib.testkit.damage(self.fight, 1)
        lib.haunts.banshee(self.fight, self.banshee)
        assert seen == [("G'Norma", 1)]

    def test_the_scream_rolls_a_d10_for_every_20_hp_she_has_lost(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self.banshee.data["wailed"] = True
        self.banshee.hp = 30
        rolls = lib.testkit.damage(self.fight, 10)
        monkeypatch.setattr(self.fight, "save", lambda *args, **kwargs: False)
        lib.haunts.agonized_scream(self.fight, self.banshee, [self.thun, self.gn])
        assert rolls[0] == ("2d10", False)

    def test_half_on_a_save(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.banshee.hp = 30
        lib.testkit.damage(self.fight, 10)
        monkeypatch.setattr(self.fight, "save", lambda *args, **kwargs: True)
        lib.haunts.agonized_scream(self.fight, self.banshee, [self.thun])
        assert self.thun.hp == self.thun.max - 5

    def test_held_until_she_has_lost_enough(self) -> None:
        # 30 lost is 1d10, under the 2 it waits for
        self.banshee.hp = 50
        assert not lib.haunts.agonized_scream(self.fight, self.banshee, [self.thun])

    def test_iagos_aura_halves_it_or_soaks_it_on_a_save(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Iago's aura halves the Scream's damage for a character who fails the save, and the aura
        is then used up."""
        iago = lib.testkit.foe("Iago Drastrom", at=(1, 2))
        iago.side = "party"
        iago.data["dampener_ready"] = True
        self.fight.units.append(iago)
        self.banshee.hp = 30
        lib.testkit.damage(self.fight, 10)
        monkeypatch.setattr(self.fight, "save", lambda *args, **kwargs: False)
        lib.haunts.agonized_scream(self.fight, self.banshee, [self.thun])
        assert self.thun.hp == self.thun.max - 5
        assert not iago.data["dampener_ready"]

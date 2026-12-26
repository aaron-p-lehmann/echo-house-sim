"""python3 -m pytest lib/test_engine.py   (the rules lib/engine.py says it plays by, one at a time,
                                          with the dice fixed)"""

import json
import types

import pytest
import lib.engine
import lib.events
import lib.grid
import lib.testkit
import party.load

pytestmark = [pytest.mark.engine]


class TestDice:
    """How dice rolls add up, with crits, advantage and disadvantage."""
    def test_dice_and_modifiers_add_up(self, monkeypatch: pytest.MonkeyPatch) -> None:
        battle = lib.testkit.fight()
        monkeypatch.setattr(battle.rng, "randint", lambda lo, hi: hi)
        assert battle.roll("2d6+3") == 15
        assert battle.roll("1d4-1") == 3
        assert battle.roll("7") == 7

    def test_a_crit_doubles_the_dice_not_the_modifier(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        battle = lib.testkit.fight()
        monkeypatch.setattr(battle.rng, "randint", lambda lo, hi: hi)
        assert battle.roll("2d6+3", crit=True) == 27

    def test_advantage_takes_the_higher_d20_and_disadvantage_the_lower(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        battle = lib.testkit.fight()
        rolls = iter([5, 17] * 3)
        monkeypatch.setattr(battle.rng, "randint", lambda lo, hi: next(rolls))
        assert [battle.d20(1), battle.d20(-1), battle.d20(0)] == [17, 5, 5]


class TestAttacks:
    """Attack rolls: meeting the AC, natural 20s and 1s, and what gives advantage or
    disadvantage."""
    def setup_method(self) -> None:
        self.thun = lib.testkit.hero(at=(1, 1))
        self.foe = lib.testkit.foe(at=(2, 1), ac=15)
        # +6
        self.fight = lib.testkit.fight(self.thun, self.foe)
        self.staff = lib.engine.make_weapon(self.thun.data["melee"], True)

    def swing(self, roll: int) -> tuple[bool, int]:
        seen = lib.testkit.d20s(self.fight, roll)
        hit = self.fight.attack(self.thun, self.foe, self.staff)
        return hit, seen[0]

    def test_meeting_the_ac_hits(self) -> None:
        assert self.swing(9)[0]
        assert not self.swing(8)[0]  # 9 + 6 = 15

    def test_a_natural_20_always_hits_and_crits(self) -> None:
        self.foe.ac = 40
        rolls = lib.testkit.damage(self.fight, 3)
        assert self.swing(20)[0]
        assert rolls[0] == ("1d6+4", True)

    def test_a_natural_1_always_misses(self) -> None:
        self.foe.ac = 2
        assert not self.swing(1)[0]

    def test_hit_damage_comes_off_hp(self) -> None:
        lib.testkit.damage(self.fight, 7)
        self.swing(15)
        assert self.foe.hp == 23

    def test_prone_target_gives_advantage_up_close(self) -> None:
        self.foe.fx.add("prone")
        assert self.swing(10)[1] == 1

    def test_prone_target_gives_disadvantage_from_further_away(self) -> None:
        self.foe.fx.add("prone")
        self.foe.pos = (5, 1)
        dart = lib.engine.make_weapon(self.thun.data["ranged"], False)
        lib.testkit.d20s(self.fight, 10)
        seen = lib.testkit.d20s(self.fight, 10)
        self.fight.attack(self.thun, self.foe, dart)
        assert seen[0] == -1

    def test_attacking_while_prone_has_disadvantage(self) -> None:
        self.thun.fx.add("prone")
        assert self.swing(10)[1] == -1

    def test_advantage_and_disadvantage_cancel(self) -> None:
        self.thun.fx.add("prone")
        self.foe.fx.add("faerie_fire")
        assert self.swing(10)[1] == 0

    def test_faerie_fire_gives_advantage(self) -> None:
        self.foe.fx.add("faerie_fire")
        assert self.swing(10)[1] == 1

    def test_vicious_mockery_gives_disadvantage_on_one_attack(self) -> None:
        self.thun.fx.add("mocked")
        assert self.swing(10)[1] == -1
        assert "mocked" not in self.thun.fx
        assert self.swing(10)[1] == 0

    def test_a_ranged_attack_with_an_enemy_beside_you_has_disadvantage(self) -> None:
        """A ranged attack has disadvantage while an enemy stands beside the attacker, and not once
        that enemy is down."""
        far = lib.testkit.foe("Far", at=(6, 1))
        self.fight.units.append(far)
        dart = lib.engine.make_weapon(self.thun.data["ranged"], False)
        seen = lib.testkit.d20s(self.fight, 10)
        self.fight.attack(self.thun, far, dart)
        assert seen[0] == -1
        # nobody beside him now
        self.foe.hp = 0
        seen = lib.testkit.d20s(self.fight, 10)
        self.fight.attack(self.thun, far, dart)
        assert seen[0] == 0

    def test_haste_adds_2_to_ac(self) -> None:
        # 16 against 17
        self.foe.fx.add("hasted")
        assert not self.swing(10)[0]
        assert self.swing(11)[0]

    def test_bane_takes_a_d4_off_the_roll(self) -> None:
        # 10 + 6 - 2 = 14
        self.thun.fx.add("bane")
        lib.testkit.damage(self.fight, 2)
        assert not self.swing(10)[0]

    def test_bardic_inspiration_turns_a_close_miss_into_a_hit_and_is_used_up(self) -> None:
        self.thun.fx.add("inspired")
        lib.testkit.damage(self.fight, 4)
        assert self.swing(7)[0]  # 13 + 4
        assert "inspired" not in self.thun.fx

    def test_bardic_inspiration_is_kept_when_it_cant_help(self) -> None:
        # 8 + 6 < 15
        self.thun.fx.add("inspired")
        assert not self.swing(2)[0]
        assert "inspired" in self.thun.fx

    def test_nobody_attacks_or_is_attacked_while_down(self) -> None:
        self.foe.hp = 0
        lib.testkit.d20s(self.fight, 20)
        assert not self.fight.attack(self.thun, self.foe, self.staff)
        self.foe.hp = 30
        self.thun.hp = 0
        assert not self.fight.attack(self.thun, self.foe, self.staff)


class TestDeathSaves:
    """Death saves for a downed character, and what damage does to them while they're down."""
    def setup_method(self) -> None:
        self.blaze = lib.testkit.hero("Blaze")
        self.fight = lib.testkit.fight(self.blaze, lib.testkit.foe())
        self.blaze.hp = 0

    def roll(self, *rolls: int) -> None:
        lib.testkit.d20s(self.fight, *rolls)
        for _ in rolls:
            self.fight.turn(self.blaze)

    def test_10_or_more_is_a_success_under_10_a_failure(self) -> None:
        self.roll(10, 9)
        assert self.blaze.ds == [1, 1]

    def test_a_natural_1_is_two_failures(self) -> None:
        self.roll(1)
        assert self.blaze.ds == [0, 2]

    def test_a_natural_20_gets_them_up_at_1_hp(self) -> None:
        self.roll(5, 20)
        assert (self.blaze.hp, self.blaze.ds) == (1, [0, 0])

    def test_three_failures_and_they_die(self) -> None:
        self.roll(2, 3, 4)
        assert self.blaze.dead

    def test_three_successes_and_they_are_stable_and_stop_rolling(self) -> None:
        self.roll(15, 15, 15)
        assert "stable" in self.blaze.fx
        assert not self.blaze.dead
        self.roll(1)
        assert self.blaze.ds == [0, 0]

    def test_damage_while_down_is_a_failed_save_and_wakes_a_stable_character(self) -> None:
        self.blaze.fx.add("stable")
        self.fight.hurt(self.blaze, 5, "a claw")
        assert self.blaze.ds == [0, 1]
        assert "stable" not in self.blaze.fx
        assert self.blaze.hp == 0

    def test_damage_at_or_over_their_maximum_past_0_kills_outright(self) -> None:
        blaze = self.blaze
        blaze.hp = 10
        self.fight.hurt(blaze, 10 + blaze.max - 1, "a big hit")
        assert not blaze.dead
        blaze.hp, blaze.ds = 10, [0, 0]
        self.fight.hurt(blaze, 10 + blaze.max, "a bigger hit")
        assert blaze.dead

    def test_damage_while_down_at_or_over_their_maximum_kills_outright(self) -> None:
        self.fight.hurt(self.blaze, self.blaze.max - 1, "a big hit")
        assert not self.blaze.dead
        self.fight.hurt(self.blaze, self.blaze.max, "a bigger hit")
        assert self.blaze.dead

    def test_monsters_make_no_death_saves(self) -> None:
        monster = self.fight.units[1]
        monster.hp = 0
        lib.testkit.d20s(self.fight, 20)
        self.fight.turn(monster)
        assert (monster.hp, monster.ds) == (0, [0, 0])


class TestHealing:
    """How far healing goes, and who heals a downed or hurt character, and with what."""
    def setup_method(self) -> None:
        self.thun, self.gn = lib.testkit.hero("Thun", (1, 1)), lib.testkit.hero("G'Norma", (2, 1))
        self.foe = lib.testkit.foe(at=(8, 8))
        self.fight = lib.testkit.fight(self.thun, self.gn, self.foe)

    def test_healing_stops_at_the_maximum(self) -> None:
        self.thun.hp = 15
        self.fight.heal(self.thun, 50, "a potion")
        assert self.thun.hp == self.thun.max

    def test_healing_a_downed_character_clears_their_death_saves(self) -> None:
        self.thun.hp, self.thun.ds = 0, [2, 2]
        self.thun.fx.add("stable")
        self.fight.heal(self.thun, 3, "Cure Wounds")
        assert (self.thun.hp, self.thun.ds) == (3, [0, 0])
        assert "stable" not in self.thun.fx

    def test_the_dead_cant_be_healed(self) -> None:
        self.thun.hp = 0
        self.thun.dead = True
        self.fight.heal(self.thun, 5, "Cure Wounds")
        assert self.thun.hp == 0

    def test_a_healer_with_a_slot_heals_a_downed_friend_by_touch(self) -> None:
        self.thun.hp = 0
        slots = self.gn.res["slots"]
        lib.testkit.damage(self.fight, 6)
        self.fight.turn(self.gn)
        assert self.thun.hp == 6
        assert self.gn.res["slots"] == slots - 1
        assert self.gn.res["potion"] == 1

    # Joseph, 2026-12-13: with a healer standing, nobody spends a potion on a fallen friend
    def test_magic_before_potions(self) -> None:
        self.gn.res["slots"] = 0
        self.thun.hp = 0
        nokka = lib.testkit.hero("Nokka", (1, 2))
        self.fight.units.append(nokka)
        # G'Norma has no slot left, but Nokka still has Cure Wounds
        lib.testkit.d20s(self.fight, 15)
        self.fight.turn(self.gn)
        assert self.gn.res["potion"] == 1
        assert self.thun.hp == 0

    def test_with_no_healer_left_a_potion_goes_to_the_fallen(self) -> None:
        self.gn.res["slots"] = 0
        self.thun.hp = 0
        lib.testkit.damage(self.fight, 7)
        self.fight.turn(self.gn)
        assert (self.gn.res["potion"], self.thun.hp) == (0, 7)

    def test_a_hurt_character_with_no_healer_drinks_their_potion(self) -> None:
        self.gn.res["slots"] = 0
        self.thun.hp = 5
        lib.testkit.damage(self.fight, 7)  # 5 is under 40% of 20
        self.fight.turn(self.thun)
        assert (self.thun.res["potion"], self.thun.hp) == (0, 12)

    # enough to get them up, keeping the rest of the pool
    def test_lay_on_hands_gives_a_downed_friend_5(self) -> None:
        blaze = lib.testkit.hero("Blaze", (1, 2))
        self.fight.units.append(blaze)
        self.thun.hp = 0
        self.fight.turn(blaze)
        assert (self.thun.hp, blaze.res["loh"]) == (5, 5)

    def test_lay_on_hands_gives_a_standing_friend_what_they_are_missing_from_the_pool(self) -> None:
        # 14 missing, a pool of 10
        blaze = lib.testkit.hero("Blaze", (1, 2))
        self.fight.units.append(blaze)
        self.thun.hp = 6
        self.fight.turn(blaze)
        assert (self.thun.hp, blaze.res["loh"]) == (16, 0)


class TestConcentration:
    """Concentration saves, and what ends a concentration spell."""
    def setup_method(self) -> None:
        self.gn = lib.testkit.hero("G'Norma")
        self.foe = lib.testkit.foe(at=(3, 3))
        self.fight = lib.testkit.fight(self.gn, self.foe)
        self.fight.concentrate(self.gn, "laughing", self.foe)
        self.foe.laughed_dc = 13

    def test_damage_calls_for_a_con_save_of_10_or_half_the_damage(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Damage to a concentrating caster calls for a Con save of DC 10 or half the damage,
        whichever is higher."""
        seen: list[tuple[str, str, int]] = []

        def save(target: lib.engine.Unit, ab: str, dc: int, _adv: int = 0) -> bool:
            seen.append((target.name, ab, dc))
            return True
        monkeypatch.setattr(self.fight, "save", save)
        self.gn.hp = self.gn.max = 60
        self.fight.hurt(self.gn, 6, "a claw")
        self.fight.hurt(self.gn, 30, "a claw")
        assert seen == [("G'Norma", "con", 10), ("G'Norma", "con", 15)]

    def test_a_failed_save_ends_the_spell_on_its_target(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(self.fight, "save", lambda *args, **kwargs: False)
        self.fight.hurt(self.gn, 3, "a claw")
        assert self.gn.conc is None
        assert "laughing" not in self.foe.fx

    def test_dropping_to_0_ends_it(self) -> None:
        self.fight.hurt(self.gn, 100, "a claw")
        assert self.gn.conc is None

    def test_a_new_spell_ends_the_old_one(self) -> None:
        self.fight.concentrate(self.gn, "bane", self.foe)
        assert "laughing" not in self.foe.fx
        assert "bane" in self.foe.fx

    def test_losing_haste_leaves_its_target_unable_to_act_for_a_turn(self) -> None:
        battle = self.fight
        battle.concentrate(self.gn, "hasted", self.foe)
        battle.drop_conc(self.gn)
        assert "lethargic" in self.foe.fx
        pos = self.foe.pos
        battle.turn(self.foe)
        assert self.foe.pos == pos
        assert "lethargic" not in self.foe.fx


class TestLaughter:
    """A creature held by the laughing spell loses its turns and gets saves to break free."""
    def setup_method(self) -> None:
        self.gn = lib.testkit.hero("G'Norma")
        self.foe = lib.testkit.foe(at=(3, 3))
        self.fight = lib.testkit.fight(self.gn, self.foe)
        self.fight.concentrate(self.gn, "laughing", self.foe)
        self.foe.laughed_dc = 13

    def test_a_laughing_creature_loses_its_turn_and_saves_at_the_end(self) -> None:
        pos = self.foe.pos
        lib.testkit.d20s(self.fight, 12)
        self.fight.turn(self.foe)
        assert self.foe.pos == pos
        assert "laughing" in self.foe.fx
        lib.testkit.d20s(self.fight, 13)
        self.fight.turn(self.foe)
        assert "laughing" not in self.foe.fx
        assert self.gn.conc is None

    def test_damage_gives_it_a_save_with_advantage(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Damage to a laughing creature gives it a save with advantage."""
        lib.testkit.d20s(self.fight, 15)
        save_advantages: list[int] = []

        def save(_target: lib.engine.Unit, _ab: str, _dc: int, adv: int = 0) -> bool:
            save_advantages.append(adv)
            return True
        monkeypatch.setattr(self.fight, "save", save)
        self.gn.saves["con"] = 99
        self.fight.hurt(self.foe, 2, "a dart")
        assert 1 in save_advantages
        assert "laughing" not in self.foe.fx


class TestOpportunityAttacks:
    """When moving away draws an opportunity attack, and what stops one."""
    def setup_method(self) -> None:
        """Thun next to a foe, with the fight's attacks recorded in self.swings instead of
        rolled."""
        self.thun = lib.testkit.hero(at=(2, 2))
        self.foe = lib.testkit.foe(at=(3, 2))
        self.fight = lib.testkit.fight(self.thun, self.foe)
        self.thun.move = 6
        self.swings: list[tuple[str, str]] = []

        def attack(
            attacker: lib.engine.Unit, target: lib.engine.Unit, *_rest: object, **_more: object
        ) -> bool:
            self.swings.append((attacker.name, target.name))
            return False
        # setup_method can't take pytest's monkeypatch, and the fight is new for each test
        self.fight.attack = attack  # type: ignore[method-assign]

    def walk(self, *squares: lib.grid.Square) -> None:
        self.fight.walk(self.thun, [self.thun.pos, *squares])

    def test_leaving_reach_draws_one(self) -> None:
        self.walk((1, 2), (0, 2))
        assert self.swings == [("Foe", "Thun")]
        assert self.foe.reacted

    def test_moving_while_still_in_reach_draws_none(self) -> None:
        self.walk((2, 3))
        assert not self.swings

    def test_only_one_reaction_a_round(self) -> None:
        self.foe.reacted = True
        self.walk((1, 2))
        assert not self.swings

    def test_a_creature_that_saves_its_reaction_lets_them_go(self) -> None:
        self.foe.data["saves_reaction"] = True
        self.walk((1, 2))
        assert not self.swings

    def test_no_attack_without_a_clear_line(self, monkeypatch: pytest.MonkeyPatch) -> None:
        battle = lib.testkit.fight(self.thun, self.foe, furniture=[("table", (2.6, 0), (2.9, 5))])
        monkeypatch.setattr(battle, "attack", self.fight.attack)
        battle.walk(self.thun, [self.thun.pos, (1, 2)])
        assert not self.swings

    def test_sentinel_stops_them_where_they_are(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.foe.data["sentinel"] = True
        monkeypatch.setattr(self.fight, "attack", lambda *args, **kwargs: True)
        self.walk((1, 2), (0, 2))
        assert self.thun.pos == (2, 2)

    def test_booming_blade_hurts_the_marked_one_when_it_moves(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Booming Blade hurts its marked target when it moves, and the mark goes."""
        monkeypatch.setattr(
            self.fight, "attack", types.MethodType(lib.engine.Fight.attack, self.fight)
        )
        self.thun.fx.add("bb_mark")
        lib.testkit.damage(self.fight, 5)
        self.thun.saves["con"] = 99
        self.foe.reacted = True
        self.walk((1, 2))
        assert self.thun.hp == 15
        assert "bb_mark" not in self.thun.fx


class TestSight:
    """Lines of sight past furniture, and casters stepping out to see their targets."""
    pytestmark = [pytest.mark.grid]
    WALL = [("screen", (3.2, 0), (3.8, 10))]  # a screen from wall to wall between x=3 and x=4

    def test_furniture_blocks_the_line(self) -> None:
        room_grid = lib.testkit.room(furniture=self.WALL)
        assert not room_grid.sees((2, 2), (5, 2))
        assert room_grid.sees((2, 2), (2, 7))

    def test_a_caster_steps_out_to_where_they_can_see(self) -> None:
        iver = lib.testkit.hero("Iver", (1, 1))
        target = lib.testkit.foe(at=(6, 1))
        battle = lib.testkit.fight(iver, target, furniture=[("pillar", (2.2, 0.6), (4.8, 1.8))])
        iver.move = 6
        assert not battle.sees(iver, target)
        assert battle.step_to_see(iver, [target])
        assert battle.sees(iver, target)

    def test_within_needs_the_line_as_well_as_the_distance(self) -> None:
        thun, monster = lib.testkit.hero(at=(2, 2)), lib.testkit.foe(at=(4, 2))
        battle = lib.testkit.fight(thun, monster, furniture=self.WALL)
        assert battle.dist(thun, monster) == 2
        assert not battle.within(thun, monster, 2)


class TestReactions:
    """The Interception and Riposte reactions."""
    def test_interception_takes_1d10_plus_proficiency_off_the_damage(self) -> None:
        """Interception takes 1d10 plus proficiency off the damage of a hit on an ally, using the
        guard's reaction."""
        thun, guard, mara = (
            lib.testkit.hero(at=(1, 1)),
            lib.testkit.foe("Guard", at=(3, 1), interception=True, prof=2),
            lib.testkit.foe("Mara", at=(2, 1), ac=5),
        )
        battle = lib.testkit.fight(thun, guard, mara)
        lib.testkit.d20s(battle, 15)
        lib.testkit.damage(battle, 6)  # the hit is 6; the cut 6 too
        battle.attack(thun, mara, lib.engine.make_weapon(thun.data["melee"], True))
        assert mara.hp == 30
        assert guard.reacted

    def test_riposte_answers_a_miss_with_a_superiority_die(self) -> None:
        """Riposte answers a miss with an attack, using a superiority die and the reaction."""
        thun = lib.testkit.hero(at=(1, 1))
        mara = lib.testkit.foe("Mara", at=(2, 1), ac=30, riposte=True)
        mara.res["sup"] = 2
        battle = lib.testkit.fight(thun, mara)
        lib.testkit.d20s(battle, 15)
        lib.testkit.damage(battle, 3)
        battle.attack(thun, mara, lib.engine.make_weapon(thun.data["melee"], True))
        assert mara.res["sup"] == 1
        assert mara.reacted
        assert thun.hp < thun.max


class TestTripAttack:
    """Trip Attack (engine.try_trip_attack): a Str save against the maneuver DC or prone."""

    # the target's d20 (it has +0 Str saves) against DC 15, whether it's down or already prone,
    # and whether it ends prone
    @pytest.mark.parametrize(
        "roll, down, prone_before, prone_after",
        [
            (14, False, False, True),  # failed save
            (15, False, False, False),  # made save
            (1, True, False, False),  # a downed target isn't tripped
            (1, False, True, True),  # already prone: stays prone, no second trip
        ],
        ids=["failed-save", "made-save", "down", "already-prone"],
    )
    def test_trip(self, roll: int, down: bool, prone_before: bool, prone_after: bool) -> None:
        """A standing target that fails the save falls prone, and only then is it logged."""
        target = lib.testkit.character(at=(1, 1))
        mara = lib.testkit.foe("Mara", at=(2, 1), trip=True, maneuver_dc=15)
        if down:
            target.hp = 0
        if prone_before:
            target.fx.add("prone")
        battle = lib.testkit.fight(target, mara)
        lib.testkit.d20s(battle, roll)
        lib.engine.try_trip_attack(battle, mara, target)
        assert ("prone" in target.fx) is prone_after
        assert ("Trip Attack" in " ".join(battle.lines)) is (roll == 14)

    def test_no_trip_without_the_maneuver(self) -> None:
        target = lib.testkit.character(at=(1, 1))
        mara = lib.testkit.foe("Mara", at=(2, 1), maneuver_dc=15)
        battle = lib.testkit.fight(target, mara)
        lib.testkit.d20s(battle, 1)
        lib.engine.try_trip_attack(battle, mara, target)
        assert "prone" not in target.fx


class TestBrute:
    """The brute monster brain: how it moves, attacks and picks a target."""
    def test_walks_up_and_attacks(self) -> None:
        thun = lib.testkit.hero(at=(1, 1))
        monster = lib.testkit.foe(at=(6, 1))
        battle = lib.testkit.fight(thun, monster)
        monster.move = 6
        seen = lib.testkit.d20s(battle, 15)
        lib.engine.brute(battle, monster)
        assert battle.dist(monster, thun) == 1
        assert len(seen) == 1

    def test_keeps_its_target_then_takes_the_lowest_ac_in_reach(self) -> None:
        thun, gn = lib.testkit.hero(at=(1, 1)), lib.testkit.hero("G'Norma", (3, 1))
        monster = lib.testkit.foe(at=(2, 1))
        battle = lib.testkit.fight(thun, gn, monster)
        assert lib.engine.pick_target(battle, monster) is gn  # AC 14 before Thun's 17
        monster.target = thun
        assert lib.engine.pick_target(battle, monster) is thun

    @pytest.mark.parametrize("attacks_downed, picked", [(False, "G'Norma"), (True, "Thun")])
    def test_a_downed_character_only_with_attacks_downed(
        self, attacks_downed: bool, picked: str
    ) -> None:
        """A character at 0 HP beside it is its target only with its attacks_downed setting on
        (issue #43); off, it goes for whoever is still standing."""
        thun, gn = lib.testkit.hero(at=(1, 1)), lib.testkit.hero("G'Norma", (8, 8))
        monster = lib.testkit.foe(at=(2, 1), attacks_downed=attacks_downed)
        battle = lib.testkit.fight(thun, gn, monster)
        thun.hp = 0
        target = lib.engine.pick_target(battle, monster)
        assert target is not None and target.name == picked

    def test_a_hit_on_a_downed_character_is_a_failed_death_save(self) -> None:
        thun, gn = lib.testkit.hero(at=(1, 1)), lib.testkit.hero("G'Norma", (8, 8))
        monster = lib.testkit.foe(at=(2, 1), attacks_downed=True)
        battle = lib.testkit.fight(thun, gn, monster)
        thun.hp = 0
        lib.testkit.d20s(battle, 15)
        lib.engine.brute(battle, monster)
        assert thun.ds[1] == 1 and thun.hp == 0


class TestLoading:
    """How a monster is loaded: its speed, its saves and its weapon."""
    def test_a_monster_moves_at_its_fastest_speed(self) -> None:
        assert lib.engine.monster("brass_peryton").data["speed_sq"] == 12  # flies 60 ft
        assert lib.engine.monster("mara_guard").data["speed_sq"] == 6

    def test_its_listed_saves_replace_its_ability_modifiers(self) -> None:
        guard = lib.engine.monster("mara_guard")
        assert (guard.saves["str"], guard.saves["con"]) == (5, 2)

    def test_its_first_attack_with_a_bonus_is_its_weapon(self) -> None:
        claws = lib.engine.monster("ghoul").data["weapon"]
        assert (claws["name"], claws["hit"], claws["dmg"], claws["melee"]) == (
            "Claws",
            4,
            "2d4+2",
            True,
        )


class TestLoop:
    """The fight loop: how a fight ends, initiative order, and batches of fights."""
    def test_the_party_wins_when_every_foe_is_down(self) -> None:
        battle = lib.testkit.fight(lib.testkit.hero(), lib.testkit.foe())
        battle.units[1].hp = 0
        battle.check()
        assert battle.result == "win"

    def test_the_party_loses_when_all_of_them_are_down(self) -> None:
        battle = lib.testkit.fight(lib.testkit.hero(), lib.testkit.foe())
        battle.units[0].hp = 0
        battle.check()
        assert battle.result == "loss"

    def test_her_guards_give_up_when_the_leader_falls(self) -> None:
        battle = lib.testkit.fight(
            lib.testkit.hero(), lib.testkit.foe("Mara", leader=True), lib.testkit.foe("Guard")
        )
        battle.units[1].hp = 0
        battle.check()
        assert battle.result == "win"

    def test_withdraw_when_enough_are_down(self) -> None:
        battle = lib.testkit.fight(
            lib.testkit.hero(), lib.testkit.hero("Blaze"), lib.testkit.foe(), withdraw_at=1
        )
        battle.units[0].hp = 0
        battle.check()
        assert battle.result == "withdrew"

    def test_a_fight_past_the_round_cap_is_a_timeout(self) -> None:
        monster = lib.testkit.foe()
        monster.brain = lambda fight, me: None
        thun = lib.testkit.hero()
        thun.brain = lambda fight, me: None
        battle = lib.testkit.fight(thun, monster, max_rounds=3).run()
        assert (battle.result, battle.round) == ("timeout", 4)

    def test_initiative_goes_highest_first(self) -> None:
        """Turns go in initiative order, highest first."""
        slow, quick = lib.testkit.foe("Slow", init=0, at=(1, 1)), lib.testkit.foe(
            "Quick", init=5, at=(8, 8)
        )
        thun = lib.testkit.hero()
        thun.init = 2
        order = []
        for unit in (slow, quick, thun):
            unit.brain = lambda fight, me: order.append(me.name)
        battle = lib.testkit.fight(thun, slow, quick, max_rounds=1)
        lib.testkit.d20s(battle, 10)
        battle.run()
        assert order == ["Quick", "Thun", "Slow"]

    def test_a_run_logs_from_round_1_to_the_result(self) -> None:
        battle = lib.testkit.fight(
            lib.testkit.hero(), lib.testkit.foe(hp=8, at=(2, 2)), max_rounds=6
        ).run()
        assert battle.result is not None and "-- Round 1" in battle.lines
        assert battle.lines[-1] == f"== {battle.result} after {battle.round} rounds"

    @pytest.mark.parametrize("amount", [1, 29, 30, 31, 500])
    def test_damage_never_takes_hp_below_0(self, amount: int) -> None:
        """However big the hit, a monster's HP ends at 0 or more, and at 0 once it's down."""
        monster = lib.testkit.foe(hp=30)
        lib.testkit.fight(lib.testkit.hero(), monster).hurt(monster, amount, "a hit")
        assert monster.hp == max(0, 30 - amount)

    def test_a_party_starts_fresh(self) -> None:
        """party_units gives every character full hit points and resources, with no death saves."""
        for unit in lib.engine.party_units(2, party.load.PARTY):
            assert (unit.hp, unit.res, unit.ds, unit.dead) == (unit.max, unit.start, [0, 0], False)

    def test_batch_counts_every_fight_repeats_and_is_json(self) -> None:
        def mk() -> tuple[list[lib.engine.Unit], lib.grid.Grid]:
            return (
                [lib.testkit.hero(at=(1, 1)), lib.testkit.foe(at=(4, 4), hp=12)],
                lib.testkit.room(),
            )
        first, second = lib.engine.batch(mk, runs=25, seed=3), lib.engine.batch(mk, runs=25, seed=3)
        assert first == second and json.dumps(first)  # JSON-ready, for an API
        assert (
            sum(first[result] for result in ("win", "loss", "escaped", "withdrew", "timeout")) == 25
        )


class TestFormation:  # Joseph, Dec 23: a party of any size, placed by marching order
    """Placing a party in rows by marching order, and finding open squares."""
    pytestmark = [pytest.mark.grid]

    def test_rows_of_width_from_the_front(self) -> None:
        room_grid = lib.testkit.room()
        assert lib.grid.formation(room_grid, (2, 8), 2, (1, 0), (0, -1), 5) == [
            (2, 8),
            (3, 8),
            (2, 7),
            (3, 7),
            (2, 6),
        ]

    def test_a_square_off_the_floor_moves_to_the_nearest_open_one(self) -> None:
        room_grid = lib.testkit.room(3, 3)  # squares 0 to 2
        # (3, 1) is off the floor
        assert lib.grid.formation(room_grid, (1, 1), 3, (1, 0), (0, -1), 4) == [
            (1, 1),
            (2, 1),
            (2, 0),
            (1, 0),
        ]

    def test_nearest_open_skips_taken_squares(self) -> None:
        room_grid = lib.testkit.room()
        assert lib.grid.nearest_open(room_grid, (4, 4), [(4, 4)]) != (4, 4)
        assert lib.grid.Grid.dist(lib.grid.nearest_open(room_grid, (4, 4), [(4, 4)]), (4, 4)) == 1

    def test_a_full_room(self) -> None:
        room_grid = lib.testkit.room(1, 1)
        with pytest.raises(ValueError):
            lib.grid.nearest_open(room_grid, (0, 0), [(0, 0)])


class TestEvents:
    """What the engine publishes for subscribers to hear (issue 4)."""
    def setup_method(self) -> None:
        self.thun = lib.testkit.hero(at=(1, 1))
        self.foe = lib.testkit.foe(at=(2, 1), ac=15)
        self.fight = lib.testkit.fight(self.thun, self.foe)

    def test_each_square_moved_is_published(self) -> None:
        heard = lib.testkit.listen(self.thun, "moved")
        self.thun.move = 6
        self.fight.walk(self.thun, [(1, 1), (1, 2), (1, 3)])
        assert heard == [
            ("moved", {"from": (1, 1), "to": (1, 2)}),
            ("moved", {"from": (1, 2), "to": (1, 3)}),
        ]

    def test_a_hit_is_published_then_its_damage_and_a_hit_subscriber_can_change_it(self) -> None:
        """A hit goes out before its damage, and resistance listening for "hit" halves the damage
        that's published and taken."""
        heard = lib.testkit.listen(self.foe, "hit", "damage")

        def halve(
            _subscription: lib.events.Subscription,
            _subscriber: lib.events.Subscriber,
            _publisher: lib.events.Publisher,
            _resubscribed: list[lib.events.Subscription],
            data: lib.events.Data,
        ) -> tuple[bool, lib.events.Data]:
            data["damage"] //= 2
            return True, {}

        self.foe.subscribe(lib.events.Subscription(lib.events.Subscriber(), {"hit": halve}))
        lib.testkit.d20s(self.fight, 15)
        lib.testkit.damage(self.fight, 8)
        staff = lib.engine.make_weapon(self.thun.data["melee"], True)
        self.fight.attack(self.thun, self.foe, staff)
        assert [message for message, _data in heard] == ["hit", "damage"]
        assert heard[1][1]["amount"] == 4
        assert self.foe.hp == self.foe.max - 4

    def test_a_superiority_die_joins_the_weapons_own_part(self) -> None:
        """A hit with a superiority die is one part, of the weapon's type: one "hit", then one
        "damage", with both dice in it."""
        heard = lib.testkit.listen(self.foe, "hit", "damage")
        lib.testkit.d20s(self.fight, 15)
        lib.testkit.damage(self.fight, 3)
        staff = lib.engine.make_weapon(self.thun.data["melee"], True)
        self.fight.attack(self.thun, self.foe, staff, extra="1d8")
        assert [message for message, _data in heard] == ["hit", "damage"]
        assert heard[0][1]["type"] == "bludgeoning"
        assert heard[1][1]["amount"] == 6

    def test_dropping_is_published(self) -> None:
        heard = lib.testkit.listen(self.thun, "dropped")
        self.fight.hurt(self.thun, self.thun.hp, "a claw")
        assert [message for message, _data in heard] == ["dropped"]

    def test_no_damage_is_published_for_0(self) -> None:
        heard = lib.testkit.listen(self.foe, "damage")
        self.fight.hurt(self.foe, 0, "a tickle")
        assert not heard

    def test_turn_end_is_published_after_each_turn(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Each unit's "turn_end" goes out right after its turn, before the next unit acts."""
        happened: list[str] = []
        monkeypatch.setattr(self.fight, "turn", lambda unit: happened.append(f"{unit.name} acts"))

        def ends(
            _subscription: lib.events.Subscription,
            subscriber: lib.events.Subscriber,
            _publisher: lib.events.Publisher,
            _resubscribed: list[lib.events.Subscription],
            _data: lib.events.Data,
        ) -> tuple[bool, lib.events.Data]:
            assert isinstance(subscriber, lib.engine.Unit)
            happened.append(f"{subscriber.name} ends")
            return True, {}

        for unit in (self.thun, self.foe):
            unit.subscribe(lib.events.Subscription(unit, {"turn_end": ends}))
        self.fight.run()
        assert happened[:4] in (
            ["Thun acts", "Thun ends", "Foe acts", "Foe ends"],
            ["Foe acts", "Foe ends", "Thun acts", "Thun ends"],
        )

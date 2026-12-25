"""python3 -m pytest banshee/test_banshee.py  (Joseph's rulings for the banshee on the face-stairs,
Room 30, as lineup.py runs it)"""

import collections.abc

import pytest

import banshee.banshee
import lib.engine
import lib.haunts
import lib.settings
import lineup

pytestmark = [pytest.mark.banshee, pytest.mark.room_30, pytest.mark.present]

# the tuned stairs fight (Dec 22), as lineup.py runs it: banshee.SCENE's defaults
STAIRS = lineup.FIGHTS["banshee stairs"].settings


def fight(
    over: lib.settings.JsonObject | None = None, seed: int = 1
) -> tuple[banshee.banshee.Hooked, dict[str, lib.engine.Unit], lib.engine.Unit]:
    cfg, tactics = banshee.banshee.setup({**STAIRS, **(over or {})})
    us, room = banshee.banshee.units(cfg)
    battle = banshee.banshee.Hooked(us, room, tactics, seed=seed, log=True)
    battle.order = list(us)
    battle.round = 3
    by = {unit.name: unit for unit in us}
    return battle, by, by["Mara's Banshee"]


def logs(
    over: lib.settings.JsonObject | None = None,
    seeds: collections.abc.Iterable[int] = range(1, 41),
) -> list[list[str]]:
    return [
        banshee.banshee.one_fight({**STAIRS, **(over or {})}, seed=seed)["log"] for seed in seeds
    ]


# the stairs fight as lineup.py runs it gets the shared checks (../test_fights.py); this is the
# older default
# Accepted until Joseph's refactor (PR #14): one test in this class
@pytest.mark.end_to_end  # pylint: disable-next=too-few-public-methods
class TestSmoke:
    def test_the_default_settings_still_run(self) -> None:
        result = banshee.banshee.one_fight(seed=2)
        assert result["result"] in ("win", "loss", "timeout", "escaped")
        assert result["log"]


class TestWaits:  # Joseph, Dec 23: she waits until the characters are all on the stairs
    """The banshee waits until the characters are all on the stairs before the fight starts."""
    def test_everyone_is_on_the_stairs_when_it_starts(self) -> None:
        battle, by, _ = fight()
        flier = banshee.banshee.SCENE["flier"]
        steps = sorted(unit.pos[0] for unit in battle.units if unit.pc and unit.name != flier)
        assert steps == [1, 2, 3, 4]  # single file on the steps, nobody still up top
        assert all(unit.pos[1] == 0 for unit in battle.units if unit.pc and unit.name != flier)
        assert by[flier].data["flying"]  # Nokka, down in the well with them

    # after earlier fights, only those still standing come down
    def test_whoever_comes_down_in_a_lineup(self) -> None:
        cfg, _ = banshee.banshee.setup(
            {**STAIRS, "party": ["Thun", "G'Norma", "Iver"], "file": ["Thun", "G'Norma", "Iver"]}
        )
        us, _ = banshee.banshee.units(cfg)
        assert sorted(unit.pos for unit in us if unit.pc) == [(1, 0), (2, 0), (3, 0)]

    def test_she_first_acts_in_round_1_with_all_of_them_there(self) -> None:
        for log in logs(seeds=range(1, 11)):
            first = next(index for index, line in enumerate(log) if "Mara's Banshee" in line)
            assert first > log.index("-- Round 1")


class TestNumbers:  # NPCs & Entities, Mara's banshee (Joseph, Dec 21 and 22)
    """Mara's banshee's numbers: her HP and her once-a-day Wail."""
    def test_80_hp(self) -> None:
        assert (fight()[2].hp, fight()[2].max) == (80, 80)

    def test_wail_is_once_a_day(self) -> None:
        """The Wail is once a day: she never wails a second time, even with everyone in earshot."""
        assert not STAIRS.get("wail_recharge", banshee.banshee.SCENE["wail_recharge"])
        for log in logs():
            assert sum("she WAILS" in line for line in log) <= 1
        battle, _, boss = fight()
        boss.turns = 3
        boss.data["wailed"] = True
        battle.tactics["wail_at"] = 1
        banshee.banshee.patterned(battle, boss)
        # with everyone in earshot, she still doesn't wail again
        assert not any("WAILS" in line for line in battle.lines)


class TestScream:  # Joseph, Dec 21 and 22: recharge 6, held until it would roll 3d10
    """The Agonized Scream: held until it would roll 3d10, and recharging on a 6."""
    def setup_method(self) -> None:
        self.fight, self.by, self.banshee = fight()
        self.hearing = [unit for unit in self.fight.units if unit.pc]

    def test_held_until_she_has_lost_60(self) -> None:
        self.banshee.hp = 21
        assert not lib.haunts.agonized_scream(self.fight, self.banshee, self.hearing)
        self.banshee.hp = 20
        assert lib.haunts.agonized_scream(self.fight, self.banshee, self.hearing)
        assert any("AGONIZED SCREAM (3d10)" in line for line in self.fight.lines)

    # at 80 HP she's gone before she has lost 80
    def test_never_more_than_3d10_in_this_fight(self) -> None:
        for log in logs():
            screams = [line for line in log if "AGONIZED SCREAM" in line]
            assert all(line.strip() == "AGONIZED SCREAM (3d10)" for line in screams)

    def test_recharges_on_a_6(self) -> None:
        back = 0
        for _ in range(3000):
            self.banshee.data["scream_ready"] = False
            lib.haunts.agonized_scream(self.fight, self.banshee, [])
            back += self.banshee.data["scream_ready"]
        assert abs(back / 3000 - 1 / 6) <= 0.03


class TestWax:  # Joseph, Dec 22: wax in the ears gives advantage on the save, not immunity
    """Wax in the ears gives advantage on saves against the Wail and the Scream, not immunity."""
    def setup_method(self) -> None:
        self.fight, self.by, self.banshee = fight({"muffled": ["Thun"]})
        self.calls: list[tuple[str, str, int]] = []

    @pytest.fixture(autouse=True)
    def every_save_made(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Every save is made, and noted in self.calls."""
        def save(target: lib.engine.Unit, ab: str, _dc: int, adv: int = 0) -> bool:
            self.calls.append((target.name, ab, adv))
            return True
        monkeypatch.setattr(self.fight, "save", save)

    def test_on_the_wail(self) -> None:
        hp = self.by["Thun"].hp
        self.fight.tactics["wail_at"] = 1
        lib.haunts.banshee(self.fight, self.banshee)
        assert ("Thun", "con", 1) in self.calls
        assert ("Blaze", "con", 0) in self.calls
        assert self.by["Thun"].hp < hp  # still 3d6 on a save

    def test_on_the_scream(self) -> None:
        self.banshee.hp = 20
        lib.haunts.agonized_scream(
            self.fight, self.banshee, [unit for unit in self.fight.units if unit.pc]
        )
        assert ("Thun", "wis", 1) in self.calls
        assert ("Blaze", "wis", 0) in self.calls


class TestFallen:  # Joseph, Dec 22
    """Characters who fall off the stairs: the banshee leaves them alone, and the last flight is a
    safe drop."""
    def setup_method(self) -> None:
        self.fight, self.by, self.banshee = fight()
        self.banshee.turns = 2
        self.banshee.data.update(wailed=True, scream_ready=False)

    @pytest.fixture(autouse=True)
    def every_touch_misses(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(self.fight, "d20", lambda adv=0: 1)

    def drop(self, *names: str) -> None:
        for name in names:
            unit = self.by[name]
            unit.data = dict(unit.data, fallen=True)
            unit.pos = (0, 3)

    def test_she_leaves_the_fallen_alone(self) -> None:
        self.drop("Blaze", "G'Norma", "Nokka", "Iver")
        banshee.banshee.patterned(self.fight, self.banshee)
        # the one still on the steps, though she'd rather hit a ranged one
        assert self.banshee.target is self.by["Thun"]

    def test_unless_told_to_chase_them(self) -> None:
        self.fight.tactics["chase_fallen"] = True
        self.drop("Blaze", "G'Norma", "Nokka", "Iver")
        banshee.banshee.patterned(self.fight, self.banshee)
        assert self.banshee.target is not self.by["Thun"]

    def test_a_fall_from_the_last_flight_does_no_damage(self) -> None:
        for step, hurt in ((1, False), (2, False), (3, True)):
            battle, _, _ = fight({"catch": False})
            unit = next(unit for unit in battle.units if unit.pc and unit.pos == (step, 0))
            hp = unit.hp
            battle.fall(unit, "the quake")
            assert unit.data["fallen"]
            assert (unit.hp < hp) == hurt, f"from step {step}"

    def test_a_healer_on_the_last_flight_jumps_down_unhurt(self) -> None:
        """Blaze, on the last flight, jumps down into the well unhurt to heal Thun, who has
        fallen."""
        # Thun leads, Blaze is second, on the last flight
        battle, by, _ = fight()
        thun = by["Thun"]
        blaze = by["Blaze"]
        thun.hp = 0
        thun.data = dict(thun.data, fallen=True)
        thun.pos = (0, 3)
        hp = blaze.hp
        blaze.brain(battle, blaze)
        assert any("Blaze jumps off the last flight" in line for line in battle.lines)
        assert blaze.hp == hp
        assert blaze.data["in_well"]
        assert thun.hp > 0  # and heals him


# Accepted until Joseph's refactor (PR #14): one test in this class
@pytest.mark.end_to_end  # pylint: disable-next=too-few-public-methods
class TestStandard:  # the Dec 23 standard itself is checked in ../test_fights.py (STANDARDS)
    # about 61% in about 6 rounds
    def test_without_the_belladonna_it_is_the_dec_22_fight(self) -> None:
        result = banshee.banshee.batch({**STAIRS, "belladonna_when": "never"}, runs=1000, seed=11)
        assert 540 <= result["win"] <= 680, result["win"]
        assert 5 <= result["avg_rounds_to_win"] <= 7


class TestBelladonnaDrop:
    """The belladonna on the first turn: the banshee falls to the base of the stairs, and the party
    wins more often."""
    STAIRS = {**STAIRS, "belladonna_when": "first turn"}

    def test_she_falls_and_the_fight_moves_to_the_base(self) -> None:
        log = "\n".join(banshee.banshee.one_fight(self.STAIRS, seed=3)["log"])
        assert "pulls out her belladonna" in log
        assert "reaches the base of the stairs" in log

    @pytest.mark.end_to_end
    def test_drop_helps(self) -> None:
        off = {**self.STAIRS, "belladonna_when": "never"}
        assert (
            banshee.banshee.batch(self.STAIRS, 300, 1)["win"]
            > banshee.banshee.batch(off, 300, 1)["win"]
        )


class TestDropRulings:
    """Joseph's Dec 23 ruling, checked one rule at a time on a fight that's set up but not run."""

    def fight(
        self, **over: object
    ) -> tuple[banshee.banshee.Hooked, lib.engine.Unit, dict[str, lib.engine.Unit]]:
        cfg, tactics = banshee.banshee.setup({**TestBelladonnaDrop.STAIRS, **over})
        battle = banshee.banshee.Hooked(*banshee.banshee.units(cfg), tactics, seed=5, log=True)
        by = {unit.name: unit for unit in battle.units}
        return battle, by["Mara's Banshee"], by

    def test_belladonna_makes_her_solid_and_drops_her_to_the_base(self) -> None:
        """Belladonna makes the banshee solid with no resistances, and drops her to the base of the
        stairs with broken legs, taking up to 2d6."""
        battle, boss, by = self.fight()
        assert boss.data["incorporeal"]
        battle.drop(boss, by["G'Norma"])
        assert not boss.data["incorporeal"]
        assert not boss.data["resist_nonmagical"]
        assert boss.data["resist_words"] == ()
        # the base of the stairs, still Room 30
        assert list(boss.pos) in [list(cell) for cell in banshee.banshee.LANDING]
        assert boss.hp < 80
        assert boss.hp >= 80 - 12  # the fall: 2d6
        # her legs are broken: she can't move
        assert boss.data["speed_sq"] == 0

    def test_no_resistance_once_solid(self) -> None:
        battle, boss, by = self.fight(drop_fall="0")
        battle.drop(boss, by["G'Norma"])
        hp = boss.hp
        battle.hurt(boss, 10, "Thun's quarterstaff")
        assert boss.hp == hp - 10

    def test_without_the_flower_she_still_resists(self) -> None:
        battle, boss, _ = self.fight()
        battle.hurt(boss, 10, "Thun's quarterstaff")
        assert boss.hp == 75

    def test_she_only_touches_whoever_is_beside_her(self) -> None:
        """Once dropped, she touches only someone beside her, and nobody is yet."""
        battle, boss, by = self.fight(drop_fall="0")
        battle.drop(boss, by["G'Norma"])
        boss.turns = 3
        boss.data["wailed"] = True
        battle.tactics = dict(battle.tactics, scream=False)
        hp = {unit.name: unit.hp for unit in battle.units if unit.pc}
        banshee.banshee.patterned(battle, boss)
        # nobody beside her yet: no touch
        assert hp == {unit.name: unit.hp for unit in battle.units if unit.pc}
        assert boss.target is None

    def test_she_leaves_the_fallen_alone_and_touches_who_came_down(self) -> None:
        """At the base of the stairs she leaves a fallen character alone and touches one who came
        down into the well."""
        battle, boss, by = self.fight(drop_fall="0")
        battle.drop(boss, by["G'Norma"])
        boss.turns = 3
        boss.data["wailed"] = True
        battle.tactics = dict(battle.tactics, scream=False)
        fell, came = by["Iver"], by["Thun"]
        spots = [(boss.pos[0] - 1, 3), (boss.pos[0] + 1, 3)]
        fell.pos, came.pos = spots
        fell.data = dict(fell.data, fallen=True)
        came.data = dict(came.data, in_well=True)
        banshee.banshee.patterned(battle, boss)
        assert boss.target is came

    def test_melee_jump_down_from_the_last_flight_unhurt(self) -> None:
        battle, boss, by = self.fight(drop_fall="0")
        battle.drop(boss, by["G'Norma"])
        thun = by["Thun"]
        hp = thun.hp
        thun.move = 0
        thun.brain(battle, thun)
        assert thun.data.get("in_well")
        assert battle.dist(thun, boss) <= 1
        assert thun.hp == hp

    def test_ranged_stay_on_the_steps(self) -> None:
        battle, boss, by = self.fight(drop_fall="0")
        battle.drop(boss, by["G'Norma"])
        iver = by["Iver"]
        at = iver.pos
        iver.brain(battle, iver)
        assert iver.pos == at

    def test_first_turn(self) -> None:
        battle, boss, by = self.fight(belladonna_when="first turn")
        battle.round = 1
        battle.turn(by["G'Norma"])
        assert boss.data.get("solid")

    def test_after_wail(self) -> None:
        battle, boss, by = self.fight(belladonna_when="after wail")
        battle.round = 1
        battle.turn(by["G'Norma"])
        assert boss.data["incorporeal"]
        boss.data["wailed"] = True
        battle.turn(by["G'Norma"])
        assert boss.data.get("solid")

    def test_after_someone_drops_is_the_default(self) -> None:
        """By default G'Norma uses the belladonna only after someone drops; a Wail alone isn't
        enough."""
        assert banshee.banshee.SCENE["belladonna_when"] == "after drop"
        assert "belladonna_when" not in STAIRS
        battle, boss, by = self.fight(belladonna_when="after drop")
        battle.round = 1
        battle.turn(by["G'Norma"])
        assert boss.data["incorporeal"]
        # a Wail alone isn't enough
        boss.data["wailed"] = True
        battle.turn(by["G'Norma"])
        assert boss.data["incorporeal"]
        battle.hurt(by["Iver"], 99, "Corrupting Touch")
        assert not by["Iver"].up
        battle.turn(by["G'Norma"])
        assert boss.data.get("solid")

    def test_never(self) -> None:
        battle, boss, by = self.fight(belladonna_when="never")
        battle.hurt(by["Iver"], 99, "Corrupting Touch")
        boss.data["wailed"] = True
        battle.round = 1
        battle.turn(by["G'Norma"])
        assert boss.data["incorporeal"]

    def test_the_drop_needs_her_within_10_ft(self) -> None:
        battle, boss, by = self.fight(belladonna_when="first turn")
        boss.pos = (boss.pos[0] + 6, boss.pos[1])
        battle.round = 1
        battle.turn(by["G'Norma"])
        assert boss.data["incorporeal"]

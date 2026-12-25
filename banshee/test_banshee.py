"""python3 -m pytest banshee/test_banshee.py  (Joseph's rulings for the banshee on the face-stairs,
Room 30, as lineup.py runs it)"""

import collections.abc

import pytest

import banshee.banshee
import lib.engine
import lib.haunts
import lib.settings
import lib.testkit
import party.load

pytestmark = [pytest.mark.banshee, pytest.mark.room_30, pytest.mark.present]


def line(count: int = 5) -> list[lib.engine.Unit]:
    """Plain characters in marching order, belonging to no real party: the first fights in melee,
    the second can heal and the fourth can fly."""
    roles: list[lib.settings.JsonObject] = [
        {"class": "monk"},
        {"class": "paladin"},
        {},
        {"fly": 20},
        {},
    ]
    pcs = [
        lib.testkit.character(f"Character {index + 1}", **roles[index % len(roles)])
        for index in range(count)
    ]
    pcs[1 % count].res["loh"] = 10
    return pcs


def fight(
    over: lib.settings.JsonObject | None = None,
    seed: int = 1,
    pcs: list[lib.engine.Unit] | None = None,
) -> tuple[banshee.banshee.Hooked, list[lib.engine.Unit], lib.engine.Unit]:
    """The stairs fight set up but not run, in round 3: (the fight, the characters in marching
    order, the banshee)."""
    cfg, tactics = banshee.banshee.setup(over)
    pcs = pcs or line()
    us, room = banshee.banshee.units(cfg, pcs)
    battle = banshee.banshee.Hooked(us, room, tactics, seed=seed, log=True)
    battle.order = list(us)
    battle.round = 3
    her = next(unit for unit in us if unit.data.get("is_banshee"))
    return battle, pcs, her


def logs(
    over: lib.settings.JsonObject | None = None,
    seeds: collections.abc.Iterable[int] = range(1, 41),
) -> list[list[str]]:
    return [banshee.banshee.one_fight(line(), over, seed=seed)["log"] for seed in seeds]


class TestSettings:
    """The fight's settings, checked when they're loaded."""
    def test_a_place_past_the_end_of_the_line_is_nobody(self) -> None:
        pcs = line(3)
        assert banshee.banshee.at_places(pcs, [1, 5]) == [pcs[0]]

    def test_one_banshee_only(self) -> None:
        cfg, _ = banshee.banshee.setup()
        cfg["groups"][0]["monsters"].append(cfg["groups"][0]["monsters"][0])
        with pytest.raises(ValueError, match="one banshee, not 2"):
            banshee.banshee.banshee_unit(cfg)

    def test_a_plain_banshee_has_no_agonized_scream(self) -> None:
        """Any banshee can fight on the stairs; Agonized Scream is Mara's banshee's own."""
        cfg, _ = banshee.banshee.setup()
        entry = dict(cfg["groups"][0]["monsters"][0], monster={"inherits": "monsters/banshee"})
        group = dict(cfg["groups"][0], monsters=[entry])
        _, tactics = banshee.banshee.setup({"groups": [group]})
        assert not tactics["scream"]
        assert banshee.banshee.setup()[1]["scream"]

    def test_a_monster_that_is_no_banshee(self) -> None:
        """A fight whose group holds another kind of monster is refused when it's set up."""
        group = {
            "name": "banshee",
            "monsters": [
                {
                    "monster": {"inherits": "monsters/scarecrow"},
                    "position": {"from": "room", "offset": [0, 1, 0]},
                    "goes_for": "",
                    "wakes": 1,
                }
            ],
        }
        with pytest.raises(ValueError, match="no brain for 'Scarecrow'"):
            banshee.banshee.setup({"groups": [group]})


class TestWaits:  # Joseph, Dec 23: she waits until the characters are all on the stairs
    """The banshee waits until the characters are all on the stairs before the fight starts."""
    def test_everyone_is_on_the_stairs_when_it_starts(self) -> None:
        _, pcs, _ = fight()
        flier = pcs[3]
        steps = [unit.pos for unit in pcs if unit is not flier]
        assert steps == [(1, 0), (2, 0), (3, 0), (4, 0)]  # single file, in marching order
        assert flier.data["flying"]  # down in the well with them

    # after earlier fights, only those still standing come down
    def test_whoever_comes_down_in_a_lineup(self) -> None:
        _, pcs, _ = fight(pcs=line(3))
        assert [unit.pos for unit in pcs] == [(1, 0), (2, 0), (3, 0)]

    def test_she_first_acts_in_round_1_with_all_of_them_there(self) -> None:
        for log in logs(seeds=range(1, 11)):
            first = next(index for index, entry in enumerate(log) if "Mara's Banshee" in entry)
            assert first > log.index("-- Round 1")


class TestWail:  # NPCs & Entities, Mara's banshee (Joseph, Dec 21)
    """Her Wail is once a day: she never wails a second time, even with everyone in earshot."""
    def test_once_in_a_fight(self) -> None:
        for log in logs():
            assert sum("she WAILS" in entry for entry in log) <= 1

    def test_not_again_with_everyone_in_earshot(self) -> None:
        battle, _, her = fight()
        her.turns = 3
        her.data["wailed"] = True
        battle.tactics["wail_at"] = 1
        banshee.banshee.patterned(battle, her)
        assert not any("WAILS" in entry for entry in battle.lines)


class TestScream:  # Joseph, Dec 21 and 22: recharge 6, held until it would roll 3d10
    """The Agonized Scream: held until it would roll 3d10, and recharging on a 6."""
    def setup_method(self) -> None:
        self.fight, self.pcs, self.banshee = fight()

    def test_held_until_she_has_lost_60(self) -> None:
        self.banshee.hp = 21
        assert not lib.haunts.agonized_scream(self.fight, self.banshee, self.pcs)
        self.banshee.hp = 20
        assert lib.haunts.agonized_scream(self.fight, self.banshee, self.pcs)
        assert any("AGONIZED SCREAM (3d10)" in entry for entry in self.fight.lines)

    # at 80 HP she's gone before she has lost 80
    def test_never_more_than_3d10_in_this_fight(self) -> None:
        for log in logs():
            screams = [entry for entry in log if "AGONIZED SCREAM" in entry]
            assert all(entry.strip() == "AGONIZED SCREAM (3d10)" for entry in screams)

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
        self.fight, self.pcs, self.banshee = fight({"muffled": [1]})
        self.calls: list[tuple[str, str, int]] = []

    @pytest.fixture(autouse=True)
    def every_save_made(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Every save is made, and noted in self.calls."""
        def save(target: lib.engine.Unit, ab: str, _dc: int, adv: int = 0) -> bool:
            self.calls.append((target.name, ab, adv))
            return True
        monkeypatch.setattr(self.fight, "save", save)

    def test_on_the_wail(self) -> None:
        waxed, plain = self.pcs[0], self.pcs[1]
        hp = waxed.hp
        self.fight.tactics["wail_at"] = 1
        lib.haunts.banshee(self.fight, self.banshee)
        assert (waxed.name, "con", 1) in self.calls
        assert (plain.name, "con", 0) in self.calls
        assert waxed.hp < hp  # still 3d6 on a save

    def test_on_the_scream(self) -> None:
        self.banshee.hp = 20
        lib.haunts.agonized_scream(self.fight, self.banshee, self.pcs)
        assert (self.pcs[0].name, "wis", 1) in self.calls
        assert (self.pcs[1].name, "wis", 0) in self.calls


class TestFallen:  # Joseph, Dec 22 and 25
    """Characters who fall off the stairs: the banshee still goes after them while they're up,
    leaves them alone at 0 HP, and the last flight is a safe drop."""
    def setup_method(self) -> None:
        self.fight, self.pcs, self.banshee = fight()
        self.banshee.turns = 2
        self.banshee.data.update(wailed=True, scream_ready=False)

    @pytest.fixture(autouse=True)
    def every_touch_misses(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(self.fight, "d20", lambda adv=0: 1)

    @pytest.mark.parametrize(
        ("fallen", "down", "expected"),
        [
            ([], [], 0),
            ([0], [], 0),  # fallen into the well but up: still her pick
            ([], [0], 1),
            ([], [1], 0),
            ([0], [0], 1),  # fallen and at 0 HP: left alone
        ],
    )
    def test_who_she_goes_for(self, fallen: list[int], down: list[int], expected: int) -> None:
        """Everyone attacks from range, with ACs from 10 up, so she'd pick the first unless they're
        at 0 HP; falling off the stairs doesn't spare anyone who's still up."""
        for index, unit in enumerate(self.pcs):
            unit.data = dict(unit.data, **{"class": "sorcerer"})
            unit.ac = 10 + index
        for index in fallen:
            self.pcs[index].data = dict(self.pcs[index].data, fallen=True)
            self.pcs[index].pos = (0, 3)
        for index in down:
            self.pcs[index].hp = 0
        banshee.banshee.patterned(self.fight, self.banshee)
        assert self.banshee.target is self.pcs[expected]

    def test_a_fall_from_the_last_flight_does_no_damage(self) -> None:
        for step, hurt in ((1, False), (2, False), (3, True)):
            battle, pcs, _ = fight({"catch": False})
            unit = next(unit for unit in pcs if unit.pos == (step, 0))
            hp = unit.hp
            battle.fall(unit, "the quake")
            assert unit.data["fallen"]
            assert (unit.hp < hp) == hurt, f"from step {step}"

    def test_a_healer_on_the_last_flight_jumps_down_unhurt(self) -> None:
        """The healer, second in line and so on the last flight, jumps down into the well unhurt
        to the first, who has fallen."""
        battle, pcs, _ = fight()
        first, healer = pcs[0], pcs[1]
        first.hp = 0
        first.data = dict(first.data, fallen=True)
        first.pos = (0, 3)
        hp = healer.hp
        healer.brain(battle, healer)
        assert any(f"{healer.name} jumps off the last flight" in entry for entry in battle.lines)
        assert healer.hp == hp
        assert healer.data["in_well"]
        assert battle.dist(healer, first) <= 1


class TestRanged:  # Joseph, Dec 22
    """She prefers characters who attack from range: anyone but a melee fighter, and a melee
    fighter while they have javelins to throw."""
    def setup_method(self) -> None:
        self.fight, self.pcs, self.banshee = fight()
        self.banshee.turns = 2
        self.banshee.data.update(wailed=True, scream_ready=False)
        for unit in self.pcs[2:]:
            unit.hp = 0
        self.fighter, self.paladin = self.pcs[0], self.pcs[1]

    def test_two_melee_fighters_are_alike(self) -> None:
        self.paladin.ac = self.fighter.ac - 1
        banshee.banshee.patterned(self.fight, self.banshee)
        assert self.banshee.target is self.paladin  # lowest AC

    def test_javelins_make_a_melee_fighter_ranged(self) -> None:
        self.fighter.res["javelins"] = 3
        self.paladin.ac = self.fighter.ac - 1
        banshee.banshee.patterned(self.fight, self.banshee)
        assert self.banshee.target is self.fighter


# Accepted until Joseph's refactor (PR #14): one test in this class
@pytest.mark.end_to_end  # pylint: disable-next=too-few-public-methods
class TestStandard:  # the Dec 23 standard itself is checked in ../test_fights.py (STANDARDS)
    # about 61% in about 6 rounds
    def test_without_the_belladonna_it_is_the_dec_22_fight(self) -> None:
        result = banshee.banshee.batch(
            party.load.PARTY, 2, {"belladonna_when": "never"}, runs=1000, seed=11
        )
        assert 540 <= result["win"] <= 680, result["win"]
        assert 5 <= result["avg_rounds_to_win"] <= 7


class TestBelladonnaDrop:
    """The belladonna on the first turn: the banshee falls to the base of the stairs, and the party
    wins more often."""
    FIRST = {"belladonna_when": "first turn"}

    def test_she_falls_and_the_fight_moves_to_the_base(self) -> None:
        log = "\n".join(banshee.banshee.one_fight(line(), self.FIRST, seed=3)["log"])
        assert "pulls out the belladonna" in log
        assert "reaches the base of the stairs" in log

    @pytest.mark.end_to_end
    def test_drop_helps(self) -> None:
        def wins(over: lib.settings.JsonObject) -> int:
            counts = banshee.banshee.batch(party.load.PARTY, 2, over, 300, 1)
            return int(counts["win"])
        assert wins(self.FIRST) > wins({"belladonna_when": "never"})


class TestDropRulings:
    """Joseph's Dec 23 ruling, checked one rule at a time on a fight that's set up but not run."""

    def fight(
        self, **over: lib.settings.JsonValue
    ) -> tuple[banshee.banshee.Hooked, lib.engine.Unit, list[lib.engine.Unit]]:
        battle, pcs, her = fight({**TestBelladonnaDrop.FIRST, **over}, seed=5)
        battle.round = 1
        return battle, her, pcs

    @staticmethod
    def in_reach(pcs: list[lib.engine.Unit]) -> lib.engine.Unit:
        """A character who can pull out the flower: the third in line, whose turn comes with her in
        reach."""
        return pcs[2]

    def test_belladonna_makes_her_solid_and_drops_her_to_the_base(self) -> None:
        """Belladonna makes the banshee solid with no resistances, and drops her to the base of the
        stairs with broken legs, taking up to 2d6."""
        battle, her, pcs = self.fight()
        assert her.data["incorporeal"]
        hp = her.hp
        battle.drop(her, self.in_reach(pcs))
        assert not her.data["incorporeal"]
        assert not her.data["resist_nonmagical"]
        assert her.data["resist_words"] == ()
        # the base of the stairs, still Room 30
        assert list(her.pos) in [list(cell) for cell in banshee.banshee.LANDING]
        assert hp - 12 <= her.hp < hp  # the fall: 2d6
        # her legs are broken: she can't move
        assert her.data["speed_sq"] == 0

    def test_no_resistance_once_solid(self) -> None:
        battle, her, pcs = self.fight(drop_fall="0")
        battle.drop(her, self.in_reach(pcs))
        hp = her.hp
        battle.hurt(her, 10, "a quarterstaff")
        assert her.hp == hp - 10

    def test_without_the_flower_she_still_resists(self) -> None:
        battle, her, _ = self.fight()
        hp = her.hp
        battle.hurt(her, 10, "a quarterstaff")
        assert her.hp == hp - 5

    def test_she_only_touches_whoever_is_beside_her(self) -> None:
        """Once dropped, she touches only someone beside her, and nobody is yet."""
        battle, her, pcs = self.fight(drop_fall="0")
        battle.drop(her, self.in_reach(pcs))
        her.turns = 3
        her.data["wailed"] = True
        battle.tactics = dict(battle.tactics, scream=False)
        hp = [unit.hp for unit in pcs]
        banshee.banshee.patterned(battle, her)
        # nobody beside her yet: no touch
        assert hp == [unit.hp for unit in pcs]
        assert her.target is None

    def test_she_leaves_the_fallen_at_0_hp_alone_and_touches_who_came_down(self) -> None:
        """At the base of the stairs she leaves a fallen character at 0 HP alone and touches one
        who came down into the well."""
        battle, her, pcs = self.fight(drop_fall="0")
        battle.drop(her, self.in_reach(pcs))
        her.turns = 3
        her.data["wailed"] = True
        battle.tactics = dict(battle.tactics, scream=False)
        fell, came = pcs[4], pcs[0]
        fell.pos, came.pos = (her.pos[0] - 1, 3), (her.pos[0] + 1, 3)
        fell.data = dict(fell.data, fallen=True)
        fell.hp = 0
        came.data = dict(came.data, in_well=True)
        banshee.banshee.patterned(battle, her)
        assert her.target is came

    def test_melee_jump_down_from_the_last_flight_unhurt(self) -> None:
        battle, her, pcs = self.fight(drop_fall="0")
        battle.drop(her, self.in_reach(pcs))
        fighter = pcs[0]
        hp = fighter.hp
        fighter.move = 0
        fighter.brain(battle, fighter)
        assert fighter.data.get("in_well")
        assert battle.dist(fighter, her) <= 1
        assert fighter.hp == hp

    def test_ranged_stay_on_the_steps(self) -> None:
        battle, her, pcs = self.fight(drop_fall="0")
        battle.drop(her, self.in_reach(pcs))
        caster = pcs[4]
        at = caster.pos
        caster.brain(battle, caster)
        assert caster.pos == at

    def test_first_turn(self) -> None:
        battle, her, pcs = self.fight()
        battle.turn(self.in_reach(pcs))
        assert her.data.get("solid")

    def test_any_character_with_her_in_reach(self) -> None:
        """With the belladonna in the party, whoever has her within its 10 ft pulls it out."""
        battle, her, pcs = self.fight()
        battle.turn(pcs[0])
        assert her.data.get("solid")

    def test_not_without_the_belladonna(self) -> None:
        battle, her, pcs = self.fight(belladonna=False)
        for unit in pcs:
            battle.turn(unit)
        assert her.data["incorporeal"]

    def test_after_wail(self) -> None:
        battle, her, pcs = self.fight(belladonna_when="after wail")
        battle.turn(self.in_reach(pcs))
        assert her.data["incorporeal"]
        her.data["wailed"] = True
        battle.turn(self.in_reach(pcs))
        assert her.data.get("solid")

    def test_after_drop(self) -> None:
        """After someone drops: a Wail alone isn't enough."""
        battle, her, pcs = self.fight(belladonna_when="after drop")
        puller = self.in_reach(pcs)
        battle.turn(puller)
        assert her.data["incorporeal"]
        her.data["wailed"] = True
        battle.turn(puller)
        assert her.data["incorporeal"]
        battle.hurt(pcs[4], 99, "Corrupting Touch")
        assert not pcs[4].up
        battle.turn(puller)
        assert her.data.get("solid")

    def test_never(self) -> None:
        battle, her, pcs = self.fight(belladonna_when="never")
        battle.hurt(pcs[4], 99, "Corrupting Touch")
        her.data["wailed"] = True
        battle.turn(self.in_reach(pcs))
        assert her.data["incorporeal"]

    def test_the_drop_needs_her_within_10_ft(self) -> None:
        battle, her, pcs = self.fight()
        her.pos = (her.pos[0] + 6, her.pos[1])
        battle.turn(self.in_reach(pcs))
        assert her.data["incorporeal"]

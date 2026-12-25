"""python3 -m pytest test_fights.py   (one fight: -m ghouls; the checks for all of them: -m shared)
Checks every fight in lineup.py gets, set up the way lineup.py runs it. A new fight gets them all by
being added to lineup.FIGHTS and a line with its labels to FIGHTS below; nothing here needs copying.

Every fight, through lineup.py (so the golem and the peryton too, on their own engines):
- seeded lineup runs repeat, and every fight is counted under exactly one result
- the party comes out with no one below 0 HP or over their maximum and no resource below 0
- the fight still runs with one character missing (as after a death earlier in a lineup), and its
  log starts it

The fights on lib/engine.py, as each sim runs on a fresh party:
- seeded runs repeat, and every fight is counted under exactly one result
- the log starts at round 1 and ends with the result
- monsters start at full HP, and full means the stat block's maximum, unless Joseph said otherwise
  (HP_RULINGS)
- the party starts fresh; nobody ends a fight below 0 HP, over their maximum or with resources
  below 0
- no fight runs past the round cap without being called a timeout
- each sim's api.simulate gives the same answers as its batch and one_fight
- the tuned fights still give about what Joseph's picks gave when he chose them (STANDARDS:
  results, not targets)
"""

import collections.abc
import os
import random
import types
import typing

import pytest

import lib.engine
import lib.settings
import lineup
import party.load

# whole fights, so they run after the other tests (Joseph, issue #12)
pytestmark = [pytest.mark.end_to_end]

HERE = os.path.dirname(os.path.abspath(__file__))

RESULTS = ("win", "loss", "escaped", "withdrew", "timeout", "fled")
LINEUP_RESULTS = ("win", "fled", "loss", "retreat", "timeout", "other")
ALL = list(lineup.FIGHTS)
RUNS = [name for name in ALL if name not in lineup.OWN_ENGINE]  # on lib/engine.py

# Monsters that don't start at their stat block's maximum HP, and why. Joseph: "monsters are at full
# HP, unless I say otherwise." A fight on the settings keeps its own in its monsters' changes (the
# bedroom's scarecrows at 48: Joseph, Dec 22), and its monsters' HP already come with them.
# Fights whose folder's api.py runs another of the folder's sims, so the api check doesn't apply
API_SERVES_ANOTHER_MODULE = {"tower": "mara/api.py serves mara.py, not armor.py"}
HP_RULINGS = {
    ("gremlins stronger", "Gremlin"): (21, "back stronger once: +5 HP for each return"),
    ("gallery", "the warden"): (
        41,
        "its life is its seals and crystal: 12, 12 and 17 (Joseph, Dec 23)",
    ),
}


class Standard(typing.TypedDict):
    """What a tuned fight gave when Joseph picked it: a band of wins in 1000 fights, at most so many
    deaths, a band of rounds to win, and why."""
    wins: tuple[int, int]
    deaths_at_most: typing.NotRequired[int]
    rounds: typing.NotRequired[tuple[int, int]]
    why: str


# The results of the settings Joseph picked for the tuned fights, so a change that moves them by
# accident shows. Not targets he set: each "why" is what his pick gave when he chose it. 1000 fights
# at seed 11 on a fresh party, with lineup.py's settings. Bands are wide on purpose; move them when
# a fight is retuned.
STANDARDS: dict[str, Standard] = {
    "gallery": {
        "wins": (950, 1000),
        "deaths_at_most": 250,
        "why": (
            "Joseph's Dec 23 pick (3 heads, seals and crystal 12, 12 and 17) gave 97.5% wins, 0.15"
            " deaths; with staggering, about 97.8% and 0.13"
        ),
    },
    "spirits": {
        "wins": (930, 1000),
        "deaths_at_most": 300,
        "why": (
            "Joseph's Dec 22 pick gave 96% wins, 0.20 deaths; the Dec 23 pincer gives 96.4% and"
            " 0.20"
        ),
    },
    "banshee stairs": {
        "wins": (610, 750),
        "rounds": (4, 6),
        "why": (
            "Joseph's Dec 22 pick with his Dec 23 default (belladonna after someone drops) gave"
            " about 68% in about 5 rounds"
        ),
    },
}


def module(name: str) -> types.ModuleType:
    folder, modname = lineup.FIGHTS[name][:2]
    assert folder is not None and modname is not None, f"{name} runs on its own engine"
    return lineup.load_module(folder, modname)


def settings(name: str) -> lib.settings.JsonObject:
    return dict(lineup.FIGHTS[name][2])


def batch(name: str, runs: int, seed: int) -> lib.settings.JsonObject:
    """The fight's own batch(). A fight on the settings (its module has FIGHT) is given the party
    when it's run: lineup.py's, at level 2."""
    sim = module(name)
    counts: lib.settings.JsonObject = (
        sim.batch(party.load.PARTY, 2, settings(name), runs, seed)
        if getattr(sim, "FIGHT", None)
        else sim.batch(settings(name), runs, seed)
    )
    return counts


def one_fight(name: str, seed: int) -> lib.settings.JsonObject:
    sim = module(name)
    outcome: lib.settings.JsonObject
    if getattr(sim, "FIGHT", None):
        outcome = sim.one_fight(lib.engine.party_units(2, party.load.PARTY), settings(name), seed)
    else:
        outcome = sim.one_fight(settings(name), seed=seed)
    return outcome


def start(name: str, seed: int = 1) -> lib.engine.Fight:
    """The fight as lineup.py sets it up on a fresh party, not yet run (a fight on
    lib/engine.py)."""
    party_state = lineup.Party(2)
    fight = lineup.make_fight(name, {}, party_state, random.Random(seed))
    assert isinstance(fight, lib.engine.Fight), f"{name} runs on its own engine"
    return fight


def everyone(fight: lib.engine.Fight) -> list[lib.engine.Unit]:
    """Everyone in the fight, including those who come in later (ghoul reserves, toys still
    waking)."""
    return (
        list(fight.units)
        + list(getattr(fight, "reserves", []))
        + list(getattr(fight.grid, "late", []))
    )


# every lineup fight, with its labels written out (so -m ghoul or -m room_22 picks its checks)
FIGHTS = [
    pytest.param(
        "gallery",
        marks=[
            pytest.mark.shared,
            pytest.mark.warden,
            pytest.mark.deaths_head,
            pytest.mark.room_4,
            pytest.mark.present,
        ],
    ),
    pytest.param(
        "gremlins",
        marks=[pytest.mark.shared, pytest.mark.gremlin, pytest.mark.room_27, pytest.mark.present],
    ),
    pytest.param(
        "gremlins stronger",
        marks=[pytest.mark.shared, pytest.mark.gremlin, pytest.mark.room_27, pytest.mark.present],
    ),
    pytest.param(
        "ghouls",
        marks=[pytest.mark.shared, pytest.mark.ghoul, pytest.mark.room_22, pytest.mark.present],
    ),
    pytest.param(
        "scullery",
        marks=[
            pytest.mark.shared,
            pytest.mark.mother_scullery,
            pytest.mark.room_10,
            pytest.mark.present,
        ],
    ),
    pytest.param(
        "spirits",
        marks=[
            pytest.mark.shared,
            pytest.mark.carrionette,
            pytest.mark.scarecrow,
            pytest.mark.room_23,
            pytest.mark.present,
        ],
    ),
    pytest.param(
        "iago",
        marks=[pytest.mark.shared, pytest.mark.iago, pytest.mark.grounds, pytest.mark.present],
    ),
    pytest.param(
        "banshee stairs",
        marks=[pytest.mark.shared, pytest.mark.banshee, pytest.mark.room_30, pytest.mark.present],
    ),
    pytest.param(
        "breakfast",
        marks=[
            pytest.mark.shared,
            pytest.mark.mara,
            pytest.mark.mara_guard,
            pytest.mark.room_15,
            pytest.mark.present,
        ],
    ),
    pytest.param(
        "tower",
        marks=[pytest.mark.shared, pytest.mark.mara, pytest.mark.room_26, pytest.mark.present],
    ),
    pytest.param(
        "golem",
        marks=[pytest.mark.shared, pytest.mark.golem, pytest.mark.room_31, pytest.mark.present],
    ),
    pytest.param(
        "peryton foyer",
        marks=[pytest.mark.shared, pytest.mark.peryton, pytest.mark.room_2, pytest.mark.present],
    ),
    pytest.param(
        "peryton tower",
        marks=[pytest.mark.shared, pytest.mark.peryton, pytest.mark.room_5a, pytest.mark.present],
    ),
]


def each(names: collections.abc.Collection[str]) -> list[object]:
    """The fights in names, as their pytest parameters from FIGHTS."""
    return [param for param in FIGHTS if param.values[0] in names]


@pytest.fixture(name="ready")
def ready_fixture(fight: str) -> lib.engine.Fight:
    """The fight as lineup.py sets it up on a fresh party, not yet run."""
    return start(fight)


@pytest.mark.parametrize("fight", each(ALL))
class TestLineupChecks:
    """Checks for every fight, run through lineup.py."""

    def test_lineup_runs_repeat(self, fight: str) -> None:
        assert lineup.runs(fight, count=12, seed=3)[1] == lineup.runs(fight, count=12, seed=3)[1]

    def test_lineup_counts_every_fight_once(self, fight: str) -> None:
        totals = lineup.runs(fight, count=12, seed=4)[1][0]
        assert sum(totals[result] for result in LINEUP_RESULTS) == totals["reached"], totals

    def test_party_comes_out_within_bounds(self, fight: str) -> None:
        for seed in range(1, 7):
            party_state = lineup.Party(2)
            result = lineup.run_fight(fight, {}, party_state, random.Random(seed))[0]
            assert result in LINEUP_RESULTS + RESULTS
            for name, pc in party_state.pcs.items():
                assert 0 <= pc["hp"] <= pc["max"], f"seed {seed}: {name} at {pc['hp']}/{pc['max']}"
                assert all(
                    amount >= 0 for amount in pc["res"].values()
                ), f"seed {seed}: {name} {pc['res']}"

    def test_runs_with_one_character_missing(self, fight: str) -> None:
        party_state = lineup.Party(2)
        party_state.pcs["Iver"]["dead"] = True
        result, battle, _ = lineup.run_fight(fight, {}, party_state, random.Random(2))
        assert result in LINEUP_RESULTS + RESULTS
        if battle is not None:
            assert "Iver" not in [unit.name for unit in battle.units if unit.pc]

    def test_lineup_log(self, fight: str) -> None:
        log = lineup.one_log(fight, seed=2).splitlines()
        assert log[0].startswith("=== ")
        assert len(log) > 1


@pytest.mark.parametrize("fight", each(RUNS))
class TestEngineChecks:
    """Checks for the fights on lib/engine.py."""

    def test_seeded_runs_repeat(self, fight: str) -> None:
        first, second = batch(fight, 30, 3), batch(fight, 30, 3)
        assert first == second
        assert first["fights"] == 30

    def test_every_fight_has_one_result(self, fight: str) -> None:
        counts = batch(fight, 40, 5)
        assert sum(counts.get(key, 0) for key in RESULTS) == counts["fights"], {
            key: counts.get(key) for key in RESULTS
        }

    def test_log_starts_at_round_1_and_ends_with_the_result(self, fight: str) -> None:
        outcome = one_fight(fight, 2)
        assert outcome["result"] in RESULTS
        assert "-- Round 1" in outcome["log"]
        assert outcome["log"][-1] == f"== {outcome['result']} after {outcome['rounds']} rounds"

    def test_monsters_start_at_full_hp(self, fight: str, ready: lib.engine.Fight) -> None:
        """Every monster starts at full HP, and its maximum is its stat block's HP unless HP_RULINGS
        gives another."""
        for unit in everyone(ready):
            if unit.pc or unit.side == "captive":
                continue
            assert unit.hp == unit.max, f"{unit.name} starts hurt"
            ruling = next(
                (
                    value
                    for (where, who), value in HP_RULINGS.items()
                    if where == fight and unit.name.startswith(who)
                ),
                None,
            )
            want, why = ruling if ruling else (unit.data["hp"], "its stat block's HP")
            assert unit.max == want, f"{unit.name}: {why}"

    def test_party_starts_fresh(self, ready: lib.engine.Fight) -> None:
        for unit in ready.units:
            if not unit.pc: continue  # noqa: E701  # pylint: disable=multiple-statements
            assert unit.hp == unit.max, unit.name
            assert unit.res == unit.start, unit.name
            assert (unit.ds, unit.dead) == ([0, 0], False), unit.name

    def test_nothing_goes_below_zero_or_over_full(self, fight: str) -> None:
        """Over eight seeds, nobody ends below 0 or above full hit points, no resource goes below 0,
        and the dead are at 0 hit points."""
        for seed in range(1, 9):
            battle = start(fight, seed).run()
            for unit in everyone(battle):
                assert (
                    0 <= unit.hp <= unit.max
                ), f"seed {seed}: {unit.name} ends at {unit.hp}/{unit.max}"
                assert all(
                    amount >= 0 for amount in unit.res.values()
                ), f"seed {seed}: {unit.name} {unit.res}"
                if unit.dead:
                    assert unit.hp == 0, f"seed {seed}: {unit.name} is dead with HP"

    def test_round_cap(self, fight: str) -> None:
        for seed in range(1, 9):
            battle = start(fight, seed).run()
            if battle.result == "timeout":
                assert battle.round == battle.tactics["max_rounds"] + 1
            else:
                assert battle.round <= battle.tactics["max_rounds"]

    def test_api_matches_batch_and_one_fight(self, fight: str) -> None:
        folder = lineup.FIGHTS[fight][0]
        if fight in API_SERVES_ANOTHER_MODULE:
            pytest.skip(API_SERVES_ANOTHER_MODULE[fight])
        assert folder is not None, f"{fight} runs on its own engine"
        api = lineup.load_module(folder, "api")
        over = settings(fight)
        assert api.simulate({"overrides": over, "fights": 20, "seed": 4}) == batch(fight, 20, 4)
        assert api.simulate({"overrides": over, "seed": 4, "log": True}) == one_fight(fight, 4)


@pytest.mark.parametrize("fight", each(STANDARDS))
def test_near_what_joseph_picked(fight: str) -> None:
    """A tuned fight still gives about what Joseph's pick gave (only the fights he has tuned are
    listed)."""
    standard = STANDARDS[fight]
    counts = batch(fight, 1000, 11)
    lo, hi = standard["wins"]
    assert lo <= counts["win"] <= hi, f"{counts['win']} wins in 1000 ({standard['why']})"
    if "deaths_at_most" in standard:
        assert counts["pc_deaths"] <= standard["deaths_at_most"], standard["why"]
    if "rounds" in standard:
        lo, hi = standard["rounds"]
        assert (
            lo <= counts["avg_rounds_to_win"] <= hi
        ), f"{counts['avg_rounds_to_win']} rounds ({standard['why']})"


class TestRegistry:
    pytestmark = [pytest.mark.shared, pytest.mark.lineup]

    def test_every_lineup_fight_is_listed_once(self) -> None:
        names = [str(param.values[0]) for param in FIGHTS]
        assert sorted(names) == sorted(lineup.FIGHTS)

    def test_rulings_and_standards_name_real_fights(self) -> None:
        assert not {name for name, _ in HP_RULINGS} - set(RUNS)
        assert not set(STANDARDS) - set(RUNS)

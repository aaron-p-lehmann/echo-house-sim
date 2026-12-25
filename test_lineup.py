"""python3 -m pytest test_lineup.py   (lineup.py: fights in a row, rests, carrying the party over)

Joseph, PR #21: lineup.py's own rules are tested on one small test fight, not on every real fight.
The fight here is the party against two plain foes in a small room, in a stand-in module that
lineup.FIGHTS points to for the test.
"""

import collections.abc
import random
import types

import pytest

import lib.engine
import lib.settings
import lib.testkit
import lineup

pytestmark = [pytest.mark.lineup]

# what lineup.run_fight can return as a result
RESULTS = ("win", "loss", "escaped", "withdrew", "timeout", "fled")
# the counts a lineup keeps for each fight that has to add up to how often it was reached
OUTCOMES = ("win", "fled", "loss", "retreat", "timeout", "other")


def place(units: list[lib.engine.Unit]) -> tuple[list[lib.engine.Unit], lib.grid.Grid]:
    """The characters down the left wall and two plain foes across the room."""
    for row, unit in enumerate(units):
        unit.pos = (0, row)
    foes = [lib.testkit.foe("Foe 1", at=(6, 1), hp=15), lib.testkit.foe("Foe 2", at=(6, 3), hp=15)]
    return units + foes, lib.testkit.room()


def setup(over: lib.settings.JsonObject) -> tuple[lib.settings.JsonObject, lib.engine.Tactics]:
    return dict(over), {"max_rounds": 8}


def older_style() -> types.ModuleType:
    """A fight module in the older style: setup is given the party's names and level."""
    module = types.ModuleType("older_style_fight")
    module.setup = setup  # type: ignore[attr-defined]
    module.units = lambda cfg: place(  # type: ignore[attr-defined]
        lib.engine.party_units(cfg["level"], cfg["party"])
    )
    return module


def on_settings() -> types.ModuleType:
    """A fight module on the settings (it has FIGHT): the party is given when it's run."""
    module = types.ModuleType("settings_fight")
    module.FIGHT = "test"  # type: ignore[attr-defined]
    module.setup = setup  # type: ignore[attr-defined]
    module.units = lambda cfg, party: place(party)  # type: ignore[attr-defined]
    return module


@pytest.fixture(name="small", params=[older_style, on_settings], ids=["older-style", "settings"])
def small_fixture(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> str:
    """The small fight's name in lineup.FIGHTS, for this test only, in each style of module."""
    make_module: collections.abc.Callable[[], types.ModuleType] = request.param
    fight = lineup.LineupFight(make_module(), {}, "Small fight", lib.engine.Fight)
    monkeypatch.setitem(lineup.FIGHTS, "small", fight)
    return "small"


def test_runs_repeat_and_count_each_fight_once(small: str) -> None:
    """Seeded runs of a lineup repeat, and each fight is counted under exactly one outcome every
    time it's reached."""
    first = lineup.runs(f"{small}, short rest, {small}", count=10, seed=3)
    assert first == lineup.runs(f"{small}, short rest, {small}", count=10, seed=3)
    _, tally, _ = first
    for totals in tally.values():
        assert sum(totals[outcome] for outcome in OUTCOMES) == totals["reached"], totals


def test_the_party_comes_in_as_it_left_the_last_fight(small: str) -> None:
    """A character's hit points and resources between fights are what they start the next one
    with."""
    party_state = lineup.Party(2)
    party_state.pcs["Thun"]["hp"] = 5
    party_state.pcs["Thun"]["res"]["potion"] = 0
    battle = lineup.make_fight(small, {}, party_state, random.Random(1))
    assert isinstance(battle, lib.engine.Fight)
    thun = next(unit for unit in battle.units if unit.name == "Thun")
    assert (thun.hp, thun.res["potion"], thun.start["potion"]) == (5, 0, 0)


@pytest.mark.parametrize("how", ["dead", "at 0"])
def test_a_character_who_is_down_sits_out(small: str, how: str) -> None:
    """A character who died, or is still at 0 hit points, isn't in the next fight."""
    party_state = lineup.Party(2)
    if how == "dead":
        party_state.pcs["Iver"]["dead"] = True
    else:
        party_state.pcs["Iver"]["hp"] = 0
    result, battle, _ = lineup.run_fight(small, {}, party_state, random.Random(2))
    assert result in RESULTS and battle is not None
    assert "Iver" not in [unit.name for unit in battle.units if unit.pc]


def test_no_one_ready_is_a_loss(small: str) -> None:
    party_state = lineup.Party(2)
    for pc in party_state.pcs.values():
        pc["dead"] = True
    assert lineup.run_fight(small, {}, party_state, random.Random(1)) == ("loss", None, {})


def test_take_keeps_hit_points_at_0_or_more_and_the_dead_dead() -> None:
    """After a fight, the party keeps each character's hit points (never below 0), maximum and
    resources, and a character who died stays dead."""
    party_state = lineup.Party(2)
    thun = lib.engine.party_units(2, ["Thun"])[0]
    thun.hp, thun.dead = -4, True
    party_state.take([thun])
    pc = party_state.pcs["Thun"]
    assert (pc["hp"], pc["dead"]) == (0, True)
    thun.hp, thun.dead = 7, False
    party_state.take([thun])
    assert (pc["hp"], pc["dead"]) == (7, True)


def test_log_starts_each_fight(small: str) -> None:
    log = lineup.one_log(f"{small}, long rest, {small}", seed=2)
    assert log.startswith("=== Small fight") and "Round 1" in log


def test_bad_name() -> None:
    with pytest.raises(SystemExit):
        lineup.parse("gallery, nap")


# Each runs a real fight, since it tests the code that runs a fight on its own engine through
# lineup.py (PerytonFight, run_golem), not the fight.
@pytest.mark.end_to_end
@pytest.mark.parametrize("name", ["peryton foyer", "golem"])
def test_a_fight_on_its_own_engine_runs_through_lineup(name: str) -> None:
    assert lineup.run_fight(name, {}, lineup.Party(2), random.Random(2))[0] in OUTCOMES + RESULTS

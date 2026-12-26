"""python3 -m pytest test_fights.py   (the tuned fights: -m mara_banshee and so on)

The tuned fights still give about what Joseph's picks gave when he chose them (STANDARDS: results,
not targets). These run whole fights, so they're end-to-end. The engine's own rules are tested once,
in lib/test_engine.py, and lineup.py's in test_lineup.py, each on a small test fight (Joseph,
PR #21).
"""

import typing

import pytest

import lib.settings
import lineup
import party.load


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
    "ghouls": {
        "wins": (910, 990),
        "deaths_at_most": 350,
        "why": (
            "Joseph's Dec 25 pick (6 paralyzing ghouls, 3 and 3 on round 2, avoiding elves and"
            " going for casters, no painting) gave 94.7% wins, 0.22 deaths"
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
    "mara banshee": {
        "wins": (480, 640),
        "rounds": (5, 7),
        "why": (
            "Joseph's Dec 22 pick gave about 61% in about 6 rounds; with no belladonna by default,"
            " the fallen still targets while they're up and her touch at 3d6 + 2 (Dec 25), about"
            " 56% in about 6"
        ),
    },
}


# the tuned fights, with their labels written out (so -m mara_banshee or -m room_30 picks its check)
TUNED = [
    pytest.param(
        "ghouls",
        marks=[pytest.mark.ghoul, pytest.mark.room_22, pytest.mark.present],
    ),
    pytest.param(
        "gallery",
        marks=[
            pytest.mark.warden,
            pytest.mark.deaths_head,
            pytest.mark.room_4,
            pytest.mark.present,
        ],
    ),
    pytest.param(
        "spirits",
        marks=[
            pytest.mark.carrionette,
            pytest.mark.scarecrow,
            pytest.mark.room_23,
            pytest.mark.present,
        ],
    ),
    pytest.param(
        "mara banshee", marks=[pytest.mark.mara_banshee, pytest.mark.room_30, pytest.mark.present]
    ),
]


def batch(name: str, runs: int, seed: int) -> lib.settings.JsonObject:
    """The fight's own batch(), with lineup.py's settings for it. A fight on the settings (its
    module has FIGHT) is given the party when it's run: lineup.py's, at level 2."""
    entry = lineup.FIGHTS[name]
    sim = entry.module
    assert sim is not None, f"{name} runs on its own engine"
    counts: lib.settings.JsonObject = (
        sim.batch(party.load.PARTY, 2, dict(entry.settings), runs, seed)
        if getattr(sim, "FIGHT", None)
        else sim.batch(dict(entry.settings), runs, seed)
    )
    return counts


# whole fights run, so it runs after the other tests (Joseph, issue #12)
@pytest.mark.end_to_end
@pytest.mark.parametrize("fight", TUNED)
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


@pytest.mark.lineup
def test_every_tuned_fight_is_a_lineup_fight() -> None:
    assert sorted(str(param.values[0]) for param in TUNED) == sorted(STANDARDS)
    assert not set(STANDARDS) - set(lineup.FIGHTS)

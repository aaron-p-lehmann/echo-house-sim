"""The level builder (build_parties.py)."""

import json

import pytest

import lib.settings
import party.build_parties

pytestmark = [pytest.mark.golem, pytest.mark.room_31, pytest.mark.present]


def char(name: str) -> lib.settings.JsonObject:
    character: lib.settings.JsonObject = json.loads(
        (party.build_parties.ROOT / "characters" / f"{name}.json").read_text()
    )
    character["file"] = name
    return character


@pytest.mark.parametrize(
    "name, per_level", [("thun", 10), ("blaze", 13), ("g'norma", 12), ("nokka", 11), ("fauna", 10)]
)
def test_max_hp_house_rule(name: str, per_level: int) -> None:
    character = char(name)
    assert party.build_parties.build(character, 10)["hp"] == character["base"]["hp"] + 8 * per_level


@pytest.mark.parametrize("level, bonus", [(2, 0), (4, 0), (5, 1), (8, 1), (9, 2), (10, 2)])
def test_proficiency_grows(level: int, bonus: int) -> None:
    thun = party.build_parties.build(char("thun"), level)
    assert thun["melee"]["hit"] == 6 + bonus
    assert thun["saves"]["dex"] == 6 + bonus and thun["saves"]["wis"] == 3  # not proficient in Wis
    assert thun["acrobatics"] == 6 + bonus


def test_monk_by_level() -> None:
    assert party.build_parties.build(char("thun"), 4)["features"]["slow_fall"]
    t5 = party.build_parties.build(char("thun"), 5)
    assert (
        t5["ki"] == 5 and t5["bonus_attack"]["dmg"] == "1d6+4" and t5["features"]["stunning_strike"]
    )
    assert t5["pools"]["ki"]["costs"]["stunning_strike"] == 1
    assert party.build_parties.build(char("thun"), 10)["speed"] == 50
    assert party.build_parties.build(char("thun"), 3)["ranged"]["name"] == "Radiant Sun Bolt"


def test_paladin_by_level() -> None:
    blaze = party.build_parties.build(char("blaze"), 6)
    assert (
        blaze["lay_on_hands"] == 30
        and blaze["features"]["aura_of_protection"]
        and blaze["slots_2nd"] == 2
    )
    assert blaze["subclass"] is None  # not chosen yet


@pytest.mark.parametrize("level, athletics", [(2, 0), (5, 0), (9, 1)])
def test_bard_jack_of_all_trades(level: int, athletics: int) -> None:
    # Str -1 plus half her proficiency bonus, rounded down
    assert party.build_parties.build(char("g'norma"), level)["athletics"] == athletics


def test_ability_score_increase_moves_what_it_feeds() -> None:
    base = party.build_parties.party(6)["Thun"]
    up = party.build_parties.party(6, {"thun": {"asi": {"4": {"dex": 2}}}})["Thun"]
    assert up["ac"] == base["ac"] + 1 and up["melee"]["hit"] == base["melee"]["hit"] + 1
    assert up["saves"]["dex"] == base["saves"]["dex"] + 1
    # not yet
    assert (
        party.build_parties.party(3, {"thun": {"asi": {"4": {"dex": 2}}}})["Thun"]["ac"]
        == party.build_parties.party(3)["Thun"]["ac"]
    )


def test_battle_smith_uses_int_for_weapons() -> None:
    nokka = party.build_parties.party(
        6, {"nokka": {"subclass": "battle_smith", "asi": {"4": {"int": 2}}}}
    )["Nokka"]
    assert nokka["ranged"]["hit"] == party.build_parties.party(6)["Nokka"]["ranged"]["hit"] + 1

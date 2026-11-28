"""The level builder (build_parties.py)."""
import json

import pytest

from build_parties import ROOT, build


def char(name):
    c = json.loads((ROOT / "characters" / f"{name}.json").read_text())
    c["file"] = name
    return c


@pytest.mark.parametrize("name, per_level", [("thun", 10), ("blaze", 13), ("gnorma", 12), ("nokka", 11), ("fauna", 10)])
def test_max_hp_house_rule(name, per_level):
    c = char(name)
    assert build(c, 10)["hp"] == c["base"]["hp"] + 8 * per_level


@pytest.mark.parametrize("level, bonus", [(2, 0), (4, 0), (5, 1), (8, 1), (9, 2), (10, 2)])
def test_proficiency_grows(level, bonus):
    t = build(char("thun"), level)
    assert t["melee"]["hit"] == 6 + bonus
    assert t["saves"]["dex"] == 6 + bonus and t["saves"]["wis"] == 3   # not proficient in Wis
    assert t["acrobatics"] == 6 + bonus


def test_monk_by_level():
    assert build(char("thun"), 4)["features"]["slow_fall"]
    t5 = build(char("thun"), 5)
    assert t5["ki"] == 5 and t5["bonus_attack"]["dmg"] == "1d6+4" and t5["features"]["stunning_strike"]
    assert t5["pools"]["ki"]["costs"]["stunning_strike"] == 1
    assert build(char("thun"), 10)["speed"] == 50
    assert build(char("thun"), 3)["sun_bolt"]["name"] == "Radiant Sun Bolt"


def test_paladin_by_level():
    b = build(char("blaze"), 6)
    assert b["lay_on_hands"] == 30 and b["features"]["aura_of_protection"] and b["slots_2nd"] == 2
    assert b["subclass"] is None                       # not chosen yet


@pytest.mark.parametrize("level, athletics", [(2, 0), (5, 0), (9, 1)])
def test_bard_jack_of_all_trades(level, athletics):
    # Str -1 plus half her proficiency bonus, rounded down
    assert build(char("gnorma"), level)["athletics"] == athletics

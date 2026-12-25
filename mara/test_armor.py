"""python3 -m pytest mara/test_armor.py  (Mara's body in the Tower Chamber: how the fight builds
her, the pentagram, the shaft and Iago from its settings)"""

import pytest

import lib.engine
import lib.settings
import lib.testkit
import mara.armor

pytestmark = [pytest.mark.mara, pytest.mark.room_26, pytest.mark.present]


def built(
    changes: lib.settings.JsonObject | None = None,
) -> tuple[lib.settings.JsonObject, list[lib.engine.Unit], lib.grid.Grid]:
    cfg, _ = mara.armor.setup(changes)
    us, room = mara.armor.units(cfg, lib.testkit.party(4))
    return cfg, us, room


def body(us: list[lib.engine.Unit]) -> lib.engine.Unit:
    return next(unit for unit in us if unit.side == "foes")


def test_the_pentagram_holds_her_to_its_squares_unless_she_is_freed() -> None:
    cfg, us, _ = built()
    assert body(us).data["held_to"] == {tuple(cell) for cell in cfg["pentagram"]}
    assert "held_to" not in body(built({"held": False})[1]).data


def test_she_has_her_crossbow_for_when_nobody_is_in_reach() -> None:
    crossbow = body(built()[1]).data["crossbow"]
    assert not crossbow["melee"] and crossbow["dmg"]


def test_the_room_takes_in_the_bottom_of_the_shaft() -> None:
    cfg, _, room = built()
    assert {tuple(cell) for cell in cfg["landing"]} <= room.cells


def test_iago_joins_the_party_only_when_the_settings_say_so() -> None:
    assert not [unit for unit in built()[1] if unit.name == "Iago Drastrom"]
    us = built({"iago": {"joins": True}})[1]
    assert [unit.side for unit in us if unit.name == "Iago Drastrom"] == ["party"]


def test_her_legendary_actions_and_save_dcs_come_from_her_bodys_settings() -> None:
    """Kick uses her maneuver DC (NPCs & Entities)."""
    cfg, tactics = mara.armor.setup()
    her = lib.settings.monster_of(cfg["groups"][0]["monsters"][0]["monster"])[0]
    assert (tactics["legendary"], tactics["fortitude"]) == (
        her.legendary_actions,
        her.undead_fortitude,
    )
    assert (tactics["kick_dc"], tactics["quake_dc"]) == (her.maneuver_dc, her.quake_dc)


@pytest.mark.end_to_end
def test_a_whole_fight_runs_freed_and_with_iago_against_any_party() -> None:
    result = mara.armor.one_fight(lib.testkit.party(4), {"held": False, "iago": {"joins": True}})
    assert result["result"] in ("win", "loss", "timeout")

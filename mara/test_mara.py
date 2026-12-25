"""python3 -m pytest mara/test_mara.py  (Mara's echo at breakfast: how the fight builds its guards,
Chamas and the screen from its settings, and the rescue in whole fights)"""

import pytest

import lib.engine
import lib.testkit
import mara.mara
import party.load

pytestmark = [pytest.mark.mara, pytest.mark.mara_guard, pytest.mark.room_15, pytest.mark.present]


def built(changes: lib.settings.JsonObject | None = None, size: int = 5) -> list[lib.engine.Unit]:
    cfg, _ = mara.mara.setup(changes)
    return mara.mara.units(cfg, lib.testkit.party(size))[0]


def by_name(units: list[lib.engine.Unit]) -> dict[str, lib.engine.Unit]:
    return {unit.name: unit for unit in units}


@pytest.mark.parametrize("size", [4, 5, 6])
def test_everyone_starts_on_their_own_square_in_the_room(size: int) -> None:
    cfg, _ = mara.mara.setup()
    us, room = mara.mara.units(cfg, lib.testkit.party(size))
    assert len({unit.pos for unit in us}) == len(us)
    assert all(unit.pos in room.cells for unit in us)


def test_guards_protect_their_groups_leader_with_the_reaction_each_keeps() -> None:
    """Joseph, 2026-12-13: one keeps its reaction for Interception on her, one makes Sentinel
    attacks, and they give up when she falls."""
    cfg, _ = mara.mara.setup()
    entries = cfg["groups"][0]["monsters"]
    foes = [unit for unit in mara.mara.units(cfg, lib.testkit.party(2))[0] if unit.side == "foes"]
    leader = next(unit for unit, entry in zip(foes, entries) if entry["leader"])
    for unit, entry in zip(foes, entries):
        for flag in mara.mara.REACTIONS[entry["reaction"]]:
            assert unit.data[flag]
        if unit is not leader:
            assert unit.data["ward"] == leader.name and "leader" not in unit.data


def test_the_party_wins_once_the_leader_is_down_with_her_guards_standing() -> None:
    cfg, tactics = mara.mara.setup()
    us, room = mara.mara.units(cfg, lib.testkit.party(2))
    fight = lib.engine.Fight(us, room, tactics)
    next(unit for unit in us if unit.data.get("leader")).hp = 0
    fight.check()
    assert fight.result == "win"


def test_chamas_rescuers_are_named_by_their_place_in_the_marching_order() -> None:
    """A place past the end of the party is nobody."""
    us = built({"rescue": {"rescuers": [2, 9]}}, size=3)
    assert by_name(us)["Chamas"].data["rescuers"] == ["Character 2"]


def test_without_a_captive_there_is_no_chamas() -> None:
    assert "Chamas" not in by_name(built({"rescue": {"captive": False}}))


def test_the_screen_is_in_the_room_unless_it_is_turned_off() -> None:
    for screen in (True, False):
        cfg, _ = mara.mara.setup({"screen": screen})
        room = mara.mara.units(cfg, lib.testkit.party(1))[1]
        assert ("screen" in room.furniture) is screen


def test_covering_the_rescuer_is_the_engines_screen_tactic() -> None:
    assert mara.mara.setup({"cover_rescuer": True})[1]["screen"] is True


def test_a_monster_with_no_brain_here_is_refused() -> None:
    entry = {"monster": {"inherits": "monsters/scarecrow"}, "goes_for": "", "wakes": 1}
    with pytest.raises(ValueError, match="no brain for 'Scarecrow'"):
        mara.mara.monster_unit(entry, mara.mara.BRAINS)


@pytest.mark.parametrize("goes_for, wakes", [("first", 1), ("", 2)])
def test_a_monster_that_goes_for_someone_or_wakes_late_is_refused(
    goes_for: str, wakes: int
) -> None:
    entry = {"monster": {"inherits": "monsters/mara_guard"}, "goes_for": goes_for, "wakes": wakes}
    with pytest.raises(ValueError, match="don't use goes_for or wakes"):
        mara.mara.monster_unit(entry, mara.mara.BRAINS)


@pytest.mark.end_to_end
def test_the_rescue_and_the_guards_in_whole_fights() -> None:
    """Joseph, 2026-12-13: the party came to save Chamas; once he's out the guards block the doors,
    and with fight_out the party can fight its way out. Joseph's party, which knows how to free
    him; Interception and Sentinel show in the logs."""
    def logs(changes: lib.settings.JsonObject) -> str:
        return "\n".join(
            line
            for seed in range(1, 30)
            for line in mara.mara.one_fight(
                lib.engine.party_units(2, party.load.PARTY), changes, seed
            )["log"]
        )
    rescue = logs({})
    assert "Chamas gets out of the room" in rescue and "Guards, the doors!" in rescue
    guarded = logs({"focus": "Lady Mara Silva"})
    assert "intercepts" in guarded and "is stopped (Sentinel)" in guarded
    escaped = mara.mara.batch(party.load.PARTY, 2, {"fight_out": True}, 200)
    assert escaped["pcs_got_out"] > 0

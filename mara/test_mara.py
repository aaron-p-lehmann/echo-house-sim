"""python3 -m pytest mara/test_mara.py"""

import json

import pytest

import lib.engine
import mara.api
import mara.mara

pytestmark = [pytest.mark.mara, pytest.mark.mara_guard, pytest.mark.room_15, pytest.mark.present]


class TestMara:
    """Checks on Mara's breakfast fight: the counts, her sheet, her tricks, the guards, the rescue,
    the screen and where everyone starts."""
    @pytest.mark.end_to_end
    def test_counts_add_up_and_are_json(self) -> None:
        """The outcome counts add up to the number of fights, and the result is JSON."""
        result = mara.api.simulate({"fights": 200, "overrides": {"guards": 2}})
        json.dumps(result)
        assert (
            result["win"]
            + result["loss"]
            + result["escaped"]
            + result["withdrew"]
            + result["timeout"]
            == 200
        )
        assert result["used_potion"] <= result["had_potion"]

    def test_sheet_numbers(self) -> None:
        monster = lib.engine.monster("lady_mara_silva")
        assert (
            (
                monster.hp,
                monster.ac,
                monster.init,
                monster.saves["str"],
                monster.saves["con"],
                monster.res["sup"],
            )
            == (60, 18, 6, 7, 5, 5)
        )

    def test_sword_and_haste(self) -> None:
        cfg, _ = mara.mara.setup()
        assert mara.mara.units(cfg)[0][5].data["weapon"]["dmg"] == "1d10+5"
        assert len(mara.mara.units(cfg)[0]) == 9
        assert mara.mara.batch({"haste": "always"}, 300)["loss"] > mara.mara.batch({}, 300)["loss"]

    def test_trip_and_riposte_happen(self) -> None:
        log = "\n".join(
            line for seed in range(1, 30) for line in mara.mara.one_fight(seed=seed)["log"]
        )
        assert "Trip Attack" in log
        assert "ripostes" in log

    # Joseph, 2026-12-13: Interception, Sentinel, and they give up when she falls
    def test_guards(self) -> None:
        """The guards use Interception and Sentinel, and the fight is a win once Mara is down with
        both guards standing."""
        log = "\n".join(
            line
            for seed in range(1, 30)
            for line in mara.mara.one_fight({"tactics": {"focus": "Lady Mara Silva"}}, seed=seed)[
                "log"
            ]
        )
        assert "intercepts" in log
        assert "is stopped (Sentinel)" in log
        assert ": Sentinel" in log
        cfg, tactics = mara.mara.setup()
        us, room = mara.mara.units(cfg)
        fight = lib.engine.Fight(us, room, tactics)
        us[5].hp = 0
        fight.check()
        assert fight.result == "win"  # Mara down, both guards standing

    def test_rescue(self) -> None:  # Joseph, 2026-12-13: they came to save Chamas
        result = mara.mara.batch(runs=100)
        assert result["captive_out"] > 0
        assert "captive_out" not in mara.mara.batch({"rescue": None}, 100)
        log = "\n".join(line for sd in range(1, 30) for line in mara.mara.one_fight(seed=sd)["log"])
        assert "Chamas gets out of the room" in log
        assert "Guards, the doors!" in log
        assert mara.mara.batch({"tactics": {"fight_out": True}}, 200)["pcs_got_out"] > 0

    # Joseph, 2026-12-13: it hides her table from the hall door until it's knocked over
    def test_screen(self) -> None:
        """The screen blocks the view between Iver and Mara until it's gone, and with
        wait_behind_screen someone waits behind it."""
        cfg, _ = mara.mara.setup()
        us, room = mara.mara.units(cfg)
        at = {unit.name: unit.pos for unit in us}
        assert not room.sees(at["Iver"], at["Lady Mara Silva"])
        assert room.sees(at["Iver"], at["Guard 1"])
        room.furniture.pop("screen")
        assert room.sees(at["Iver"], at["Lady Mara Silva"])
        log = "\n".join(
            line
            for seed in range(1, 10)
            for line in mara.mara.one_fight({"tactics": {"wait_behind_screen": True}}, seed=seed)[
                "log"
            ]
        )
        assert "waits behind the screen" in log

    def test_positions(self) -> None:
        cfg, _ = mara.mara.setup()
        us, room = mara.mara.units(cfg)
        assert len({unit.pos for unit in us}) == len(us)
        assert all(unit.pos in room.cells for unit in us)

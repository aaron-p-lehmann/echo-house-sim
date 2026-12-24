"""python3 -m pytest test_mara.py"""

import pytest
import importlib.util
import json
import os
import mara
import engine

pytestmark = [pytest.mark.mara, pytest.mark.mara_guard, pytest.mark.room_15, pytest.mark.present]

# this folder's api.py, by its path: every sim has an api.py, so "import api" could find another
# folder's
_spec = importlib.util.spec_from_file_location(
    "mara_api", os.path.join(os.path.dirname(os.path.abspath(__file__)), "api.py")
)
api = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(api)


class TestMara:
    """Checks on Mara's breakfast fight: the counts, her sheet, her tricks, the guards, the rescue,
    the screen and where everyone starts."""
    def test_counts_add_up_and_are_json(self):
        r = api.simulate({"fights": 200, "overrides": {"guards": 2}})
        json.dumps(r)
        assert r["win"] + r["loss"] + r["escaped"] + r["withdrew"] + r["timeout"] == 200
        assert r["used_potion"] <= r["had_potion"]

    def test_sheet_numbers(self):
        m = engine.monster("lady_mara_silva")
        assert (
            (m.hp, m.ac, m.init, m.saves["str"], m.saves["con"], m.res["sup"])
            == (60, 18, 6, 7, 5, 5)
        )

    def test_sword_and_haste(self):
        cfg, _ = mara.setup()
        assert mara.units(cfg)[0][5].d["weapon"]["dmg"] == "1d10+5"
        assert len(mara.units(cfg)[0]) == 9
        assert mara.batch({"haste": "always"}, 300)["loss"] > mara.batch({}, 300)["loss"]

    def test_trip_and_riposte_happen(self):
        log = "\n".join(line for s in range(1, 30) for line in mara.one_fight(seed=s)["log"])
        assert "Trip Attack" in log
        assert "ripostes" in log

    # Joseph, 2026-12-13: Interception, Sentinel, and they give up when she falls
    def test_guards(self):
        """The guards use Interception and Sentinel, and the fight is a win once Mara is down with
        both guards standing."""
        log = "\n".join(
            line
            for s in range(1, 30)
            for line in mara.one_fight({"tactics": {"focus": "Lady Mara Silva"}}, seed=s)["log"]
        )
        assert "intercepts" in log
        assert "is stopped (Sentinel)" in log
        assert ": Sentinel" in log
        cfg, t = mara.setup()
        us, g = mara.units(cfg)
        f = engine.Fight(us, g, t)
        us[5].hp = 0
        f.check()
        assert f.result == "win"  # Mara down, both guards standing

    def test_rescue(self):  # Joseph, 2026-12-13: they came to save Chamas
        r = mara.batch(n=100)
        assert r["captive_out"] > 0
        assert "captive_out" not in mara.batch({"rescue": None}, 100)
        log = "\n".join(line for sd in range(1, 30) for line in mara.one_fight(seed=sd)["log"])
        assert "Chamas gets out of the room" in log
        assert "Guards, the doors!" in log
        assert mara.batch({"tactics": {"fight_out": True}}, 200)["pcs_got_out"] > 0

    # Joseph, 2026-12-13: it hides her table from the hall door until it's knocked over
    def test_screen(self):
        """The screen blocks the view between Iver and Mara until it's gone, and with
        wait_behind_screen someone waits behind it."""
        cfg, _ = mara.setup()
        us, g = mara.units(cfg)
        at = {u.name: u.pos for u in us}
        assert not g.sees(at["Iver"], at["Lady Mara Silva"])
        assert g.sees(at["Iver"], at["Guard 1"])
        g.furniture.pop("screen")
        assert g.sees(at["Iver"], at["Lady Mara Silva"])
        log = "\n".join(
            line
            for s in range(1, 10)
            for line in mara.one_fight({"tactics": {"wait_behind_screen": True}}, seed=s)["log"]
        )
        assert "waits behind the screen" in log

    def test_positions(self):
        cfg, _ = mara.setup()
        us, g = mara.units(cfg)
        assert len({u.pos for u in us}) == len(us)
        assert all(u.pos in g.cells for u in us)

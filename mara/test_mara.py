"""python3 -m unittest test_mara"""
import json, unittest
import mara, api, engine

class Mara(unittest.TestCase):
    def test_counts_add_up_and_are_json(self):
        r = api.simulate({"fights": 200, "overrides": {"guards": 2}})
        json.dumps(r)
        self.assertEqual(r["win"] + r["loss"] + r["withdrew"] + r["timeout"], 200)
        self.assertLessEqual(r["used_potion"], r["had_potion"])
    def test_seeded_runs_repeat(self):
        self.assertEqual(mara.batch(n=100, seed=3), mara.batch(n=100, seed=3))
    def test_sheet_numbers(self):
        m = engine.monster("lady_mara_silva")
        self.assertEqual((m.hp, m.ac, m.init, m.saves["str"], m.saves["con"], m.res["sup"]), (65, 18, 6, 7, 6, 5))
    def test_sword_and_haste(self):
        cfg, _ = mara.setup()
        self.assertEqual(mara.units(cfg)[5].d["weapon"]["dmg"], "1d10+5")
        self.assertEqual(len(mara.units(cfg)), 8)
        self.assertGreater(mara.batch({"haste": "always"}, 300)["loss"], mara.batch({}, 300)["loss"])
    def test_trip_and_riposte_happen(self):
        log = "\n".join(l for s in range(1, 30) for l in mara.one_fight(seed=s)["log"])
        self.assertIn("Trip Attack", log); self.assertIn("ripostes", log)
    def test_guards(self):   # Joseph, 2026-12-13: Interception, Sentinel, and they give up when she falls
        log = "\n".join(l for s in range(1, 30) for l in mara.one_fight({"tactics": {"focus": "Lady Mara Silva"}}, seed=s)["log"])
        self.assertIn("intercepts", log); self.assertIn("opportunity attack (Sentinel)", log)
        cfg, t = mara.setup(); us = mara.units(cfg); f = engine.Fight(us, t)
        us[5].hp = 0; f.check(); self.assertEqual(f.result, "win")   # Mara down, both guards standing
    def test_screen(self):   # Joseph, 2026-12-13: it hides her from the hall door until she comes out or it's knocked over
        log = "\n".join(l for s in range(1, 10) for l in mara.one_fight({"tactics": {"wait_behind_screen": True}}, seed=s)["log"])
        self.assertIn("waits behind the screen", log); self.assertIn("knocks the screen over", log)
        self.assertIn("comes around the screen", "\n".join(mara.one_fight(seed=5)["log"]))

if __name__ == "__main__": unittest.main()

"""python3 -m unittest test_mara"""
import json, unittest
import mara, api, engine

class Mara(unittest.TestCase):
    def test_counts_add_up_and_are_json(self):
        r = api.simulate({"fights": 200, "overrides": {"guards": 2}})
        json.dumps(r)
        self.assertEqual(r["win"] + r["loss"] + r["escaped"] + r["withdrew"] + r["timeout"], 200)
        self.assertLessEqual(r["used_potion"], r["had_potion"])
    def test_seeded_runs_repeat(self):
        self.assertEqual(mara.batch(n=100, seed=3), mara.batch(n=100, seed=3))
    def test_sheet_numbers(self):
        m = engine.monster("lady_mara_silva")
        self.assertEqual((m.hp, m.ac, m.init, m.saves["str"], m.saves["con"], m.res["sup"]), (60, 18, 6, 7, 5, 5))
    def test_sword_and_haste(self):
        cfg, _ = mara.setup()
        self.assertEqual(mara.units(cfg)[0][5].d["weapon"]["dmg"], "1d10+5")
        self.assertEqual(len(mara.units(cfg)[0]), 9)
        self.assertGreater(mara.batch({"haste": "always"}, 300)["loss"], mara.batch({}, 300)["loss"])
    def test_trip_and_riposte_happen(self):
        log = "\n".join(l for s in range(1, 30) for l in mara.one_fight(seed=s)["log"])
        self.assertIn("Trip Attack", log); self.assertIn("ripostes", log)
    def test_guards(self):   # Joseph, 2026-12-13: Interception, Sentinel, and they give up when she falls
        log = "\n".join(l for s in range(1, 30) for l in mara.one_fight({"tactics": {"focus": "Lady Mara Silva"}}, seed=s)["log"])
        self.assertIn("intercepts", log); self.assertIn("is stopped (Sentinel)", log); self.assertIn(": Sentinel", log)
        cfg, t = mara.setup(); us, g = mara.units(cfg); f = engine.Fight(us, g, t)
        us[5].hp = 0; f.check(); self.assertEqual(f.result, "win")   # Mara down, both guards standing
    def test_rescue(self):   # Joseph, 2026-12-13: they came to save Chamas
        r = mara.batch(n=100); self.assertGreater(r["captive_out"], 0)
        self.assertNotIn("captive_out", mara.batch({"rescue": None}, 100))
        log = "\n".join(l for sd in range(1, 30) for l in mara.one_fight(seed=sd)["log"])
        self.assertIn("Chamas gets out of the room", log); self.assertIn("Guards, the doors!", log)
        self.assertGreater(mara.batch({"tactics": {"fight_out": True}}, 200)["pcs_got_out"], 0)
    def test_screen(self):   # Joseph, 2026-12-13: it hides her table from the hall door until it's knocked over
        cfg, _ = mara.setup(); us, g = mara.units(cfg); at = {u.name: u.pos for u in us}
        self.assertFalse(g.sees(at["Iver"], at["Lady Mara Silva"])); self.assertTrue(g.sees(at["Iver"], at["Guard 1"]))
        g.furniture.pop("screen"); self.assertTrue(g.sees(at["Iver"], at["Lady Mara Silva"]))
        log = "\n".join(l for s in range(1, 10) for l in mara.one_fight({"tactics": {"wait_behind_screen": True}}, seed=s)["log"])
        self.assertIn("waits behind the screen", log)
    def test_positions(self):
        cfg, _ = mara.setup(); us, g = mara.units(cfg)
        self.assertEqual(len({u.pos for u in us}), len(us)); self.assertTrue(all(u.pos in g.cells for u in us))

if __name__ == "__main__": unittest.main()

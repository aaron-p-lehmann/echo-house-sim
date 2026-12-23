"""python3 -m unittest test_fights   (or lib/labels.py test_fights)
Checks every fight in lineup.py gets, set up the way lineup.py runs it. A new fight gets them all by being added to
lineup.FIGHTS (and its labels to lib/labels.FIGHTS); nothing here needs copying.

Every fight, through lineup.py (so the golem and the peryton too, on their own engines):
- seeded lineup runs repeat, and every fight is counted under exactly one result
- the party comes out with no one below 0 HP or over their maximum and no resource below 0
- the fight still runs with one character missing (as after a death earlier in a lineup), and its log starts it

The fights on lib/engine.py, as each sim runs on a fresh party:
- seeded runs repeat, and every fight is counted under exactly one result
- the log starts at round 1 and ends with the result
- monsters start at full HP, and full means the stat block's maximum, unless Joseph said otherwise (HP_RULINGS)
- the party starts fresh; nobody ends a fight below 0 HP, over their maximum or with resources below 0
- no fight runs past the round cap without being called a timeout
- each sim's api.simulate gives the same answers as its batch and one_fight
- the tuned fights stay near Joseph's standard (STANDARDS)"""
import os, random, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "lib"))
import lineup, labels

RESULTS = ("win", "loss", "escaped", "withdrew", "timeout", "fled")
LINEUP_RESULTS = ("win", "fled", "loss", "retreat", "timeout", "other")
ALL = list(lineup.FIGHTS)
RUNS = [n for n in ALL if n not in lineup.OWN_ENGINE]   # on lib/engine.py

# Monsters that don't start at their stat block's maximum HP, and why. Joseph: "monsters are at full HP, unless I say otherwise."
HP_RULINGS = {
    ("spirits", "Scarecrow"): (48, "Joseph, Dec 22: both scarecrows at 75% of their 64"),
    ("gremlins stronger", "Gremlin"): (21, "back stronger once: +5 HP for each return"),
    ("gallery", "the warden"): (41, "its life is its seals and crystal: 12, 12 and 17 (Joseph, Dec 23)"),
}

# Joseph's standards for the tuned fights: 1000 fights at seed 11 on a fresh party, with lineup.py's settings.
# Bands are wide on purpose; widen them when a fight is retuned.
STANDARDS = {
    "gallery": dict(wins=(950, 1000), deaths_at_most=250, why="Joseph, Dec 23: 97.5% wins, 0.15 deaths (with staggering about 97.8% and 0.13)"),
    "spirits": dict(wins=(930, 1000), deaths_at_most=300, why="Joseph, Dec 22: 96% wins, 0.20 deaths"),
    "banshee stairs": dict(wins=(610, 750), rounds=(4, 6), why="Joseph, Dec 22 pick with his Dec 23 default (belladonna after someone drops): about 68% in about 5 rounds"),
}


def module(name):
    folder, modname = lineup.FIGHTS[name][:2]
    return lineup._mod(folder, modname)

def settings(name): return dict(lineup.FIGHTS[name][2])

def start(name, seed=1):
    """The fight as lineup.py sets it up on a fresh party, not yet run."""
    party = lineup.Party(2)
    return lineup.make_fight(name, {}, party, random.Random(seed))

def everyone(f):
    """Everyone in the fight, including those who come in later (ghoul reserves, toys still waking)."""
    return list(f.units) + list(getattr(f, "reserves", [])) + list(getattr(f.grid, "late", []))


class LineupChecks:
    """Checks for every fight, run through lineup.py; one TestCase per fight is made from these below."""
    fight = None

    def test_lineup_runs_repeat(self):
        self.assertEqual(lineup.runs(self.fight, n=12, seed=3)[1], lineup.runs(self.fight, n=12, seed=3)[1])

    def test_lineup_counts_every_fight_once(self):
        t = lineup.runs(self.fight, n=12, seed=4)[1][0]
        self.assertEqual(sum(t[k] for k in LINEUP_RESULTS), t["reached"], t)

    def test_party_comes_out_within_bounds(self):
        for seed in range(1, 7):
            party = lineup.Party(2); result = lineup.run_fight(self.fight, {}, party, random.Random(seed))[0]
            self.assertIn(result, LINEUP_RESULTS + RESULTS)
            for n, p in party.pcs.items():
                self.assertTrue(0 <= p["hp"] <= p["max"], f"seed {seed}: {n} at {p['hp']}/{p['max']}")
                self.assertTrue(all(v >= 0 for v in p["res"].values()), f"seed {seed}: {n} {p['res']}")

    def test_runs_with_one_character_missing(self):
        party = lineup.Party(2); party.pcs["Iver"]["dead"] = True
        result, f, _ = lineup.run_fight(self.fight, {}, party, random.Random(2))
        self.assertIn(result, LINEUP_RESULTS + RESULTS)
        if f is not None: self.assertNotIn("Iver", [u.name for u in f.units if u.pc])

    def test_lineup_log(self):
        log = lineup.one_log(self.fight, seed=2).splitlines()
        self.assertTrue(log[0].startswith("=== ")); self.assertGreater(len(log), 1)


class EngineChecks:
    """Checks for the fights on lib/engine.py."""
    fight = None

    def test_seeded_runs_repeat(self):
        m = module(self.fight)
        a, b = m.batch(settings(self.fight), 30, 3), m.batch(settings(self.fight), 30, 3)
        self.assertEqual(a, b); self.assertEqual(a["fights"], 30)

    def test_every_fight_has_one_result(self):
        r = module(self.fight).batch(settings(self.fight), 40, 5)
        self.assertEqual(sum(r.get(k, 0) for k in RESULTS), r["fights"], {k: r.get(k) for k in RESULTS})

    def test_log_starts_at_round_1_and_ends_with_the_result(self):
        r = module(self.fight).one_fight(settings(self.fight), seed=2)
        self.assertIn(r["result"], RESULTS)
        self.assertIn("-- Round 1", r["log"])
        self.assertEqual(r["log"][-1], f"== {r['result']} after {r['rounds']} rounds")

    def test_monsters_start_at_full_hp(self):
        for u in everyone(start(self.fight)):
            if u.pc or u.side == "captive": continue
            self.assertEqual(u.hp, u.max, f"{u.name} starts hurt")
            ruling = next((v for (fight, who), v in HP_RULINGS.items() if fight == self.fight and u.name.startswith(who)), None)
            want, why = ruling if ruling else (u.d["hp"], "its stat block's HP")
            self.assertEqual(u.max, want, f"{u.name}: {why}")

    def test_party_starts_fresh(self):
        for u in start(self.fight).units:
            if not u.pc: continue
            self.assertEqual(u.hp, u.max, u.name); self.assertEqual(u.res, u.start, u.name)
            self.assertEqual((u.ds, u.dead), ([0, 0], False), u.name)

    def test_nothing_goes_below_zero_or_over_full(self):
        for seed in range(1, 9):
            f = start(self.fight, seed).run()
            for u in everyone(f):
                self.assertTrue(0 <= u.hp <= u.max, f"seed {seed}: {u.name} ends at {u.hp}/{u.max}")
                self.assertTrue(all(v >= 0 for v in u.res.values()), f"seed {seed}: {u.name} {u.res}")
                if u.dead: self.assertEqual(u.hp, 0, f"seed {seed}: {u.name} is dead with HP")

    def test_round_cap(self):
        for seed in range(1, 9):
            f = start(self.fight, seed).run()
            if f.result == "timeout": self.assertEqual(f.round, f.t["max_rounds"] + 1)
            else: self.assertLessEqual(f.round, f.t["max_rounds"])

    def test_api_matches_batch_and_one_fight(self):
        folder, modname = lineup.FIGHTS[self.fight][:2]; m = module(self.fight)
        api = lineup._mod(folder, "api")
        if api.batch.__module__ != modname: self.skipTest(f"{folder}/api.py serves {api.batch.__module__}.py, not {modname}.py")
        over = settings(self.fight)
        self.assertEqual(api.simulate({"overrides": over, "fights": 20, "seed": 4}), m.batch(over, 20, 4))
        self.assertEqual(api.simulate({"overrides": over, "seed": 4, "log": True}), m.one_fight(over, 4))

    def test_near_the_standard(self):
        s = STANDARDS.get(self.fight)
        if not s: self.skipTest("no standard yet: Joseph hasn't tuned this fight")
        r = module(self.fight).batch(settings(self.fight), 1000, 11)
        lo, hi = s["wins"]; self.assertTrue(lo <= r["win"] <= hi, f"{r['win']} wins in 1000 ({s['why']})")
        if "deaths_at_most" in s: self.assertLessEqual(r["pc_deaths"], s["deaths_at_most"], s["why"])
        if "rounds" in s:
            lo, hi = s["rounds"]; self.assertTrue(lo <= r["avg_rounds_to_win"] <= hi, f"{r['avg_rounds_to_win']} rounds ({s['why']})")


class Registry(unittest.TestCase):
    labels = ("shared", "lineup")
    def test_every_lineup_fight_has_labels(self):
        self.assertEqual(set(lineup.FIGHTS), set(labels.FIGHTS))
    def test_every_label_is_known(self):
        for name, tags in labels.FIGHTS.items():
            self.assertFalse(set(tags) - labels.KNOWN, name)
    def test_rulings_and_standards_name_real_fights(self):
        self.assertFalse({f for f, _ in HP_RULINGS} - set(RUNS)); self.assertFalse(set(STANDARDS) - set(RUNS))


for _name in ALL:   # one TestCase per fight, carrying that fight's labels
    _checks = (LineupChecks, EngineChecks) if _name in RUNS else (LineupChecks,)
    _cls = type("Fight_" + "".join(w.title() for w in _name.split()), _checks + (unittest.TestCase,),
                {"fight": _name, "labels": ("shared",) + labels.FIGHTS[_name]})
    globals()[_cls.__name__] = _cls
del _name, _cls, _checks

if __name__ == "__main__": unittest.main()

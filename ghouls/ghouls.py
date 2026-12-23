"""Four ghouls, two at a time, in the Family Room (Room 22, third floor) vs the level-2 party (Joseph, 2026-12-22:
"4 modified ghouls (cause poisoned on scratch rather than paralyzed), two at a time"). Runs on ../lib/engine.py
through ../lib/haunts.py. Stat block: ../lib/monsters/ghoul_poison.json.
python3 ghouls.py --log --seed 7          one fight, blow by blow
python3 ghouls.py --fights 2000           counts over many fights
python3 ghouls.py '{"waves": "trickle"}'  a fresh ghoul comes in each time one drops, instead of a pair at a time
python3 ghouls.py '{"effect": "frightened"}'  their claws frighten instead of poisoning (never paralysis: Joseph)"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import engine, grid, haunts, house

SCENE = dict(party=["Thun", "Blaze", "G'Norma", "Nokka", "Iver"], level=2,   # Fauna out, as in the other sims
             count=4, at_once=2,
             waves="pairs",     # "pairs": the next two come in once both are down; "trickle": one comes in as each drops
             poison_dc=10,      # the ghoul's paralysis DC, kept for its claws' effect (a guess)
             effect="poisoned", # Joseph, 2026-12-22: never paralysis. "poisoned" (default) or "frightened"
             # the party comes in from the third-floor hall door (8, 6); the ghouls start, and the rest come in,
             # at the far east end* (where they come from isn't written down)
             party_at=[[8, 6], [9, 6], [8, 5], [9, 5], [7, 5]],
             ghouls_at=[[11, 5], [11, 6], [10, 4], [10, 6]])

class GhoulFight(haunts.HauntFight):
    def __init__(s, units, grid, tactics=None, seed=1, log=False, rng=None, reserves=()):
        super().__init__(units, grid, tactics, seed, log, rng); s.reserves = list(reserves); s.replaced = set()
    def attack(s, a, t, w, adv=0, extra=None):
        if "poisoned" in a.fx: adv -= 1   # poisoned: disadvantage on attack rolls
        hit = super().attack(a, t, w, adv, extra)
        fx = s.t["effect"]
        if hit and a.d.get("ghoul") and t.up and fx not in t.fx and not s.save(t, "con" if fx == "poisoned" else "wis", s.t["poison_dc"]):
            t.fx.add(fx); t.d = dict(t.d, fear_dc=s.t["poison_dc"]); s.log(f"   {t.name} is {fx}")   # frightened: haunts gives the save each turn
        return hit
    def turn(s, u):
        super().turn(u)
        if "poisoned" in u.fx and u.up and s.save(u, "con", s.t["poison_dc"]):
            u.fx.discard("poisoned"); s.log(f"  {u.name} shakes off the poison")
    def spawn(s, after):
        g = s.reserves.pop(0); free = [c for c in s.t["entry"] if c not in s.taken(g)]
        cells = free or sorted(s.grid.cells - s.taken(g), key=lambda c: -c[0])
        g.pos = tuple(cells[0]); s.log(f"   {g.name} comes in"); s.join(g, after)
    def check(s):
        super().check()
        if s.result == "loss" or not s.reserves: return
        down = [g for g in s.units if g.d.get("ghoul") and not g.up and g not in s.replaced]
        if s.t["waves"] == "trickle":
            for g in down:
                if s.reserves: s.replaced.add(g); s.spawn(g)
        elif not any(g.up for g in s.units if g.d.get("ghoul")):
            for g in down[:s.t["at_once"]]:
                if s.reserves: s.replaced.add(g); s.spawn(g)
        if s.result == "win" and any(x.up for x in s.units if x.side == "foes"): s.result = None

def units(cfg):
    pcs = engine.party(cfg["level"], cfg["party"])
    gs = []
    for i in range(cfg["count"]):
        g = engine.monster("ghoul_poison", brain=engine.brute, name=f"Ghoul {i + 1}"); g.d["ghoul"] = True; gs.append(g)
    for u, at in zip(pcs, cfg["party_at"]): u.pos = tuple(at)
    for u, at in zip(gs[:cfg["at_once"]], cfg["ghouls_at"]): u.pos = tuple(at)
    return pcs + gs[:cfg["at_once"]], grid.Grid(house.room("22")), gs[cfg["at_once"]:]

def setup(over=None):
    cfg = {**SCENE, **(over or {})}
    return cfg, {**cfg.get("tactics", {}), "waves": cfg["waves"], "at_once": cfg["at_once"], "poison_dc": cfg["poison_dc"], "effect": cfg["effect"],
                 "entry": [tuple(c) for c in cfg["ghouls_at"]]}

class _Batch:   # engine.batch makes units() -> (units, grid); the reserves ride along on the Fight class
    def __init__(s, cfg): s.cfg = cfg
    def __call__(s):
        us, g, res = units(s.cfg); s.res = res; return us, g

def batch(over=None, n=2000, seed=1):
    cfg, t = setup(over); mk = _Batch(cfg)
    fight = lambda us, g, tac, rng=None: GhoulFight(us, g, tac, rng=rng, reserves=mk.res)
    return engine.batch(mk, t, n, seed, fight=fight)

def one_fight(over=None, seed=1):
    cfg, t = setup(over); us, g, res = units(cfg)
    f = GhoulFight(us, g, t, seed=seed, log=True, reserves=res).run()
    return dict(result=f.result, rounds=f.round, log=["In the Family Room"] + f.lines)

if __name__ == "__main__":
    a = sys.argv[1:]; over = json.loads(a.pop(0)) if a and a[0].startswith("{") else {}
    opt = lambda k, d: int(a[a.index(k) + 1]) if k in a else d
    if "--log" in a: print("\n".join(one_fight(over, opt("--seed", 1))["log"]))
    else: print(json.dumps(batch(over, opt("--fights", 2000), opt("--seed", 1)), indent=1))

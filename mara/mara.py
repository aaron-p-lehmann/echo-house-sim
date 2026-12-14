"""Mara's echo at breakfast in the Master's Library (Room 15) vs the level-2 party, with the belladonna out. Plain Python 3, stdlib only.
python3 mara.py --log --seed 7              one fight, blow by blow
python3 mara.py --fights 2000               counts over many fights
python3 mara.py '{"guards": 0, "haste": "always"}' --fights 2000
Fresh belladonna makes her echo solid (Estate Metaphysics). Her numbers: lib/monsters/lady_mara_silva.json."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import engine, house

SCENE = dict(room="15",                     # Joseph, 2026-12-13: moved here from Room 68 (now the small guest room), which is too small
             party=["Thun", "Blaze", "G'Norma", "Nokka", "Itet"], level=2,
             guards=2,                      # Joseph: two, one each side of the hall door, inside: one intercepts, one is the sentinel
             screen=True,                   # Joseph, 2026-12-13: a screen hides her table from the hall door until knocked over
             haste=None)                    # a ring of haste (Joseph left it off): None, "always", or "concentration"

def units(cfg):
    pcs = engine.party(cfg["level"], cfg["party"])
    # Joseph: the party is all in the room by the time it starts, so nobody starts next to anybody
    m = engine.monster("lady_mara_silva", brain=engine.fighter, killable=False); m.d["leader"] = True   # her guards give up when she falls
    if cfg["screen"]: m.fx.add("screened")
    guards = [engine.monster("mara_guard", brain=engine.bodyguard, killable=False, name=f"Guard {i + 1}") for i in range(cfg["guards"])]
    for i, g in enumerate(guards): g.d.update(ward=m.name, role=("intercept", "sentinel")[i % 2])
    return pcs + [m] + guards

def setup(over=None):
    cfg = {**SCENE, **(over or {})}
    return cfg, {**cfg.get("tactics", {}), "haste": cfg["haste"]}

def batch(over=None, n=2000, seed=1):
    cfg, t = setup(over); return engine.batch(lambda: units(cfg), t, n, seed)

def one_fight(over=None, seed=1):
    cfg, t = setup(over); f = engine.Fight(units(cfg), t, seed=seed, log=True).run()
    return dict(result=f.result, rounds=f.round, log=[f"In the {house.room(cfg['room'])['name']}"] + f.lines)

if __name__ == "__main__":
    a = sys.argv[1:]; over = json.loads(a.pop(0)) if a and a[0].startswith("{") else {}
    opt = lambda k, d: int(a[a.index(k) + 1]) if k in a else d
    if "--log" in a: print("\n".join(one_fight(over, opt("--seed", 1))["log"]))
    else: print(json.dumps(batch(over, opt("--fights", 2000), opt("--seed", 1)), indent=1))

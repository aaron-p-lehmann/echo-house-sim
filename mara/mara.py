"""Mara's echo in the Solar (Room 68) vs the level-2 party, with the belladonna out. Plain Python 3, stdlib only.
python3 mara.py --log --seed 7              one fight, blow by blow
python3 mara.py --fights 2000               counts over many fights
python3 mara.py '{"guards": 2, "haste": "always", "sword": 1}' --fights 2000
Fresh belladonna makes her echo solid (Estate Metaphysics). Her numbers: lib/monsters/lady_mara_silva.json."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import engine, house

SCENE = dict(room="68",                     # the Solar: 15 x 10 ft, one door to the second-floor hall
             party=["Thun", "Blaze", "G'Norma", "Nokka", "Itet"], level=2,
             guards=0,                      # her guards (SRD guards until Joseph stats them)
             sword=0,                       # +1 longsword (Joseph, 2026-12-13; not on the sheet yet)
             haste=None)                    # her ring: None, "always", or "concentration" (works like the spell)

def units(cfg):
    m = engine.monster("lady_mara_silva", brain=engine.fighter, killable=False)
    if cfg["sword"]:
        w = m.d["weapon"]; dice, _, b = w["dmg"].partition("+")
        m.d = dict(m.d, weapon=dict(w, hit=w["hit"] + cfg["sword"], dmg=f"{dice}+{int(b) + cfg['sword']}", magic=True))
    guards = [engine.monster("guard", killable=False, name=f"Guard {i + 1}") for i in range(cfg["guards"])]
    return engine.party(cfg["level"], cfg["party"]) + [m] + guards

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

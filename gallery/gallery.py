"""The first warden and the four gnashing death's heads in the Gallery (Room 4) vs the level-2 party, on the general
engine (../lib/engine.py through ../lib/haunts.py). The older peryton/gallery.py ran this room as part of the peryton
chase; this one is the Gallery fight on its own.
python3 gallery.py --log --seed 7          one fight, blow by blow
python3 gallery.py --fights 2000           counts over many fights
python3 gallery.py '{"heads": 0}'          the warden alone
Stat blocks: ../lib/monsters/first_warden.json, gnashing_deaths_head.json."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import engine, grid, haunts, house

SCENE = dict(party=["Thun", "Blaze", "G'Norma", "Nokka", "Iver"], level=2,   # Fauna out, as in the other sims
             heads=4, warden=True, heads_share_squares=True, warden_ray=True,   # Joseph, Dec 22
             # the Gallery is a 2 x 2 main room plus a nook at (5,5) (5 squares), so the party fights from the hallway too*; the
             # warden stands at the tower door (west wall), sharing its corner with a head (Tiny)
             party_at=[[4, 6], [5, 6], [4, 7], [4, 8], [4, 9]], warden_at=[3, 4],
             heads_at=[[3, 4], [4, 4], [3, 5], [4, 5]])   # one in each corner of the main room (Joseph, Dec 22)

def room():
    g = grid.Grid(house.room("4")); g.cells |= grid.Grid(house.room("hallway")).cells
    return g

def units(cfg):
    pcs = engine.party(cfg["level"], cfg["party"])
    foes = []
    if cfg["warden"]:
        w = engine.monster("first_warden", brain=haunts.warden, name="the warden")
        w.d["parts_left"] = [dict(p) for p in w.d["parts"]]
        w.hp = w.max = sum(p["hp"] for p in w.d["parts_left"]); w.ac = w.d["parts_left"][0]["ac"]
        w.d["two_handed"] = w.d["actions"][1]["damage"]
        w.d["immune_words"] = ("Vicious Mockery",)   # immune to psychic
        if cfg["warden_ray"]:   # Joseph, Dec 22: its crystal fires, scaled from the first golem's bolt against its sword
            r = next(a for a in w.d["actions"] if a["name"] == "Crystal Ray")
            w.d["ray"] = dict(name=r["name"], hit=r["to_hit"], dmg=r["damage"], melee=False, magic=True, reach=5)
        w.pos = tuple(cfg["warden_at"]); foes.append(w)
    for i in range(cfg["heads"]):
        h = engine.monster("gnashing_deaths_head", brain=haunts.biter, name=f"Death's head {i + 1}")
        b = h.d["actions"][0]; h.d["weapon"] = dict(h.d["weapon"], dmg=f"{b['damage']}+{b['extra']}")
        h.d["shares_squares"] = cfg["heads_share_squares"]   # Tiny, in a tiny room: fly through and stop in a foe's square
        h.pos = tuple(cfg["heads_at"][i]); foes.append(h)
    for u, at in zip(pcs, cfg["party_at"]): u.pos = tuple(at)
    return pcs + foes, room()

def setup(over=None):
    cfg = {**SCENE, **(over or {})}; return cfg, dict(cfg.get("tactics", {}))

def batch(over=None, n=2000, seed=1):
    cfg, t = setup(over); return engine.batch(lambda: units(cfg), t, n, seed, fight=haunts.HauntFight)

def one_fight(over=None, seed=1):
    cfg, t = setup(over); f = haunts.HauntFight(*units(cfg), t, seed=seed, log=True).run()
    return dict(result=f.result, rounds=f.round, log=["In the Gallery"] + f.lines)

if __name__ == "__main__":
    a = sys.argv[1:]; over = json.loads(a.pop(0)) if a and a[0].startswith("{") else {}
    opt = lambda k, d: int(a[a.index(k) + 1]) if k in a else d
    if "--log" in a: print("\n".join(one_fight(over, opt("--seed", 1))["log"]))
    else: print(json.dumps(batch(over, opt("--fights", 2000), opt("--seed", 1)), indent=1))

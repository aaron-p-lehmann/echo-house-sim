"""Mara's banshee vs the level-2 party, in the Amethyst Cavity (Room 31) or on the face-stairs (Room 30).
Plain Python 3, stdlib only. Runs on ../lib/engine.py through ../lib/haunts.py. Her numbers: ../lib/monsters/mara_banshee.json.
python3 banshee.py --log --seed 7                                   one fight, blow by blow
python3 banshee.py --fights 2000                                    counts over many fights
python3 banshee.py '{"belladonna": false, "deaf": ["Thun"]}' --fights 2000"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import engine, grid, haunts, house

SCENE = dict(place="cavity",            # "cavity" (Room 31) or "stairs" (Room 30: anyone the Wail drops also falls, 2d6)
             party=["Thun", "Blaze", "G'Norma", "Nokka", "Iver"], level=2,
             belladonna=True,           # G'Norma's flower is out: she's solid, walks at 30 ft, and loses her resistances
             immobile=False,            # Joseph's version: solid, she's forced to the ground and can't move at all
             deaf=[],                   # who has stopped their ears (Branz's clue in Room 28): the Wail can't touch them
             visage=False,              # she also uses Horrifying Visage once (off: she wails, then touches)
             wail_at=2,                 # she wails once this many characters who can hear her are within 30 ft
             iago=False,                # Iago fights beside the party (if he climbed out of his grave and threw in with them)
             dampen_wail=False,         # his Scream Dampener works on her Wail too (the docs only give it for Agonized Scream)
             party_at=[[1, 1], [2, 1], [1, 2], [3, 1], [2, 2]], iago_at=[3, 2], banshee_at=[5, 5])

class BansheeFight(haunts.HauntFight):
    def turn(s, u):
        if u.name == "Iago Drastrom" and u.up and not u.d.get("dampener_ready") and s.rng.randint(1, 6) == 1:
            u.d["dampener_ready"] = True   # recharges on a 1 at the start of his turn
        super().turn(u)

def wail_hook(f):
    """Wrap hurt so Iago's dampener can cut the Wail when dampen_wail is on."""
    real = f.hurt
    def hurt(t, n, src, magic=False):
        if src == "the Wail" and f.t.get("dampen_wail"):
            m = haunts.dampener(f, t)
            if m: n = int(n * m[0]) if n >= t.hp else int(n * m[1])
        return real(t, n, src, magic)
    f.hurt = hurt

def units(cfg):
    pcs = engine.party(cfg["level"], cfg["party"])
    for u in pcs:
        if u.name in cfg["deaf"]: u.fx.add("deaf")
    b = engine.monster("mara_banshee", brain=haunts.banshee)
    if not cfg["belladonna"]:
        b.d["resist_nonmagical"] = True; b.d["resist_words"] = ("Booming Blade",)   # thunder; nobody here deals acid, fire or lightning to her
    else:
        b.d["speed_sq"] = 0 if cfg["immobile"] else 6
    b.d["immune_words"] = ()
    us = pcs + [b]
    if cfg["iago"]:
        i = engine.monster("iago_drastrom", side="party", brain=haunts.ally); i.res["slots"] = i.d["slots"]; i.d["dampener_ready"] = True
        i.pos = tuple(cfg["iago_at"]); us.append(i)
    for u, at in zip(pcs, cfg["party_at"]): u.pos = tuple(at)
    b.pos = tuple(cfg["banshee_at"])
    room = house.room("30") if cfg["place"] == "stairs" else haunts.box(8, 8, "Amethyst Cavity")
    if cfg["place"] == "stairs":   # the buried tower is 4 x 4: everyone is close
        for u, at in zip(us, [[-1, 2], [0, 2], [-1, 3], [0, 3], [1, 2], [1, 3]]): u.pos = tuple(at)
        b.pos = (2, 5)
    return us, grid.Grid(room)

def setup(over=None):
    cfg = {**SCENE, **(over or {})}
    return cfg, {**cfg.get("tactics", {}), "on_stairs": cfg["place"] == "stairs", "visage": cfg["visage"],
                 "wail_at": cfg["wail_at"], "dampen_wail": cfg["dampen_wail"]}

class Hooked(BansheeFight):
    def __init__(s, *a, **k): super().__init__(*a, **k); wail_hook(s)

def batch(over=None, n=2000, seed=1):
    cfg, t = setup(over); return engine.batch(lambda: units(cfg), t, n, seed, fight=Hooked)

def one_fight(over=None, seed=1):
    cfg, t = setup(over); f = Hooked(*units(cfg), t, seed=seed, log=True).run()
    return dict(result=f.result, rounds=f.round, log=[("On the face-stairs" if cfg["place"] == "stairs" else "In the Amethyst Cavity")] + f.lines)

if __name__ == "__main__":
    a = sys.argv[1:]; over = json.loads(a.pop(0)) if a and a[0].startswith("{") else {}
    opt = lambda k, d: int(a[a.index(k) + 1]) if k in a else d
    if "--log" in a: print("\n".join(one_fight(over, opt("--seed", 1))["log"]))
    else: print(json.dumps(batch(over, opt("--fights", 2000), opt("--seed", 1)), indent=1))

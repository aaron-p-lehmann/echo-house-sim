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
             immobile=True,             # Joseph, Dec 20: solid, she can't move at all (her legs are horribly broken); False = the old 30 ft
             deaf=[],                   # who has stopped their ears (Branz's clue in Room 28): the Wail can't touch them
             visage=False,              # she also uses Horrifying Visage once (off: she wails, then touches)
             wail_at=2,                 # she wails once this many characters who can hear her are within 30 ft
             iago=False,                # Iago fights beside the party (if he climbed out of his grave and threw in with them)
             dampen_wail=False,         # his Scream Dampener works on her Wail too (the docs only give it for Agonized Scream)
             muffled=[],                # who has wax in their ears: advantage on the Wail's save (a stricter ruling than deaf)
             wail_recharge=False,       # her Wail recharges on a 5-6 at the start of her turn (Joseph, Dec 21: once a day, so off)
             scream=True,               # Agonized Scream, recharge 6 (Joseph, Dec 21); 30 ft, 1d10 per 20 HP lost, up to 5d10
             scream_once=False,         # softer option: her Agonized Scream never recharges (once a fight)
             wail_dc=13,                # softer option: a lower DC for the Wail's Con save
             hp=None,                   # softer option: her hit points (None = the stat block's 104)
             legendary=0,               # legendary actions a round (Kick, Quake): Joseph gave these to Mara in the tower, not the banshee
             fortitude=False,           # Undead Fortitude: likewise Mara in the tower's
             no_potion=["Thun"],        # Thun drank his potion in the peryton fight (Joseph, Dec 20)
             # on the face-stairs, single file, front to back (Joseph: nobody can move around on the trapped stairs)
             file=["Thun", "Blaze", "G'Norma", "Nokka", "Iver"],
             party_at=[[1, 1], [2, 1], [1, 2], [3, 1], [2, 2]], iago_at=[3, 2], banshee_at=[5, 5])

CATCH_DC = 12       # Puzzles & Secrets: catch a hand coming out of the wall as you go over
LANDING = [(-5, 0), (-4, 0), (-3, 0)]   # the turn of the stair below her: 10-20 ft down, out of reach, no way back up mid-fight

def stairs_room(n):
    """The face-stairs as a line of steps: her step at x=0, the party's from x=1 up, and the landing below, cut off.
    Beside the steps (y=1) is the open shaft, air only a flier can use."""
    cells = [[x, 0] for x in range(1, n + 1)] + [[0, 0]] + [list(c) for c in LANDING] + [[x, 1] for x in range(0, n + 2)]
    return cells

class BansheeFight(haunts.EdgeFight):
    boss_name = "Mara's Banshee"
    def turn(s, u):
        if u.name == "Iago Drastrom" and u.up and not u.d.get("dampener_ready") and s.rng.randint(1, 6) == 1:
            u.d["dampener_ready"] = True   # recharges on a 1 at the start of his turn
        super().turn(u)
    def walls(s, me):   # incorporeal, she flies through people
        return set() if me.d.get("incorporeal") else super().walls(me)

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
        if u.name in cfg["muffled"]: u.fx.add("muffled")
        if u.name in cfg["no_potion"]: u.res["potion"] = 0; u.start["potion"] = 0
    b = engine.monster("mara_banshee", brain=haunts.banshee)
    if not cfg["belladonna"]:   # incorporeal: she flies (40 ft) through people and the open shaft, and resists
        b.d["resist_nonmagical"] = True; b.d["resist_words"] = ("Booming Blade",)   # thunder; nobody here deals acid, fire or lightning to her
        b.d["incorporeal"] = True; b.d["speed_sq"] = 8
    else:
        b.d["speed_sq"] = 0 if cfg["immobile"] else 6
    b.d["immune_words"] = ()
    if cfg["hp"]: b.hp = b.max = cfg["hp"]
    us = pcs + [b]
    if cfg["iago"]:
        i = engine.monster("iago_drastrom", side="party", brain=haunts.ally); i.res["slots"] = i.d["slots"]; i.d["dampener_ready"] = True
        i.pos = tuple(cfg["iago_at"]); us.append(i)
    for u, at in zip(pcs, cfg["party_at"]): u.pos = tuple(at)
    b.pos = tuple(cfg["banshee_at"])
    if cfg["place"] == "stairs":   # single file down the face-stairs; she lies on the step below the first of them
        order = [n for n in cfg["file"] if n in [u.name for u in us]]
        g = grid.Grid(haunts.box(1, 1, "the face-stairs"))
        g.cells = {tuple(c) for c in stairs_room(len(order))}
        for u in us:
            if u.name in order: u.pos = (order.index(u.name) + 1, 0); u.d = dict(u.d, speed_sq=0)   # Joseph: no mobility at all
        b.pos = (0, 0) if cfg["belladonna"] else (0, 1)   # solid, she lies on the step below; else she hangs in the shaft below them
        return us, g
    return us, grid.Grid(haunts.box(8, 8, "Amethyst Cavity"))

def setup(over=None):
    cfg = {**SCENE, **(over or {})}
    return cfg, {**cfg.get("tactics", {}), "on_stairs": cfg["place"] == "stairs", "visage": cfg["visage"],
                 "wail_at": cfg["wail_at"], "dampen_wail": cfg["dampen_wail"], "legendary": cfg["legendary"], "wail_recharge": cfg["wail_recharge"], "scream": cfg["scream"], "scream_once": cfg["scream_once"], "wail_dc": cfg["wail_dc"],
                 "catch_dc": CATCH_DC if cfg["place"] == "stairs" else None, "landing": LANDING if cfg["place"] == "stairs" else None,
                 "fortitude": cfg["fortitude"]}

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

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
             wail_recharge=False,       # her Wail recharges on a 5-6 at the start of her turn (the book: once a day)
             legendary=2,               # legendary actions a round (Joseph's idea, Dec 20): Kick (1), Quake (2); 0 = the plain banshee
             fortitude=True,            # Undead Fortitude, as a zombie's: a Con save to drop to 1 HP instead of 0
             no_potion=["Thun"],        # Thun drank his potion in the peryton fight (Joseph, Dec 20)
             # on the face-stairs, single file, front to back (Joseph: nobody can move around on the trapped stairs)
             file=["Thun", "Blaze", "G'Norma", "Nokka", "Iver"],
             party_at=[[1, 1], [2, 1], [1, 2], [3, 1], [2, 2]], iago_at=[3, 2], banshee_at=[5, 5])

STAIR_DC = 13       # Kick (Str save) and Quake (Dex save): the golem's first-smash quake DC
CATCH_DC = 12       # Puzzles & Secrets: catch a hand coming out of the wall as you go over
LANDING = [(-5, 0), (-4, 0), (-3, 0)]   # the turn of the stair below her: 10-20 ft down, out of reach, no way back up mid-fight

def stairs_room(n):
    """The face-stairs as a line of steps: her step at x=0, the party's from x=1 up, and the landing below, cut off."""
    cells = [[x, 0] for x in range(1, n + 1)] + [[0, 0]] + [list(c) for c in LANDING]
    return cells

class BansheeFight(haunts.HauntFight):
    def banshee(s): return next((x for x in s.units if x.name == "Mara's Banshee" and x.up), None)
    def turn(s, u):
        if u.name == "Iago Drastrom" and u.up and not u.d.get("dampener_ready") and s.rng.randint(1, 6) == 1:
            u.d["dampener_ready"] = True   # recharges on a 1 at the start of his turn
        b = s.banshee()
        if u is b: b.d["la_left"] = s.t.get("legendary", 0)   # her pool refills at the start of her turn
        super().turn(u)
        if b and u is not b and b.up and not s.result: s.legendary(b)
    def off_the_stairs(s, x, why):
        """x goes over the edge: a hand in the wall may catch them; else they land on the turn below, 2d6 and prone."""
        if not s.t.get("on_stairs"): x.fx.add("prone"); s.log(f"   {x.name} is knocked prone ({why})"); return
        if s.save(x, "dex", CATCH_DC):
            x.fx.add("prone"); s.log(f"   {x.name} goes over the edge ({why}) but catches a hand in the wall"); return
        s.fall(x, why)
    def fall(s, x, why):
        """Down to the turn of the stair below her: 2d6 (a failed death save if they're already down), prone, out of the fight's reach."""
        free = [c for c in LANDING if c not in {u.pos for u in s.units if u is not x}]
        s.log(f"   {x.name} falls off the stairs ({why}) to the turn below")
        x.pos = free[0] if free else LANDING[0]; x.fx.add("prone"); x.d = dict(x.d, fallen=True)
        s.hurt(x, s.roll("2d6"), "the fall")
    def legendary(s, b):
        """Joseph's ideas (Dec 20): Quake (2): each character on the stairs, DC 13 Dex save or prone; failing by 5 or more
        slips off their step. Kick (1): the character beside her, DC 13 Str save or kicked off the stairs. She spends a
        Quake when three or more characters are still on the steps and standing, else kicks."""
        if not b.d.get("la_left"): return
        pcs = [x for x in s.foes_of(b) if x.up]
        on_steps = [x for x in pcs if not x.d.get("fallen")]
        standing = [x for x in on_steps if "prone" not in x.fx]
        if b.d["la_left"] >= 2 and len(standing) >= 3:
            b.d["la_left"] -= 2; s.log("  (legendary) Quake")
            for x in on_steps:
                r = s.d20() + x.saves.get("dex", 0)
                if r >= STAIR_DC: continue
                if STAIR_DC - r >= 5: s.off_the_stairs(x, "the quake")
                else: x.fx.add("prone"); s.log(f"   {x.name} is knocked prone (the quake)")
            return
        near = [x for x in on_steps if s.dist(b, x) <= 1]
        if near:
            b.d["la_left"] -= 1; x = near[0]; s.log(f"  (legendary) Kick at {x.name}")
            if not s.save(x, "str", STAIR_DC): s.off_the_stairs(x, "a kick")
    def hurt(s, t, n, src, magic=False):
        if t.name == "Mara's Banshee" and t.up and s.t.get("fortitude") and n >= t.hp:
            radiant = any(w in src for w in ("smite", "Starry Wisp"))
            if not radiant and s.save(t, "con", 5 + n):   # Undead Fortitude (zombie); crits aren't seen here, so they don't stop it
                s.log(f"   {src} would finish her, but she clings on (Undead Fortitude)"); t.hp = 1; return
        super().hurt(t, n, src, magic)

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
    if cfg["place"] == "stairs":   # single file down the face-stairs; she lies on the step below the first of them
        order = [n for n in cfg["file"] if n in [u.name for u in us]]
        g = grid.Grid(haunts.box(1, 1, "the face-stairs"))
        g.cells = {tuple(c) for c in stairs_room(len(order))}
        for u in us:
            if u.name in order: u.pos = (order.index(u.name) + 1, 0); u.d = dict(u.d, speed_sq=0)   # Joseph: no mobility at all
        b.pos = (0, 0)
        return us, g
    return us, grid.Grid(haunts.box(8, 8, "Amethyst Cavity"))

def setup(over=None):
    cfg = {**SCENE, **(over or {})}
    return cfg, {**cfg.get("tactics", {}), "on_stairs": cfg["place"] == "stairs", "visage": cfg["visage"],
                 "wail_at": cfg["wail_at"], "dampen_wail": cfg["dampen_wail"], "legendary": cfg["legendary"], "wail_recharge": cfg["wail_recharge"],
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

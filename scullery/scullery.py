"""Mother Scullery (the fallen brownie, NPCs & Entities) vs the level-2 party, in the Kitchen (Room 10, her home
hearth) and the First-Floor Hall (Room 9) outside it*. Runs on ../lib/engine.py through ../lib/haunts.py.
python3 scullery.py --log --seed 7           one fight, blow by blow
python3 scullery.py --fights 2000            counts over many fights
python3 scullery.py '{"flee_at": 0.5}'       she takes Flue Stride up the chimney at half HP (counted as "fled")
Stat block: ../lib/monsters/mother_scullery.json."""
import json, math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import engine, grid, haunts, house

SCENE = dict(party=["Thun", "Blaze", "G'Norma", "Nokka", "Iver"], level=2,   # Fauna out, as in the other sims
             flee_at=None,    # fraction of her HP at which she leaves by Flue Stride (if it's recharged); None = fights on
             # she comes out of the kitchen hearth (stack 6)*; the party comes from the hall
             scullery_at=[12, 12], party_at=[[10, 12], [10, 11], [9, 12], [9, 11], [9, 10]])

FIRE = ("skillet's fire", "Cinders", "Grease", "Soot")

class KitchenFight(haunts.HauntFight):
    def attack(s, a, t, w, adv=0, extra=None):
        if "blinded" in a.fx: adv -= 1
        if "blinded" in t.fx: adv += 1
        return super().attack(a, t, w, adv, extra)
    def hurt(s, t, n, src, magic=False):
        if t.name == "Blaze" and any(w in src for w in FIRE): n //= 2   # tiefling: Hellish Resistance
        super().hurt(t, n, src, magic)
    def check(s):
        super().check()
        m = next((x for x in s.units if x.name == "Mother Scullery"), None)
        if m and m.gone and s.result == "win": s.result = "fled"

def cone(f, me, t):
    """Who a 15-ft cone aimed at t catches: t, and anyone within 3 squares of her within about 27 degrees of the line
    to t (a 5e cone is as wide as it is long)*."""
    vx, vy = t.pos[0] - me.pos[0], t.pos[1] - me.pos[1]
    out = []
    for x in f.foes_of(me):
        if f.dist(me, x) > 3: continue
        ux, uy = x.pos[0] - me.pos[0], x.pos[1] - me.pos[1]
        if x is t or (math.hypot(ux, uy) and math.degrees(abs(math.atan2(vx * uy - vy * ux, vx * ux + vy * uy))) <= 27): out.append(x)
    return out

def scullery(f, me):
    """Each turn: recharge rolls; flee by Flue Stride if hurt enough (option); a cone (Grease first, then Soot) when it
    would catch two or more; otherwise her Multiattack: the skillet at someone in reach (lowest AC) plus Scorching Cinders
    at the same target*."""
    d = me.d
    for k, lo in (("grease", 5), ("soot", 5), ("stride", 4)):
        if not d.get(k + "_ready", True) and f.rng.randint(1, 6) >= lo: d[k + "_ready"] = True
    if f.t.get("flee_at") and me.hp <= me.max * f.t["flee_at"] and d.get("stride_ready", True):
        me.gone = True; f.log("   Flue Stride: she vanishes up the chimney"); return
    me.target = engine.pick_target(f, me)
    if not me.target: return
    t = me.target
    for k, dc, ab, dmg, fx, name in (("grease", 13, "dex", "3d6", "prone", "Scorching Grease"), ("soot", 12, "con", "2d6", "blinded", "Soot and Cinder Cloud")):
        if d.get(k + "_ready", True) and f.dist(me, t) <= 3:
            hit = cone(f, me, t)
            if len(hit) >= 2:
                d[k + "_ready"] = False; f.log(f"   {name} ({len(hit)} caught)")
                for x in hit:
                    if not f.save(x, ab, dc):
                        x.fx.add(fx); f.hurt(x, f.roll(dmg), name, magic=True)
                        if x.up: f.log(f"   {x.name} is {fx}")
                return
    if f.approach(me, t, 1):
        if f.attack(me, t, d["weapon"]) and t.up: f.hurt(t, f.roll("1d6"), "Mother Scullery's skillet's fire", magic=True)
    if t.up and f.sees(me, t): f.attack(me, t, d["cinders"])

def units(cfg):
    pcs = engine.party(cfg["level"], cfg["party"])
    m = engine.monster("mother_scullery", brain=scullery)
    c = next(a for a in m.d["actions"] if a["name"] == "Scorching Cinders")
    m.d["cinders"] = dict(name="Scorching Cinders", hit=c["to_hit"], dmg=c["damage"], melee=False, magic=True, reach=5, range=30)
    m.pos = tuple(cfg["scullery_at"])
    for u, at in zip(pcs, cfg["party_at"]): u.pos = tuple(at)
    g = grid.Grid(house.room("10")); g.cells |= grid.Grid(house.room("9")).cells
    return pcs + [m], g

def setup(over=None):
    cfg = {**SCENE, **(over or {})}; return cfg, {**cfg.get("tactics", {}), "flee_at": cfg["flee_at"]}

def batch(over=None, n=2000, seed=1):
    cfg, t = setup(over); return engine.batch(lambda: units(cfg), t, n, seed, fight=KitchenFight)

def one_fight(over=None, seed=1):
    cfg, t = setup(over); f = KitchenFight(*units(cfg), t, seed=seed, log=True).run()
    return dict(result=f.result, rounds=f.round, log=["In the Kitchen"] + f.lines)

if __name__ == "__main__":
    a = sys.argv[1:]; over = json.loads(a.pop(0)) if a and a[0].startswith("{") else {}
    opt = lambda k, d: int(a[a.index(k) + 1]) if k in a else d
    if "--log" in a: print("\n".join(one_fight(over, opt("--seed", 1))["log"]))
    else: print(json.dumps(batch(over, opt("--fights", 2000), opt("--seed", 1)), indent=1))

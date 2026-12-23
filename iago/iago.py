"""Iago Drastrom vs the level-2 party, the night he climbs out of the grave they dug for Loren. Plain Python 3, stdlib only.
Runs on ../lib/engine.py through ../lib/haunts.py. His numbers: ../lib/monsters/iago_drastrom.json (partly a guess).
python3 iago.py --log --seed 7          one fight, blow by blow
python3 iago.py --fights 2000           counts over many fights
python3 iago.py '{"gasping": true}'     he's still half-suffocated: he starts at half HP
python3 iago.py '{"version": "level5"}' a bigger Iago (see VERSIONS)

VERSIONS (Dec 23, for Joseph to pick "a big deal, not boss-level"); every number past the doc's stat block is a guess:
  sheet   the stat block in NPCs & Entities as it is: level 3, 39 HP, one axe swing, a smite on a hit (3 first-level slots)
  kit     the same level 3, plus what a level 3 Oathbreaker has that the sim left out: Dreadful Aspect (Channel Divinity,
          his action: everyone within 30 ft makes a DC 12 Wisdom save or is frightened of him for a minute; a frightened
          character can't move closer to him and gets a new save only when it ends its turn more than 30 ft away)
          and Lay on Hands (15 HP on himself, his action, once he's at 40% HP or less)
  level4  kit at level 4: 52 HP, Str 18 (his level 4 increase), axe +6 for 1d12+4, Lay on Hands 20
  level5  kit at level 5: 65 HP, Str 18, Extra Attack (two swings), axe +7 for 1d12+4, 4 first- and 2 second-level
          slots (a second-level smite is 3d8, used first), Dreadful Aspect DC 13, Lay on Hands 25"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import engine, grid, haunts

SCENE = dict(party=["Thun", "Blaze", "G'Norma", "Nokka", "Iver"], level=2, gasping=False, version="sheet", hunt_casters=False,
             party_at=[[2, 2], [3, 2], [2, 1], [4, 1], [3, 1]], iago_at=[3, 5])   # on the grounds, a few steps from the grave

_KIT = dict(aspect_dc=12, loh=15)
VERSIONS = dict(
    sheet=dict(),
    kit=dict(_KIT),
    level4=dict(_KIT, hp=52, hit=6, dmg="1d12+4", loh=20),
    level5=dict(_KIT, hp=65, hit=7, dmg="1d12+4", loh=25, attacks=2, slots2=2, slots=4, aspect_dc=13),
)


class IagoFight(haunts.HauntFight):
    """Dreadful Aspect's fear: a frightened character can't move closer to Iago, and only shakes it off when it ends
    a turn more than 30 ft (6 squares) from him. It ends after a minute (10 rounds)."""
    def iago(s): return next((x for x in s.units if x.d.get("is_iago")), None)
    def approach(s, a, goal, sq=1):
        i = s.iago()
        if a.d.get("iago_fear") and i and i.up and s.dist(a, i) <= 6:
            if s.within(a, goal, sq): return True
            if goal is i or s.grid.dist(goal.pos, i.pos) < s.dist(a, i): return False   # every useful step is a step closer
        return super().approach(a, goal, sq)
    def turn(s, u):
        super().turn(u)
        fear = u.d.get("iago_fear")
        if not fear or not u.up: return
        i = s.iago()
        if s.round >= fear["until"] or (i and s.dist(u, i) > 6 and s.save(u, "wis", fear["dc"])):
            u.d["iago_fear"] = None; u.fx.discard("frightened"); s.log(f"  {u.name} is no longer frightened of Iago")


def blackguard(f, me):
    """Iago as a foe: Dreadful Aspect on his first turn if two or more of the party are within 30 ft; Lay on Hands on
    himself once he's at 40% HP or less; otherwise his axe, as many swings as he has, a smite on every hit while he has slots."""
    if me.d.get("aspect_dc") and me.res.get("aspect", 0):
        near = [x for x in f.foes_of(me) if f.within(me, x, 6)]
        if len(near) >= 2:
            me.res["aspect"] = 0; f.log(f"   Iago's Dreadful Aspect (DC {me.d['aspect_dc']})")
            for x in near:
                if not f.save(x, "wis", me.d["aspect_dc"]):
                    x.fx.add("frightened"); x.d["fear_dc"] = 99   # haunts' every-turn save doesn't apply to this fear
                    x.d["iago_fear"] = dict(dc=me.d["aspect_dc"], until=f.round + 10); f.log(f"   {x.name} is frightened of Iago")
            return
    if me.res.get("lay", 0) and me.hp <= 0.4 * me.max:
        n = min(me.res["lay"], me.max - me.hp); me.res["lay"] -= n; f.heal(me, n, "Iago's Lay on Hands"); return
    for _ in range(me.d.get("attacks", 1)):
        me.target = hunt(f, me) if f.t.get("hunt_casters") else engine.pick_target(f, me)
        if not me.target or not f.approach(me, me.target, 1): return
        if f.attack(me, me.target, me.d["weapon"]) and me.target.up:
            if me.res.get("slots2", 0): me.res["slots2"] -= 1; f.hurt(me.target, f.roll("3d8"), "Iago's smite", magic=True)
            elif me.res["slots"]: me.res["slots"] -= 1; f.hurt(me.target, f.roll("2d8"), "Iago's smite", magic=True)


CASTERS = ("sorcerer", "bard", "artificer")
def hunt(f, me):
    """hunt_casters: he goes for the nearest spellcaster still standing (Iver, G'Norma, Nokka), walking past the others."""
    casters = [x for x in f.foes_of(me) if x.d.get("class") in CASTERS]
    if not casters: return engine.pick_target(f, me)
    near = [x for x in casters if f.within(me, x, 1)]
    if me.target in near: return me.target
    return min(near or casters, key=lambda x: (f.dist(me, x), x.hp))


def units(cfg):
    pcs = engine.party(cfg["level"], cfg["party"])
    v = {**VERSIONS[cfg["version"]], **cfg.get("iago", {})}
    i = engine.monster("iago_drastrom", brain=blackguard)
    i.d["is_iago"] = True
    if "hp" in v: i.hp = i.max = v["hp"]
    i.d["weapon"] = dict(i.d["weapon"], hit=v.get("hit", i.d["weapon"]["hit"]), dmg=v.get("dmg", i.d["weapon"]["dmg"]))
    for k in ("attacks", "aspect_dc"):
        if k in v: i.d[k] = v[k]
    i.res.update(slots=v.get("slots", i.d["slots"]), slots2=v.get("slots2", 0), aspect=1, lay=v.get("loh", 0))
    if cfg["gasping"]: i.hp = i.max // 2
    for u, at in zip(pcs, cfg["party_at"]): u.pos = tuple(at)
    i.pos = tuple(cfg["iago_at"])
    return pcs + [i], grid.Grid(haunts.box(8, 8, "the grounds"))

def setup(over=None):
    cfg = {**SCENE, **(over or {})}
    v = {**VERSIONS[cfg["version"]], **cfg.get("iago", {})}
    t = {"hunt_casters": cfg["hunt_casters"], **cfg.get("tactics", {})}
    if v.get("aspect_dc"): t.setdefault("melee_throw", True)   # a frightened melee character who can't close in throws instead
    return cfg, t

def batch(over=None, n=2000, seed=1):
    cfg, t = setup(over); return engine.batch(lambda: units(cfg), t, n, seed, fight=IagoFight)

def one_fight(over=None, seed=1):
    cfg, t = setup(over); f = IagoFight(*units(cfg), t, seed=seed, log=True).run()
    return dict(result=f.result, rounds=f.round, log=["On the grounds, by the open grave"] + f.lines)

if __name__ == "__main__":
    a = sys.argv[1:]; over = json.loads(a.pop(0)) if a and a[0].startswith("{") else {}
    opt = lambda k, d: int(a[a.index(k) + 1]) if k in a else d
    if "--log" in a: print("\n".join(one_fight(over, opt("--seed", 1))["log"]))
    else: print(json.dumps(batch(over, opt("--fights", 2000), opt("--seed", 1)), indent=1))

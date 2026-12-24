"""Mother Scullery (the fallen brownie, NPCs & Entities) vs the level-2 party, in the Kitchen (Room
10, her home hearth) and the First-Floor Hall (Room 9) outside it*. Runs on ../lib/engine.py through
../lib/haunts.py. python3 scullery.py --log --seed 7           one fight, blow by blow
python3 scullery.py --fights 2000            counts over many fights
python3 scullery.py '{"flee_at": null}'      she never leaves (by default she ducks up the chimney
at half HP, counted as "fled") Stat block: ../lib/monsters/mother_scullery.json."""

import json
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import engine
import grid
import haunts
import house

# Fauna out, as in the other sims
SCENE = {
    "party": ["Thun", "Blaze", "G'Norma", "Nokka", "Iver"],
    "level": 2,
    # Joseph, 2026-12-22: she doesn't fight to the end. At this fraction of her HP she
    # steps into the
    "flee_at": 0.5,
    # hearth and smoke-rides away (Smoke Ride needs no recharge); None = she fights on*
    # the kitchen hearth on stack 6 (the map's f1_stacks); she never strays more than a
    # step from it
    "hearth": [12, 12],
    # she comes out of the kitchen hearth (stack 6)*; the party comes from the hall
    "scullery_at": [12, 11],
    "party_at": [[10, 12], [10, 11], [9, 12], [9, 11], [9, 10]],
}

FIRE = ("skillet's fire", "Cinders", "Grease", "Soot")


class KitchenFight(haunts.HauntFight):
    """Mother Scullery's fight: a blinded attacker has disadvantage and a blinded target gives
    advantage, Blaze resists her fire (Hellish Resistance), and her escape counts as fled, not a
    win."""
    def attack(self, a, t, w, adv=0, extra=None):
        if "blinded" in a.fx: adv -= 1  # noqa: E701  # pylint: disable=multiple-statements
        if "blinded" in t.fx: adv += 1  # noqa: E701  # pylint: disable=multiple-statements
        return super().attack(a, t, w, adv, extra)

    def hurt(self, t, n, src, magic=False):
        # tiefling: Hellish Resistance
        if t.name == "Blaze" and any(w in src for w in FIRE):
            n //= 2
        super().hurt(t, n, src, magic)

    def check(self):
        super().check()
        m = next((x for x in self.units if x.name == "Mother Scullery"), None)
        if m and m.gone and self.result == "win":
            self.result = "fled"


def cone(f, me, t):
    """Who a 15-ft cone aimed at t catches: t, and anyone within 3 squares of her within about 27
    degrees of the line to t (a 5e cone is as wide as it is long)*."""
    vx, vy = t.pos[0] - me.pos[0], t.pos[1] - me.pos[1]
    out = []
    for x in f.foes_of(me):
        if f.dist(me, x) > 3: continue  # noqa: E701  # pylint: disable=multiple-statements
        ux, uy = x.pos[0] - me.pos[0], x.pos[1] - me.pos[1]
        if x is t or (
            math.hypot(ux, uy)
            and math.degrees(abs(math.atan2(vx * uy - vy * ux, vx * ux + vy * uy))) <= 27
        ):
            out.append(x)
    return out


def scullery(f, me):
    """Joseph, 2026-12-22: she stays within reach of the chimney so she can duck out whenever she
    wants. Each turn: recharge rolls; at flee_at she steps into the hearth and is gone; else she
    takes the square beside the hearth that puts the most characters in her reach, then a cone
    (Grease first, then Soot) if it would catch two or more, else her Multiattack: the skillet at
    someone beside her (lowest AC) plus Scorching Cinders (at the same target, or the nearest
    character she can see if nobody is beside her)."""
    d = me.d
    hearth = tuple(f.t["hearth"])
    for k in ("grease", "soot"):
        if not d.get(k + "_ready", True) and f.rng.randint(1, 6) >= 5:
            d[k + "_ready"] = True
    if f.t.get("flee_at") and me.hp <= me.max * f.t["flee_at"]:
        me.gone = True
        f.log("   she steps into the hearth and rides the smoke away")
        return
    foes = f.foes_of(me)
    if not foes: return  # noqa: E701  # pylint: disable=multiple-statements
    taken = f.taken(me)
    spots = [c for c in f.grid.cells if f.grid.dist(c, hearth) <= 1 and c not in taken]
    if spots:  # *she moves freely between these squares (no opportunity attacks counted)
        me.pos = max(
            spots,
            key=lambda c: (
                sum(f.grid.dist(c, x.pos) <= 1 for x in foes),
                -min(f.grid.dist(c, x.pos) for x in foes),
                c == me.pos,
            ),
        )
    close = [x for x in foes if f.within(me, x, 1)]
    t = min(close, key=lambda x: (x.ac, x.hp)) if close else min(foes, key=lambda x: f.dist(me, x))
    for k, dc, ab, dmg, fx, name in (
        ("grease", 13, "dex", "3d6", "prone", "Scorching Grease"),
        ("soot", 12, "con", "2d6", "blinded", "Soot and Cinder Cloud"),
    ):
        if d.get(k + "_ready", True) and f.dist(me, t) <= 3:
            hit = cone(f, me, t)
            if len(hit) >= 2:
                d[k + "_ready"] = False
                f.log(f"   {name} ({len(hit)} caught)")
                for x in hit:
                    if not f.save(x, ab, dc):
                        x.fx.add(fx)
                        f.hurt(x, f.roll(dmg), name, magic=True)
                        if x.up:
                            f.log(f"   {x.name} is {fx}")
                return
    if close and f.attack(me, t, d["weapon"]) and t.up:
        f.hurt(t, f.roll("1d6"), "Mother Scullery's skillet's fire", magic=True)
    if t.up and f.sees(me, t) and f.dist(me, t) <= 6:
        f.attack(me, t, d["cinders"])


def units(cfg):
    """The fight's combatants and room, from its settings (cfg): the party and Mother Scullery with
    her Scorching Cinders, in the Kitchen and the hall outside it."""
    pcs = engine.party(cfg["level"], cfg["party"])
    m = engine.monster("mother_scullery", brain=scullery)
    c = next(a for a in m.d["actions"] if a["name"] == "Scorching Cinders")
    m.d["cinders"] = {
        "name": "Scorching Cinders",
        "hit": c["to_hit"],
        "dmg": c["damage"],
        "melee": False,
        "magic": True,
        "reach": 5,
        "range": 30,
    }
    m.pos = tuple(cfg["scullery_at"])
    for u, at in zip(pcs, cfg["party_at"]):
        u.pos = tuple(at)
    g = grid.Grid(house.room("10"))
    g.cells |= grid.Grid(house.room("9")).cells
    return pcs + [m], g


def setup(over=None):
    cfg = {**SCENE, **(over or {})}
    return cfg, {**cfg.get("tactics", {}), "flee_at": cfg["flee_at"], "hearth": cfg["hearth"]}


def batch(over=None, n=2000, seed=1):
    cfg, t = setup(over)
    return engine.batch(lambda: units(cfg), t, n, seed, fight=KitchenFight)


def one_fight(over=None, seed=1):
    cfg, t = setup(over)
    f = KitchenFight(*units(cfg), t, seed=seed, log=True).run()
    return {"result": f.result, "rounds": f.round, "log": ["In the Kitchen"] + f.lines}


def main():
    """The command line (see the top of this file)."""
    a = sys.argv[1:]
    over = json.loads(a.pop(0)) if a and a[0].startswith("{") else {}

    def opt(k, d):
        return int(a[a.index(k) + 1]) if k in a else d
    if "--log" in a:
        print("\n".join(one_fight(over, opt("--seed", 1))["log"]))
    else:
        print(json.dumps(batch(over, opt("--fights", 2000), opt("--seed", 1)), indent=1))


if __name__ == "__main__":
    main()

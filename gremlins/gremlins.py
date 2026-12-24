"""The gremlins in the Wine Cellar (Room 27) vs the level-2 party. Plain Python 3, stdlib only. Runs
on ../lib/engine.py through ../lib/haunts.py.
python3 gremlins.py --log --seed 7                 one fight, blow by blow
python3 gremlins.py --fights 2000                  counts over many fights
python3 gremlins.py '{"count": 8, "returns": 2}' --fights 2000
Stat blocks: ../lib/monsters/gremishka.json and gremishka_swarm.json (partly unchecked: see their
notes).
"""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import engine
import grid
import haunts
import house

# Fauna: Heather wanders off
SCENE = {
    "room": "27",
    "party": ["Thun", "Blaze", "G'Norma", "Nokka", "Iver"],
    "level": 2,
    "count": 3,  # Joseph, 2026-12-22: three
    # times they've reformed since being killed (once, in the October 24 fight)
    "returns": 1,
    # a guess at "come back stronger", per return
    "stronger": {"hp": 5, "to_hit": 1, "damage": 1},
    # Magic Allergy: each gremlin reacts once to a spell cast within 30 ft
    "allergy": True,
    # the casters cast nothing (no cantrips either) and fight with weapons instead
    "hold_spells": False,
    # the party comes down the stairs at the west end; the meowing comes from the back (east) corner
    "party_at": [[4, 12], [4, 13], [4, 11], [5, 12], [5, 13]],
    "gremlins_at": [
        [11, 14],
        [11, 13],
        [10, 14],
        [11, 12],
        [10, 13],
        [10, 12],
        [9, 14],
        [9, 13],
        [11, 11],
        [10, 11],
    ],
}

# the party's spell attack rolls
SPELL_ATTACKS = ("Starry Wisp", "Sorcerous Burst", "Fire Bolt", "Produce Flame")


class CellarFight(haunts.HauntFight):
    """The Wine Cellar fight: the gremlins' Magic Allergy to spells cast nearby, and the swarms it
    can make, which take half damage from weapons and turn spell attacks aside."""
    def on_cast(self, caster):
        """Magic Allergy (VRGtR): right after a spell within 30 ft, each gremlin that hasn't reacted
        yet today rolls a d6."""
        if not self.t.get("allergy"): return  # noqa: E701  # pylint: disable=multiple-statements
        for g in [
            x for x in self.units if x.d.get("allergy_left") and x.up and self.dist(x, caster) <= 6
        ]:
            g.d["allergy_left"] = False
            r = self.rng.randint(1, 6)
            if r <= 2:
                self.log(f"   {g.name} sparks: a burst of raw magic")
                for x in [x for x in self.units if x.up and x is not g and self.dist(x, g) <= 6]:
                    if not self.save(x, "con", 10):
                        self.hurt(x, self.roll("1d6"), f"{g.name}'s burst", magic=True)
            elif r <= 4:
                self.heal(g, self.roll("1d6"), f"{g.name} feeds on the spell")
            else:
                self.log(f"   {g.name} EXPLODES into a swarm")
                g.hp = 0
                g.gone = True
                sw = engine.monster(
                    "gremishka_swarm", brain=haunts.gremlin, name=f"Swarm from {g.name}"
                )
                # a swarm: weapons do half (handled in hurt below)
                sw.d["resist_physical"] = True
                sw.d["speed_sq"] = 5
                # 1d6+2 piercing (plus the force) at half HP or less
                sw.d["half_damage"] = sw.d["actions"][0]["half_damage"]
                # Limited Spell Immunity: it passes saves against spells
                for ab in ("wis", "dex", "cha"):
                    sw.saves[ab] = 30
                sw.pos = g.pos
                self.join(sw, g)

    def attack(self, a, t, w, adv=0, extra=None):
        if t.d.get("resist_physical") and t.up and any(x in w["name"] for x in SPELL_ATTACKS):
            self.log(f"   {a.name}'s {w['name']} misses the swarm (Limited Spell Immunity)")
            # Spell Redirection: the spell hits another creature of its choice within 30 ft
            if not t.reacted:
                others = [
                    x
                    for x in self.units
                    if x.side == "party" and x.up and self.dist(t, x) <= 6 and self.sees(t, x)
                ]
                if others:
                    t.reacted = True
                    v = min(others, key=lambda x: x.hp)
                    self.log(f"   {t.name} turns it on {v.name}")
                    self.hurt(
                        v,
                        self.roll(w["dmg"]),
                        f"{a.name}'s {w['name']} (turned by the swarm)",
                        magic=True,
                    )
            return False
        return super().attack(a, t, w, adv, extra)

    def hurt(self, t, n, src, magic=False):
        if t.d.get("resist_physical") and t.up:
            # weapons do half
            if not any(w in src for w in haunts.SPELL_WORDS + ("smite", "burst")):
                n //= 2
        super().hurt(t, n, src, magic)


def units(cfg):
    """The fight's combatants and room, from its settings (cfg): the party (weapons only if
    hold_spells) and the gremlins, raised by the stronger settings once per return."""
    pcs = engine.party(cfg["level"], cfg["party"])
    # nothing magical to set the gremlins off: weapons only, no Cure Wounds either
    if cfg["hold_spells"]:
        for u in pcs:
            u.res["slots"] = u.res["sp"] = 0
            # throw the dagger or spear
            if u.d["ranged"].get("cantrip"):
                u.d = dict(u.d, ranged=dict(u.d["melee"], range=20))
    up = cfg["stronger"]
    k = cfg["returns"]
    gs = []
    for i in range(cfg["count"]):
        g = engine.monster("gremishka", brain=haunts.gremlin, name=f"Gremlin {i + 1}")
        g.hp = g.max = g.max + up["hp"] * k
        # Bite: 1d4+2 piercing plus 1d6 force
        w = g.d["weapon"]
        force = g.d["actions"][0]["extra"]
        g.d["weapon"] = dict(
            w,
            hit=w["hit"] + up["to_hit"] * k,
            dmg=f"{w['dmg']}+{force}" + (f"+{up['damage'] * k}" if k else ""),
        )
        g.d["allergy_left"] = True
        gs.append(g)
    for u, at in zip(pcs, cfg["party_at"]):
        u.pos = tuple(at)
    for u, at in zip(gs, cfg["gremlins_at"]):
        u.pos = tuple(at)
    return pcs + gs, grid.Grid(house.room(cfg["room"]))


def setup(over=None):
    cfg = {**SCENE, **(over or {})}
    t = {**cfg.get("tactics", {}), "allergy": cfg["allergy"]}
    if cfg["hold_spells"]:
        t.update(booming_blade=False, gnorma_table=False, faerie_fire=False)
    return cfg, t


def batch(over=None, n=2000, seed=1):
    cfg, t = setup(over)
    return engine.batch(lambda: units(cfg), t, n, seed, fight=CellarFight)


def one_fight(over=None, seed=1):
    cfg, t = setup(over)
    f = CellarFight(*units(cfg), t, seed=seed, log=True).run()
    return {"result": f.result, "rounds": f.round, "log": ["In the Wine Cellar"] + f.lines}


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

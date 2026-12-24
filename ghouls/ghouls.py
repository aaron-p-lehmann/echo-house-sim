"""Four ghouls, two at a time, in the Family Room (Room 22, third floor) vs the level-2 party
(Joseph, 2026-12-22: "4 modified ghouls (cause poisoned on scratch rather than paralyzed), two at a
time"). Runs on ../lib/engine.py through ../lib/haunts.py. Stat block:
../lib/monsters/ghoul_poison.json.
python3 ghouls.py --log --seed 7          one fight, blow by blow
python3 ghouls.py --fights 2000           counts over many fights
python3 ghouls.py '{"waves": "trickle"}'  a fresh ghoul comes in each time one drops, instead of a
                                          pair at a time
python3 ghouls.py '{"effect": "frightened"}'  their claws frighten instead of poisoning (never
paralysis: Joseph)
"""

import json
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
    "count": 4,
    "at_once": 2,
    # "pairs": the next two come in once both are down; "trickle": one comes in as each
    # drops
    "waves": "pairs",
    "poison_dc": 10,  # the ghoul's paralysis DC, kept for its claws' effect (a guess)
    # Joseph, 2026-12-22: never paralysis. "poisoned" (default) or "frightened"
    "effect": "poisoned",
    # the party comes in from the third-floor hall door (8, 6); the ghouls start, and the rest come
    # in, at the far east end* (where they come from isn't written down)
    "party_at": [[8, 6], [9, 6], [8, 5], [9, 5], [7, 5]],
    "ghouls_at": [[11, 5], [11, 6], [10, 4], [10, 6]],
}


class GhoulFight(haunts.HauntFight):
    """The ghouls' fight: a ghoul's hit can leave its target poisoned or frightened (the effect
    tactic), and reserve ghouls come in as others drop, one for one or a wave at a time."""
    def __init__(self, fighters, room, tactics=None, seed=1, log=False, rng=None, reserves=()):
        super().__init__(fighters, room, tactics, seed, log, rng)
        self.reserves = list(reserves)
        self.replaced = set()

    def attack(self, a, t, w, adv=0, extra=None):
        if "poisoned" in a.fx:
            adv -= 1  # poisoned: disadvantage on attack rolls
        hit = super().attack(a, t, w, adv, extra)
        fx = self.t["effect"]
        if (
            hit
            and a.d.get("ghoul")
            and t.up
            and fx not in t.fx
            and not self.save(t, "con" if fx == "poisoned" else "wis", self.t["poison_dc"])
        ):
            # frightened: haunts gives the save each turn
            t.fx.add(fx)
            t.d = dict(t.d, fear_dc=self.t["poison_dc"])
            self.log(f"   {t.name} is {fx}")
        return hit

    def turn(self, u):
        super().turn(u)
        if "poisoned" in u.fx and u.up and self.save(u, "con", self.t["poison_dc"]):
            u.fx.discard("poisoned")
            self.log(f"  {u.name} shakes off the poison")

    def spawn(self, after):
        g = self.reserves.pop(0)
        free = [c for c in self.t["entry"] if c not in self.taken(g)]
        cells = free or sorted(self.grid.cells - self.taken(g), key=lambda c: -c[0])
        g.pos = tuple(cells[0])
        self.log(f"   {g.name} comes in")
        self.join(g, after)

    def check(self):
        super().check()
        if self.result == "loss" or not self.reserves:
            return
        down = [g for g in self.units if g.d.get("ghoul") and not g.up and g not in self.replaced]
        if self.t["waves"] == "trickle":
            for g in down:
                if self.reserves:
                    self.replaced.add(g)
                    self.spawn(g)
        elif not any(g.up for g in self.units if g.d.get("ghoul")):
            for g in down[: self.t["at_once"]]:
                if self.reserves:
                    self.replaced.add(g)
                    self.spawn(g)
        if self.result == "win" and any(x.up for x in self.units if x.side == "foes"):
            self.result = None


def units(cfg):
    """The fight's combatants, room and reserves, from its settings (cfg): the party, the first
    ghouls in the Family Room, and the rest waiting to come in."""
    pcs = engine.party(cfg["level"], cfg["party"])
    gs = []
    for i in range(cfg["count"]):
        g = engine.monster("ghoul_poison", brain=engine.brute, name=f"Ghoul {i + 1}")
        g.d["ghoul"] = True
        gs.append(g)
    for u, at in zip(pcs, cfg["party_at"]):
        u.pos = tuple(at)
    for u, at in zip(gs[: cfg["at_once"]], cfg["ghouls_at"]):
        u.pos = tuple(at)
    return pcs + gs[:cfg["at_once"]], grid.Grid(house.room("22")), gs[cfg["at_once"]:]


def setup(over=None):
    cfg = {**SCENE, **(over or {})}
    return cfg, {
        **cfg.get("tactics", {}),
        "waves": cfg["waves"],
        "at_once": cfg["at_once"],
        "poison_dc": cfg["poison_dc"],
        "effect": cfg["effect"],
        "entry": [tuple(c) for c in cfg["ghouls_at"]],
    }


# engine.batch makes units() -> (units, grid); the reserves ride along on the Fight class
class _Batch:
    def __init__(self, cfg):
        self.cfg = cfg
        self.res = ()  # the reserves units() made last

    def __call__(self):
        us, g, res = units(self.cfg)
        self.res = res
        return us, g


def batch(over=None, n=2000, seed=1):
    cfg, t = setup(over)
    mk = _Batch(cfg)

    def fight(us, g, tac, rng=None):
        return GhoulFight(us, g, tac, rng=rng, reserves=mk.res)
    return engine.batch(mk, t, n, seed, fight=fight)


def one_fight(over=None, seed=1):
    cfg, t = setup(over)
    us, g, res = units(cfg)
    f = GhoulFight(us, g, t, seed=seed, log=True, reserves=res).run()
    return {"result": f.result, "rounds": f.round, "log": ["In the Family Room"] + f.lines}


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

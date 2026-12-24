"""Mara's physical form (reunited with her body, "Mara the armor") vs the level-2 party in the Tower
Chamber (Room 26), with her lair actions. Plain Python 3, stdlib only. Runs on ../lib/engine.py
through ../lib/haunts.py. python3 armor.py --log --seed 7                   one fight, blow by blow
python3 armor.py '{"held": false}' --fights 2000  freed from the pentagram (the cat walked it again)
python3 armor.py '{"iago": true}' --fights 2000   Iago fights beside the party (his Scream Dampener)
Her numbers: ../lib/monsters/lady_mara_silva.json; lair actions from NPCs & Entities."""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import engine
import grid
import haunts
import house

SCENE = {
    "party": ["Thun", "Blaze", "G'Norma", "Nokka", "Iver"],
    "level": 2,
    # the candles are down but the pentagram holds her body: she can't step out of it
    "held": True,
    "iago": False,  # Iago on the party's side
    # Joseph's ideas (Dec 20) for her: legendary actions a round (Kick, costs 1; Quake, costs 2;
    # haunts.EdgeFight), Undead Fortitude, and kicking or shaking people off the platform down the
    # open shaft (30 ft, 3d6) Kick uses her maneuver DC, 15
    "legendary": 2,
    "fortitude": True,
    "fall_dice": "3d6",
    "kick_dc": 15,
    "quake_dc": 13,
    "no_potion": ["Thun"],  # Thun drank his potion in the peryton fight
    # Room 26 is 4 x 4; the pentagram is drawn around the armor in the middle (a guess: the middle 2
    # x 2)
    "pentagram": [[0, 3], [1, 3], [0, 4], [1, 4]],
    "mara_at": [0, 4],
    "party_at": [[-1, 2], [2, 2], [-1, 5], [2, 5], [2, 3]],
    "iago_at": [-1, 3],
}

# the bottom of the tower shaft (5a): out of reach, no way back mid-fight
SHAFT = [[9, 9], [10, 9], [9, 10], [10, 10], [11, 9]]


class TowerFight(haunts.EdgeFight):
    """Mara's physical form in the Tower Chamber: an EdgeFight with her lair actions, never the same
    one twice running."""
    boss_name = "Lady Mara Silva"

    def lair(self):
        """Initiative 20 (she loses ties; here, the start of each round): never the same one twice
        running.
        1. Agonized Scream (Joseph, Dec 21): everyone within 30 ft, 1d10 psychic per Hit Die she's
           missing (12 HP each), DC 13 Wis half.
        2. Phantom Tactical Shift: she moves without provoking (no effect while held; the sim skips
           it then). (Warlord's Command needs an ally echo or guard; she has none here.)"""
        m = next((x for x in self.units if x.name == "Lady Mara Silva" and x.up), None)
        if not m: return  # noqa: E701  # pylint: disable=multiple-statements
        for x in self.units:
            if (
                x.name == "Iago Drastrom"
                and x.up
                and not x.d.get("dampener_ready")
                and self.rng.randint(1, 6) == 1
            ):
                x.d["dampener_ready"] = True
        missing = (m.max - m.hp) // (m.max // 5)
        if self.last_lair == "scream" or not missing:
            self.last_lair = "shift"
            self.log(" (lair) Phantom Tactical Shift")
            return
        self.last_lair = "scream"
        hit = [x for x in self.foes_of(m) if x.up and self.dist(m, x) <= 6]
        self.log(f" (lair) Agonized Scream ({missing}d10) at {len(hit)} within 30 ft")
        for t in hit:
            made = self.save(t, "wis", 13)
            n = self.roll(f"{missing}d10")
            n = n // 2 if made else n
            damp = haunts.dampener(self, t)
            if damp:
                n = int(n * (damp[1] if made else damp[0]))
            self.hurt(t, n, "Agonized Scream", magic=True)

    last_lair = None


def units(cfg):
    """The fight's combatants and room, from its settings (cfg): the party, Mara with her crossbow
    (held to the pentagram if cfg says so), and Iago when cfg says so; the room takes in the tower
    shaft."""
    pcs = engine.party(cfg["level"], cfg["party"])
    m = engine.monster("lady_mara_silva", brain=haunts.warlord)
    m.d["leader"] = True
    xb = next(a for a in m.d["actions"] if a["name"] == "Light Crossbow")
    m.d["crossbow"] = {
        "name": "light crossbow",
        "hit": xb["to_hit"],
        "dmg": xb["damage"],
        "melee": False,
        "magic": False,
        "reach": 5,
    }
    if cfg["held"]:
        m.d["held_to"] = {tuple(c) for c in cfg["pentagram"]}
    for u in pcs:
        if u.name in cfg["no_potion"]:
            u.res["potion"] = 0
            u.start["potion"] = 0
    us = pcs + [m]
    if cfg["iago"]:
        i = engine.monster("iago_drastrom", side="party", brain=haunts.ally)
        i.res["slots"] = i.d["slots"]
        i.d["dampener_ready"] = True
        i.pos = tuple(cfg["iago_at"])
        us.append(i)
    for u, at in zip(pcs, cfg["party_at"]):
        u.pos = tuple(at)
    m.pos = tuple(cfg["mara_at"])
    g = grid.Grid(house.room("26"))
    g.cells |= {tuple(c) for c in SHAFT}
    return us, g


def setup(over=None):
    cfg = {**SCENE, **(over or {})}
    return cfg, {
        **cfg.get("tactics", {}),
        "legendary": cfg["legendary"],
        "fortitude": cfg["fortitude"],
        "fall_dice": cfg["fall_dice"],
        "kick_dc": cfg["kick_dc"],
        "quake_dc": cfg["quake_dc"],
        "landing": SHAFT,
        "catch_dc": None,
        "feather_fall": True,
    }


def batch(over=None, n=2000, seed=1):
    cfg, t = setup(over)
    return engine.batch(lambda: units(cfg), t, n, seed, fight=TowerFight)


def one_fight(over=None, seed=1):
    cfg, t = setup(over)
    f = TowerFight(*units(cfg), t, seed=seed, log=True).run()
    return {"result": f.result, "rounds": f.round, "log": ["In the Tower Chamber"] + f.lines}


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

"""Mara's echo at breakfast in the Master's Library (Room 15) vs the level-2 party, with the
belladonna out. Plain Python 3, stdlib only.
python3 mara.py --log --seed 7              one fight, blow by blow
python3 mara.py --fights 2000               counts over many fights
python3 mara.py '{"guards": 0, "haste": "always"}' --fights 2000
Fresh belladonna makes her echo solid (Estate Metaphysics). Her numbers:
lib/monsters/lady_mara_silva.json.
"""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import engine
import grid
import house

# Joseph, 2026-12-13: moved here from Room 68 (now the small guest room), which is too small
SCENE = {
    "room": "15",
    "party": ["Thun", "Blaze", "G'Norma", "Nokka", "Iver"],
    "level": 2,
    # Joseph: two, one each side of the hall door, inside: one intercepts, one is the
    # sentinel
    "guards": 2,
    # Joseph, 2026-12-13: a screen hides her table from the hall door until knocked over
    "screen": True,
    # a ring of haste (Joseph left it off): None, "always", or "concentration"
    "haste": None,
    # Joseph, 2026-12-13: the party fights to save Chamas, Mara's table, not to kill guards. Freeing
    # him from the copper frame is an action next to him (d20 + Str or Dex + proficiency vs dc).
    # Joseph, 2026-12-19: the melee fighters cover whoever frees him (Nokka did best of the
    # casters). The rest is a guess: his square, 58 max HP (a veteran's) at 1 left, AC 10. None = no
    # Chamas: fight to drop her.
    "rescue": {
        "at": [2, 13],
        "exit": "13",
        "dc": 15,
        "rescuers": ["Nokka"],
        "max_hp": 58,
        "hp": 1,
        "ac": 10,
    },
    # where everyone starts, in squares of Room 15 (the hall door is on its east wall at (5, 10.5)).
    # Joseph: the guards flank the door inside and the party is all in the room, on the door side of
    # the screen. The squares themselves are a guess.
    "at": {
        "Lady Mara Silva": [3, 13],
        "Guard 1": [4, 9],
        "Guard 2": [4, 11],
        "Thun": [3, 10],
        "Blaze": [3, 11],
        "G'Norma": [2, 10],
        "Nokka": [2, 9],
        "Iver": [4, 10],
    },
}


def units(cfg):
    """The fight's combatants and room, from its settings (cfg): the party, Mara and her guards,
    Chamas if there's a rescue, and the screen unless cfg leaves it out."""
    pcs = engine.party(cfg["level"], cfg["party"])
    # her guards give up when she falls
    m = engine.monster("lady_mara_silva", brain=engine.fighter)
    m.d["leader"] = True
    guards = [
        engine.monster("mara_guard", brain=engine.bodyguard, name=f"Guard {i + 1}")
        for i in range(cfg["guards"])
    ]
    # Joseph: one keeps its reaction for Interception on her, one stops attackers (Sentinel)
    for i, g in enumerate(guards):
        g.d.update(
            ward=m.name,
            **({
                "interception": True,
                "saves_reaction": True,
            } if i % 2 == 0 else {"sentinel": True}),
        )
    us = pcs + [m] + guards
    r = cfg["rescue"]
    if r:
        c = engine.Unit(
            "Chamas",
            "captive",
            r["max_hp"],
            r["ac"],
            0,
            {},
            {"freed": False, "exit": r["exit"], "dc": r["dc"], "rescuers": r["rescuers"]},
            engine.captive,
            {},
            killable=False,
        )
        c.hp = r["hp"]
        cfg["at"] = {**cfg["at"], "Chamas": r["at"]}
        us.append(c)
    for u in us:
        u.pos = tuple(cfg["at"][u.name])
    g = grid.Grid(house.room(cfg["room"]))
    if not cfg["screen"]:
        g.furniture.pop("screen", None)
    return us, g


def setup(over=None):
    cfg = {**SCENE, **(over or {})}
    # Joseph: echoes can't be charmed or controlled
    return cfg, {"mindless": True, **cfg.get("tactics", {}), "haste": cfg["haste"]}


def batch(over=None, n=2000, seed=1):
    cfg, t = setup(over)
    return engine.batch(lambda: units(cfg), t, n, seed)


def one_fight(over=None, seed=1):
    cfg, t = setup(over)
    f = engine.Fight(*units(cfg), t, seed=seed, log=True).run()
    return {
        "result": f.result,
        "rounds": f.round,
        "log": [f"In the {house.room(cfg['room'])['name']}"] + f.lines,
    }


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

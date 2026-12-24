"""Iago Drastrom vs the level-2 party, the night he climbs out of the grave they dug for Loren.
Plain Python 3, stdlib only. Runs on ../lib/engine.py through ../lib/haunts.py. His numbers:
../lib/monsters/iago_drastrom.json (partly a guess).
python3 iago.py --log --seed 7          one fight, blow by blow
python3 iago.py --fights 2000           counts over many fights
python3 iago.py '{"gasping": true}'     he's still half-suffocated: he starts at half HP"""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import engine
import grid
import haunts

SCENE = {
    "party": ["Thun", "Blaze", "G'Norma", "Nokka", "Iver"],
    "level": 2,
    "gasping": False,
    # on the grounds, a few steps from the grave
    "party_at": [[2, 2], [3, 2], [2, 1], [4, 1], [3, 1]],
    "iago_at": [3, 5],
}


def units(cfg):
    pcs = engine.party(cfg["level"], cfg["party"])
    i = engine.monster("iago_drastrom", brain=haunts.blackguard)
    i.res["slots"] = i.d["slots"]
    if cfg["gasping"]: i.hp = i.max // 2  # noqa: E701  # pylint: disable=multiple-statements
    for u, at in zip(pcs, cfg["party_at"]):
        u.pos = tuple(at)
    i.pos = tuple(cfg["iago_at"])
    return pcs + [i], grid.Grid(haunts.box(8, 8, "the grounds"))


def setup(over=None):
    cfg = {**SCENE, **(over or {})}
    return cfg, dict(cfg.get("tactics", {}))


def batch(over=None, n=2000, seed=1):
    cfg, t = setup(over)
    return engine.batch(lambda: units(cfg), t, n, seed, fight=haunts.HauntFight)


def one_fight(over=None, seed=1):
    cfg, t = setup(over)
    f = haunts.HauntFight(*units(cfg), t, seed=seed, log=True).run()
    return {
        "result": f.result,
        "rounds": f.round,
        "log": ["On the grounds, by the open grave"] + f.lines,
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

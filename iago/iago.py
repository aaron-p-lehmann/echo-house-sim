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
    iago = engine.monster("iago_drastrom", brain=haunts.blackguard)
    iago.res["slots"] = iago.data["slots"]
    if cfg["gasping"]: iago.hp = iago.max // 2  # noqa: E701  # pylint: disable=multiple-statements
    for unit, at in zip(pcs, cfg["party_at"]):
        unit.pos = tuple(at)
    iago.pos = tuple(cfg["iago_at"])
    return pcs + [iago], grid.Grid(haunts.box(8, 8, "the grounds"))


def setup(over=None):
    cfg = {**SCENE, **(over or {})}
    return cfg, dict(cfg.get("tactics", {}))


def batch(over=None, runs=2000, seed=1):
    cfg, tactics = setup(over)
    return engine.batch(lambda: units(cfg), tactics, runs, seed, fight=haunts.HauntFight)


def one_fight(over=None, seed=1):
    cfg, tactics = setup(over)
    fight = haunts.HauntFight(*units(cfg), tactics, seed=seed, log=True).run()
    return {
        "result": fight.result,
        "rounds": fight.round,
        "log": ["On the grounds, by the open grave"] + fight.lines,
    }


def main():
    """The command line (see the top of this file)."""
    args = sys.argv[1:]
    over = json.loads(args.pop(0)) if args and args[0].startswith("{") else {}

    def opt(flag, default):
        return int(args[args.index(flag) + 1]) if flag in args else default
    if "--log" in args:
        print("\n".join(one_fight(over, opt("--seed", 1))["log"]))
    else:
        print(json.dumps(batch(over, opt("--fights", 2000), opt("--seed", 1)), indent=1))


if __name__ == "__main__":
    main()

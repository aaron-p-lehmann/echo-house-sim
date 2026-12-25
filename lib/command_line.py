"""The command line the fight sims share (banshee, gallery, ghouls, gremlins, iago, mara, scullery):
    python3 -m gallery.gallery --log --seed 7          one fight, blow by blow
    python3 -m gallery.gallery --fights 2000 --seed 1  counts over many fights
    python3 -m gallery.gallery '{"heads": 4}' ...      settings first, as JSON"""

import collections.abc
import json
import sys

import lib.settings


def run(
    one_fight: collections.abc.Callable[[lib.settings.JsonObject, int], lib.settings.JsonObject],
    batch: collections.abc.Callable[[lib.settings.JsonObject, int, int], lib.settings.JsonObject],
) -> None:
    """Read the command line and run the sim: one_fight(settings, seed) -> its result with a "log",
    batch(settings, fights, seed) -> the counts, printed as JSON."""
    args = sys.argv[1:]
    over = json.loads(args.pop(0)) if args and args[0].startswith("{") else {}

    def opt(flag: str, default: int) -> int:
        return int(args[args.index(flag) + 1]) if flag in args else default
    if "--log" in args:
        print("\n".join(one_fight(over, opt("--seed", 1))["log"]))
    else:
        print(json.dumps(batch(over, opt("--fights", 2000), opt("--seed", 1)), indent=1))

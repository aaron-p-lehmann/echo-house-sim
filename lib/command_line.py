"""The command line the fight sims share (banshee, gallery, ghouls, gremlins, iago, mara, scullery):
    python3 -m gallery.gallery --log --seed 7          one fight, blow by blow
    python3 -m gallery.gallery --fights 2000 --seed 1  counts over many fights
    python3 -m gallery.gallery '{"heads": 4}' ...      settings first, as JSON"""

import collections.abc
import json
import sys

import lib.engine
import lib.settings
import party.load  # the parties in parties.json; Joseph's is the default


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


def run_with_party(
    one_fight: collections.abc.Callable[
        [list[lib.engine.Unit], lib.settings.JsonObject, int], lib.settings.JsonObject
    ],
    batch: collections.abc.Callable[
        [list[str], int, lib.settings.JsonObject, int, int], lib.settings.JsonObject
    ],
) -> None:
    """The command line of a fight on the settings, which is given its party when it's run (Joseph,
    Dec 23): settings changes first, as JSON, then --party (names with commas, or a party's name in
    parties.json; Joseph's by default), --level (2), --log, --seed and --fights. one_fight(pcs,
    changes, seed) -> its result with a "log"; batch(names, level, changes, fights, seed) -> the
    counts, printed as JSON."""
    args = sys.argv[1:]
    over = json.loads(args.pop(0)) if args and args[0].startswith("{") else {}

    def opt(flag: str, default: int) -> int:
        return int(args[args.index(flag) + 1]) if flag in args else default
    who = args[args.index("--party") + 1] if "--party" in args else None
    names = (
        party.load.PARTY
        if who is None
        else who.split(",") if "," in who else party.load.members(who)
    )
    level, seed = opt("--level", 2), opt("--seed", 1)
    if "--log" in args:
        print("\n".join(one_fight(lib.engine.party_units(level, names), over, seed)["log"]))
    else:
        print(json.dumps(batch(names, level, over, opt("--fights", 2000), seed), indent=1))

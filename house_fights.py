"""Every lineup fight on its own, the party fresh each time (full HP, slots, Lay on Hands, one
potion each). python3 house_fights.py [--runs 3000] [--level 2]. For fights in a row, with or
without rests, use lineup.py.
"""

import sys
import lineup

if __name__ == "__main__":
    args = sys.argv[1:]

    def opt(flag: str, default: int) -> int:
        return int(args[args.index(flag) + 1]) if flag in args else default
    for name in lineup.FIGHTS:
        if name == "golem": continue  # noqa: E701  # pylint: disable=multiple-statements
        print(lineup.report(name, opt("--runs", 3000), opt("--level", 2)).splitlines()[1].strip())

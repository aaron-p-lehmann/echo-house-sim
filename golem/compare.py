"""Compare variants of a scenario: win / retreat / wipe / timeout, deaths, rounds, staggers.

    python3 -m golem.compare barovia_thun_climbs --level 5 --sub blaze=vengeance "g'norma=valor"
    nokka=battle_smith \\
        --vary "web DC 17" '{"mutation_settings": {"blood_mutation": {"web_dc": 17}}}' \\
        --vary "no acid" '{"mutation_settings": {"blood_mutation": {"acid": null}}}'

The scenario as it is always runs first. A variant is JSON merged into the scenario: "rules",
"stats", "golem", "mutation_settings" and "strategies" (per character) are merged a key at a time;
anything else replaces; "_plan" changes the build plan (--plan) for that variant. --item
Blaze=weapon / Nokka=armor gives a +1 weapon (melee) or +1 armor. Same seeds for every variant, so
differences are the variant's.
"""

import argparse
import json
import multiprocessing

import pathlib

# pylint finds another folder's api.py
import golem.api  # pylint: disable=no-name-in-module
import lib.settings

ROOT = pathlib.Path(__file__).parent


def run(job: tuple[str, lib.settings.JsonObject]) -> list[str | float]:
    label, req = job
    result = golem.api.simulate(req)
    return [
        label,
        result["win"],
        result["retreat"],
        result["wipe"],
        result["timeout"],
        result["someone_dies"],
        result["rounds"],
        result["staggers"],
    ]


def main() -> None:
    """The command line (see the top of this file)."""
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("scenario", help="a file in scenarios/ (without .json)")
    ap.add_argument(
        "--level", type=int, default=None, help="party level (default: the stage's party file)"
    )
    ap.add_argument("--sub", nargs="*", default=[], help="subclasses to try, e.g. blaze=vengeance")
    ap.add_argument("--item", nargs="*", default=[], help="+1 items, e.g. Blaze=weapon Thun=weapon")
    ap.add_argument("--vary", nargs=2, action="append", default=[], metavar=("NAME", "JSON"))
    ap.add_argument("--fights", type=int, default=2000)
    ap.add_argument(
        "--plan", help="a build plan in plans/ (subclass, asi, item per character), e.g. tepest"
    )
    args = ap.parse_args()
    base = json.loads((ROOT / "scenarios" / f"{args.scenario}.json").read_text())
    level = args.level or golem.api.default_level(base)
    subs = dict(choice.split("=") for choice in args.sub)
    items = dict(choice.split("=") for choice in args.item)
    req = {
        "scenario": base,
        "level": level,
        "plan": args.plan,
        "subclasses": subs,
        "items": items,
        "fights": args.fights,
    }
    jobs = (
        [("as it is", req)]
        + [(name, {**req, "overrides": json.loads(js)}) for name, js in args.vary]
    )
    with multiprocessing.Pool() as pool:
        rows = pool.map(run, jobs)
    print(
        f"{args.scenario}, level {level}, {args.fights} fights each"
        + (f", subclasses {subs}" if subs else "")
        + "\n"
    )
    print("| Variant | Win | Retreat | Wipe | Timeout | Someone dies | Rounds | Staggers |")
    print("|---|---|---|---|---|---|---|---|")
    for row in rows:
        print(
            f"| {row[0]} | {row[1]:.0f}% | {row[2]:.0f}% | {row[3]:.0f}% | {row[4]:.0f}% |"
            f" {row[5]:.0f}% | {row[6]:.1f} | {row[7]:.1f} |"
        )


if __name__ == "__main__":
    main()

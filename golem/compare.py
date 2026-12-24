"""Compare variants of a scenario: win / retreat / wipe / timeout, deaths, rounds, staggers.

    python3 compare.py barovia_thun_climbs --level 5 --sub blaze=vengeance "g'norma=valor"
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
from multiprocessing import Pool

from pathlib import Path

# pylint finds another folder's api.py
from api import default_level, simulate  # pylint: disable=no-name-in-module

ROOT = Path(__file__).parent


def run(job):
    label, req = job
    r = simulate(req)
    return [
        label,
        r["win"],
        r["retreat"],
        r["wipe"],
        r["timeout"],
        r["someone_dies"],
        r["rounds"],
        r["staggers"],
    ]


def main():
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
    a = ap.parse_args()
    base = json.loads((ROOT / "scenarios" / f"{a.scenario}.json").read_text())
    level = a.level or default_level(base)
    subs = dict(s.split("=") for s in a.sub)
    items = dict(s.split("=") for s in a.item)
    req = {
        "scenario": base,
        "level": level,
        "plan": a.plan,
        "subclasses": subs,
        "items": items,
        "fights": a.fights,
    }
    jobs = (
        [("as it is", req)]
        + [(name, {**req, "overrides": json.loads(js)}) for name, js in a.vary]
    )
    with Pool() as p:
        rows = p.map(run, jobs)
    print(
        f"{a.scenario}, level {level}, {a.fights} fights each"
        + (f", subclasses {subs}" if subs else "")
        + "\n"
    )
    print("| Variant | Win | Retreat | Wipe | Timeout | Someone dies | Rounds | Staggers |")
    print("|---|---|---|---|---|---|---|---|")
    for r in rows:
        print(
            f"| {r[0]} | {r[1]:.0f}% | {r[2]:.0f}% | {r[3]:.0f}% | {r[4]:.0f}% | {r[5]:.0f}% |"
            f" {r[6]:.1f} | {r[7]:.1f} |"
        )


if __name__ == "__main__":
    main()

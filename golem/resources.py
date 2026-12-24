"""What a fight costs: outcomes, deaths and the resources each character has left.

    python3 -m golem.resources tepest_thun_climbs --level 6 --plan tepest_typical \\
        --start starts/example.json --rounds 10 --fights 1000

--start is a JSON file of what each character has going in, by name; anything left out is full:
    {"Thun": {"hp": 30, "ki": 2}, "G'Norma": {"slots": {"1": 1, "2": 0, "3": 1},
    "bardic_inspiration": 1}}
Keys: hp, slots (by spell level), ki, sorcery_points, lay_on_hands, bardic_inspiration, free_smite,
potions, buffs (already up, so not cast again: {"aid": 5, "longstrider": true, "fire_resistance":
true}; aid = its bonus HP, and hp counts it).
--rounds is how long the fight can go before it counts as a timeout.
--out writes the result in the same format: every character's median resources left (whole numbers,
the lower middle value), ready to be the next fight's --start, plus "_result" (outcomes, deaths,
rounds), which --start ignores.
"""

import argparse
import collections
import json
import statistics
from multiprocessing import Pool
from pathlib import Path

from golem import shared
from golem.golem_sim.fight import campaign
from lib import jsonfmt
from party.build_parties import party

ROOT = Path(__file__).parent


def one(job):
    party_data, scenario, seed = job
    result = campaign(party_data, scenario, seed)[0]
    return result["outcome"], len(result["dead"]), result["rounds"], result["left"]


def flat(left):
    # {"hp": 30, "slots": {1: 2, 3: 1}, ...} -> {"hp": 30, "slot 1": 2, "slot 3": 1, ...}
    out = {key: value for key, value in left.items() if key not in ("slots", "buffs")}
    out.update({f"level {lvl} slots": count for lvl, count in left.get("slots", {}).items()})
    return out


def main():
    """The command line (see the top of this file)."""
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("scenario")
    ap.add_argument("--level", type=int, required=True)
    ap.add_argument("--plan", help="a build plan in plans/, e.g. tepest_typical")
    ap.add_argument("--start", help="JSON file: what each character has going in (missing = full)")
    ap.add_argument("--rounds", type=int, help="the round limit (default: the scenario's)")
    ap.add_argument("--fights", type=int, default=1000)
    ap.add_argument("--out", help="write the result as JSON in the --start format")
    args = ap.parse_args()
    scenario = json.loads((ROOT / "scenarios" / f"{args.scenario}.json").read_text())
    if args.start:
        scenario["start"] = json.loads(Path(args.start).read_text(encoding="utf-8"))
    if args.rounds:
        scenario["rules"] = {**scenario.get("rules", {}), "max_rounds": args.rounds}
    plan = (
        {
            character: choices
            for character, choices in json.loads(
                (shared.PARTY / "plans" / f"{args.plan}.json").read_text()
            ).items()
            if not character.startswith("_")
        }
        if args.plan
        else {}
    )
    party_data = party(args.level, plan)
    no_rounds = {**scenario.get("rules", {}), "max_rounds": 0}
    full = campaign(party_data, {**scenario, "start": {}, "rules": no_rounds}, 0)[0]["start"]
    start = campaign(party_data, {**scenario, "rules": no_rounds}, 0)[0]["start"]
    with Pool() as pool:
        rs = pool.map(one, [(party_data, scenario, seed) for seed in range(args.fights)])
    total = len(rs)
    outcomes = collections.Counter(result[0] for result in rs)
    deaths = [result[1] for result in rs]
    print(
        f"{args.scenario}, level {args.level}, {total} fights"
        + (f", start {args.start}" if args.start else ", everyone full")
        + (f", {args.rounds}-round limit" if args.rounds else "")
    )
    print(
        f"\nWin {100 * outcomes['win'] / total:.0f}%"
        f" · retreat {100 * outcomes['retreat'] / total:.0f}%"
        f" · wipe {100 * outcomes['wipe'] / total:.0f}%"
        f" · timeout {100 * outcomes['timeout'] / total:.0f}%"
    )
    print(
        f"Deaths: median {statistics.median(deaths):g}, average {statistics.mean(deaths):.2f}, "
        "someone dies in"
        f" {100 * sum(fight_deaths > 0 for fight_deaths in deaths) / total:.0f}% of fights. "
        f"Rounds: median {statistics.median(result[2] for result in rs):g}."
    )
    print(
        "\nLeft at the end: median (middle half of fights), out of what they started with [full];"
        " pre-fight buffs count as spent"
    )
    for name in start:
        start_flat, full_flat = flat(start[name]), flat(full[name])
        rows = []
        for key in start_flat:
            if not full_flat.get(key) and not start_flat.get(key):
                continue
            vals = sorted(flat(result[3][name]).get(key, 0) for result in rs)
            q1, med, q3 = vals[total // 4], statistics.median(vals), vals[(3 * total) // 4]
            spread = f" ({q1:g}-{q3:g})" if q1 != q3 else ""
            rows.append(
                f"{key} {med:g}{spread} of {start_flat[key]}"
                + (f" [{full_flat[key]}]" if full_flat[key] != start_flat[key] else "")
            )
        print(f"  {name}: " + "; ".join(rows))
    if args.out:
        def median_low(xs):
            return statistics.median_low(sorted(xs))
        out = {
            "_result": {
                "fights": total,
                "win": outcomes["win"] / total,
                "retreat": outcomes["retreat"] / total,
                "wipe": outcomes["wipe"] / total,
                "timeout": outcomes["timeout"] / total,
                "median_deaths": statistics.median(deaths),
                "average_deaths": statistics.mean(deaths),
                "someone_dies": sum(fight_deaths > 0 for fight_deaths in deaths) / total,
                "median_rounds": statistics.median(result[2] for result in rs),
            }
        }
        for name, s0 in start.items():
            left = {
                resource: median_low(result[3][name][resource] for result in rs)
                for resource in s0
                # leave out what they never have
                if resource not in ("slots", "buffs") and (s0[resource] or full[name][resource])
            }
            ups = collections.Counter(buff for result in rs for buff in result[3][name]["buffs"])
            buffs = {
                buff: (
                    median_low(
                        result[3][name]["buffs"][buff]
                        for result in rs
                        if buff in result[3][name]["buffs"]
                    )
                    if buff == "aid"
                    else True
                )
                # up at the end of most fights
                for buff, count in ups.items()
                if count * 2 >= total
            }
            if buffs:
                left["buffs"] = buffs
            slots = {
                lvl
                for lvl in s0.get("slots", {})
                if s0["slots"][lvl] or full[name]["slots"].get(lvl)
            }
            if slots:
                left["slots"] = {
                    str(lvl): median_low(result[3][name]["slots"][lvl] for result in rs)
                    for lvl in sorted(slots)
                }
            out[name] = left
        Path(args.out).write_text(jsonfmt.dumps(out), encoding="utf-8")


if __name__ == "__main__":
    main()

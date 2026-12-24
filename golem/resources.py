"""What a fight costs: outcomes, deaths and the resources each character has left.

    ../.venv/bin/python resources.py tepest_thun_climbs --level 6 --plan tepest_typical \\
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

import shared
import jsonfmt
from build_parties import party
from golem_sim.fight import campaign

ROOT = Path(__file__).parent


def one(job):
    party_data, scenario, seed = job
    r = campaign(party_data, scenario, seed)[0]
    return r["outcome"], len(r["dead"]), r["rounds"], r["left"]


def flat(left):
    # {"hp": 30, "slots": {1: 2, 3: 1}, ...} -> {"hp": 30, "slot 1": 2, "slot 3": 1, ...}
    out = {k: v for k, v in left.items() if k not in ("slots", "buffs")}
    out.update({f"level {lvl} slots": n for lvl, n in left.get("slots", {}).items()})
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
    a = ap.parse_args()
    scenario = json.loads((ROOT / "scenarios" / f"{a.scenario}.json").read_text())
    if a.start:
        scenario["start"] = json.loads(Path(a.start).read_text(encoding="utf-8"))
    if a.rounds:
        scenario["rules"] = {**scenario.get("rules", {}), "max_rounds": a.rounds}
    plan = (
        {
            k: v
            for k, v in json.loads((shared.PARTY / "plans" / f"{a.plan}.json").read_text()).items()
            if not k.startswith("_")
        }
        if a.plan
        else {}
    )
    party_data = party(a.level, plan)
    no_rounds = {**scenario.get("rules", {}), "max_rounds": 0}
    full = campaign(party_data, {**scenario, "start": {}, "rules": no_rounds}, 0)[0]["start"]
    start = campaign(party_data, {**scenario, "rules": no_rounds}, 0)[0]["start"]
    with Pool() as pool:
        rs = pool.map(one, [(party_data, scenario, i) for i in range(a.fights)])
    n = len(rs)
    c = collections.Counter(r[0] for r in rs)
    deaths = [r[1] for r in rs]
    print(
        f"{a.scenario}, level {a.level}, {n} fights"
        + (f", start {a.start}" if a.start else ", everyone full")
        + (f", {a.rounds}-round limit" if a.rounds else "")
    )
    print(
        f"\nWin {100 * c['win'] / n:.0f}% · retreat {100 * c['retreat'] / n:.0f}% · wipe"
        f" {100 * c['wipe'] / n:.0f}% · timeout {100 * c['timeout'] / n:.0f}%"
    )
    print(
        f"Deaths: median {statistics.median(deaths):g}, average {statistics.mean(deaths):.2f}, "
        f"someone dies in {100 * sum(d > 0 for d in deaths) / n:.0f}% of fights. "
        f"Rounds: median {statistics.median(r[2] for r in rs):g}."
    )
    print(
        "\nLeft at the end: median (middle half of fights), out of what they started with [full];"
        " pre-fight buffs count as spent"
    )
    for name in start:
        s, f = flat(start[name]), flat(full[name])
        rows = []
        for key in s:
            if not f.get(key) and not s.get(key):
                continue
            vals = sorted(flat(r[3][name]).get(key, 0) for r in rs)
            q1, med, q3 = vals[n // 4], statistics.median(vals), vals[(3 * n) // 4]
            spread = f" ({q1:g}-{q3:g})" if q1 != q3 else ""
            rows.append(
                f"{key} {med:g}{spread} of {s[key]}" + (f" [{f[key]}]" if f[key] != s[key] else "")
            )
        print(f"  {name}: " + "; ".join(rows))
    if a.out:
        def median_low(xs):
            return statistics.median_low(sorted(xs))
        out = {
            "_result": {
                "fights": n,
                "win": c["win"] / n,
                "retreat": c["retreat"] / n,
                "wipe": c["wipe"] / n,
                "timeout": c["timeout"] / n,
                "median_deaths": statistics.median(deaths),
                "average_deaths": statistics.mean(deaths),
                "someone_dies": sum(d > 0 for d in deaths) / n,
                "median_rounds": statistics.median(r[2] for r in rs),
            }
        }
        for name, s0 in start.items():
            left = {
                k: median_low(r[3][name][k] for r in rs)
                for k in s0
                # leave out what they never have
                if k not in ("slots", "buffs") and (s0[k] or full[name][k])
            }
            ups = collections.Counter(b for r in rs for b in r[3][name]["buffs"])
            buffs = {
                b: (
                    median_low(r[3][name]["buffs"][b] for r in rs if b in r[3][name]["buffs"])
                    if b == "aid"
                    else True
                )
                # up at the end of most fights
                for b, k in ups.items()
                if k * 2 >= n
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
                    str(lvl): median_low(r[3][name]["slots"][lvl] for r in rs)
                    for lvl in sorted(slots)
                }
            out[name] = left
        Path(a.out).write_text(jsonfmt.dumps(out), encoding="utf-8")


if __name__ == "__main__":
    main()

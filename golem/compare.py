"""Compare variants of a scenario: win / retreat / wipe / timeout, deaths, rounds, staggers.

    python3 compare.py barovia_thun_climbs --level 5 --sub blaze=vengeance gnorma=valor nokka=battle_smith \\
        --vary "web DC 17" '{"mutation_settings": {"blood_mutation": {"web_dc": 17}}}' \\
        --vary "no acid" '{"mutation_settings": {"blood_mutation": {"acid": null}}}'

The scenario as it is always runs first. A variant is JSON merged into the scenario: "rules", "stats",
"golem", "mutation_settings" and "strategies" (per character) are merged a key at a time; anything else
replaces; "_plan" changes the build plan (--plan) for that variant. --item Blaze=weapon / Nokka=armor gives a +1 weapon (melee) or +1 armor. Same seeds for every
variant, so differences are the variant's.
"""
import argparse
import collections
import json
import re
import statistics
from multiprocessing import Pool
from pathlib import Path

from build_parties import party
from golem_sim.fight import campaign

ROOT = Path(__file__).parent


def merge(base, extra):
    out = dict(base)
    for k, v in extra.items():
        if k in ("rules", "stats", "golem"):
            out[k] = {**base.get(k, {}), **v}
        elif k in ("mutation_settings", "strategies"):
            out[k] = {**base.get(k, {})}
            for name, sub in v.items():
                out[k][name] = {**base.get(k, {}).get(name, {}), **sub}
        elif k == "_plan":                 # change the build plan: {"blaze": {"asi": {"4": {"str": 2}}}}
            out[k] = {n: {**base.get("_plan", {}).get(n, {}), **sub} for n, sub in v.items()}
        else:
            out[k] = v
    return out


def plus_one(d, item):
    d = dict(d)
    if item == "armor":
        d["ac"] += 1
    else:
        w = dict(d["melee"]); w["hit"] += 1
        w["dmg"] = re.sub(r"\+(\d+)$", lambda m: f"+{int(m.group(1)) + 1}", w["dmg"]) if "+" in w["dmg"] else w["dmg"] + "+1"
        d["melee"] = w
    return d


def run(job):
    label, scenario, level, subs, items, fights, plan = job
    P = party(level, {**plan, **scenario.get("_plan", {})}, **subs)
    for n, item in items.items():
        P[n] = plus_one(P[n], item)
    rs = [campaign(P, scenario, i)[0] for i in range(fights)]
    c = collections.Counter(r["outcome"] for r in rs)
    pct = lambda x: 100 * x / fights
    return [label, pct(c["win"]), pct(c["retreat"]), pct(c["wipe"]), pct(c["timeout"]),
            pct(sum(bool(r["dead"]) for r in rs)), statistics.mean(r["rounds"] for r in rs),
            statistics.mean(r["staggers"] for r in rs)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scenario", help="a file in scenarios/ (without .json)")
    ap.add_argument("--level", type=int, default=None, help="party level (default: the stage's party file)")
    ap.add_argument("--sub", nargs="*", default=[], help="subclasses to try, e.g. blaze=vengeance")
    ap.add_argument("--item", nargs="*", default=[], help="+1 items, e.g. Blaze=weapon Thun=weapon")
    ap.add_argument("--vary", nargs=2, action="append", default=[], metavar=("NAME", "JSON"))
    ap.add_argument("--fights", type=int, default=2000)
    ap.add_argument("--plan", help="a build plan in plans/ (subclass, asi, item per character), e.g. tepest")
    a = ap.parse_args()
    base = json.loads((ROOT / "scenarios" / f"{a.scenario}.json").read_text())
    level = a.level
    if level is None:
        from golem_sim.settings import load_stage
        pf = base.get("party_file") or load_stage(base.get("stage")).get("party_file", "parties/party_l2.json")
        level = int(re.search(r"l(\d+)", pf).group(1))
    subs = dict(s.split("=") for s in a.sub)
    items = dict(s.split("=") for s in a.item)
    plan = {k: v for k, v in json.loads((ROOT / "plans" / f"{a.plan}.json").read_text()).items()
            if not k.startswith("_")} if a.plan else {}
    jobs = [("as it is", base, level, subs, items, a.fights, plan)] + \
        [(name, merge(base, json.loads(js)), level, subs, items, a.fights, plan) for name, js in a.vary]
    with Pool() as p:
        rows = p.map(run, jobs)
    print(f"{a.scenario}, level {level}, {a.fights} fights each" + (f", subclasses {subs}" if subs else "") + "\n")
    print("| Variant | Win | Retreat | Wipe | Timeout | Someone dies | Rounds | Staggers |")
    print("|---|---|---|---|---|---|---|---|")
    for r in rows:
        print(f"| {r[0]} | {r[1]:.0f}% | {r[2]:.0f}% | {r[3]:.0f}% | {r[4]:.0f}% | {r[5]:.0f}% | {r[6]:.1f} | {r[7]:.1f} |")


if __name__ == "__main__":
    main()

"""The golem sim as one function, for a web page or REST API: JSON in, JSON out, no printing or file
writes.

simulate({"scenario": "heart_thun_climbs",   # a name in scenarios/, or the scenario itself as a
dict
          "level": 9,                       # party level (default: the stage's party file)
          "plan": "tepest_typical",         # a name in plans/, or a plan dict (subclass, asi, item
                                            per character)
          "subclasses": {"blaze": "vengeance"}, "items": {"Blaze": "weapon"},   # optional
          "overrides": {"rules": {...}},    # merged into the scenario like a compare.py --vary
          "fights": 1000, "seed": 0,        # fights use seeds seed .. seed+fights-1
          "log": false})                    # true: one fight blow by blow (seed) instead of a
                                            summary
Each fight has its own Random, so calls can run side by side."""

import collections
import json
import re
import statistics
from pathlib import Path

import shared
from build_parties import party
from golem_sim.fight import campaign

ROOT = Path(__file__).parent


def merge(base, extra):
    """The scenario base with extra on top: rules, stats and golem merge key by key,
    mutation_settings and strategies one level deeper, _plan by character, and anything else
    replaces."""
    out = dict(base)
    for k, v in extra.items():
        if k in ("rules", "stats", "golem"):
            out[k] = {**base.get(k, {}), **v}
        elif k in ("mutation_settings", "strategies"):
            out[k] = {**base.get(k, {})}
            for name, sub in v.items():
                out[k][name] = {**base.get(k, {}).get(name, {}), **sub}
        # change the build plan: {"blaze": {"asi": {"4": {"str": 2}}}}
        elif k == "_plan":
            out[k] = {n: {**base.get("_plan", {}).get(n, {}), **sub} for n, sub in v.items()}
        else:
            out[k] = v
    return out


def plus_one(d, item):
    """A character's numbers with a +1 item: armor adds 1 to AC, anything else adds 1 to the melee
    weapon's attack and damage."""
    d = dict(d)
    if item == "armor":
        d["ac"] += 1
    else:
        w = dict(d["melee"])
        w["hit"] += 1
        w["dmg"] = (
            re.sub(r"\+(\d+)$", lambda m: f"+{int(m.group(1)) + 1}", w["dmg"])
            if "+" in w["dmg"]
            else w["dmg"] + "+1"
        )
        d["melee"] = w
    return d


def _load(kind, x):
    base = shared.PARTY if kind == "plans" else ROOT
    return json.loads((base / kind / f"{x}.json").read_text()) if isinstance(x, str) else (x or {})


def default_level(scenario):
    from golem_sim.settings import load_stage

    pf = scenario.get("party_file") or load_stage(scenario.get("stage")).get(
        "party_file", "parties/party_l2.json"
    )
    return int(re.search(r"l(\d+)", pf).group(1))


def simulate(req):
    """Runs one request (see the top of this file): the outcome rates over many fights, or one fight
    blow by blow when log is set."""
    scenario = merge(_load("scenarios", req["scenario"]), req.get("overrides", {}))
    level = req.get("level") or default_level(scenario)
    plan = {k: v for k, v in _load("plans", req.get("plan")).items() if not k.startswith("_")}
    party_data = party(level, {**plan, **scenario.get("_plan", {})}, **req.get("subclasses", {}))
    for n, item in req.get("items", {}).items():
        party_data[n] = plus_one(party_data[n], item)
    seed = req.get("seed", 0)
    if req.get("log"):
        r, lines = campaign(party_data, scenario, seed, verbose=True)
        return {"level": level, "result": r, "log": lines}
    fights = req.get("fights", 1000)
    rs = [campaign(party_data, scenario, seed + i)[0] for i in range(fights)]
    c = collections.Counter(r["outcome"] for r in rs)

    def pct(x):
        return 100 * x / fights
    return {
        "level": level,
        "fights": fights,
        "win": pct(c["win"]),
        "retreat": pct(c["retreat"]),
        "wipe": pct(c["wipe"]),
        "timeout": pct(c["timeout"]),
        "someone_dies": pct(sum(bool(r["dead"]) for r in rs)),
        "rounds": statistics.mean(r["rounds"] for r in rs),
        "staggers": statistics.mean(r["staggers"] for r in rs),
    }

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
import pathlib

import golem.shared
import golem.golem_sim.fight
import golem.golem_sim.settings
import lib.settings
import party.build_parties

ROOT = pathlib.Path(__file__).parent


def merge(
    base: lib.settings.JsonObject, extra: lib.settings.JsonObject
) -> lib.settings.JsonObject:
    """The scenario base with extra on top: rules, stats and golem merge key by key,
    mutation_settings and strategies one level deeper, _plan by character, and anything else
    replaces."""
    out = dict(base)
    for key, value in extra.items():
        if key in ("rules", "stats", "golem"):
            out[key] = {**base.get(key, {}), **value}
        elif key in ("mutation_settings", "strategies"):
            out[key] = {**base.get(key, {})}
            for name, sub in value.items():
                out[key][name] = {**base.get(key, {}).get(name, {}), **sub}
        # change the build plan: {"blaze": {"asi": {"4": {"str": 2}}}}
        elif key == "_plan":
            out[key] = {
                character: {**base.get("_plan", {}).get(character, {}), **sub}
                for character, sub in value.items()
            }
        else:
            out[key] = value
    return out


def plus_one(data: lib.settings.JsonObject, item: str) -> lib.settings.JsonObject:
    """A character's numbers with a +1 item: armor adds 1 to AC, anything else adds 1 to the melee
    weapon's attack and damage."""
    data = dict(data)
    if item == "armor":
        data["ac"] += 1
    else:
        weapon = dict(data["melee"])
        weapon["hit"] += 1
        weapon["dmg"] = (
            re.sub(r"\+(\d+)$", lambda match: f"+{int(match.group(1)) + 1}", weapon["dmg"])
            if "+" in weapon["dmg"]
            else weapon["dmg"] + "+1"
        )
        data["melee"] = weapon
    return data


def _load(kind: str, source: str | lib.settings.JsonObject | None) -> lib.settings.JsonObject:
    base = golem.shared.PARTY if kind == "plans" else ROOT
    if isinstance(source, str):
        loaded: lib.settings.JsonObject = json.loads((base / kind / f"{source}.json").read_text())
        return loaded
    return source or {}


def default_level(scenario: lib.settings.JsonObject) -> int:
    """The party level in the name of the scenario's party file (or its stage's)."""
    pf = scenario.get("party_file") or golem.golem_sim.settings.load_stage(
        scenario.get("stage")
    ).get("party_file", "parties/party_l2.json")
    match = re.search(r"l(\d+)", pf)
    if match is None:
        raise ValueError(f"no party level in the party file name {pf!r}")
    return int(match.group(1))


def simulate(req: lib.settings.JsonObject) -> lib.settings.JsonObject:
    """Runs one request (see the top of this file): the outcome rates over many fights, or one fight
    blow by blow when log is set."""
    scenario = merge(_load("scenarios", req["scenario"]), req.get("overrides", {}))
    level = req.get("level") or default_level(scenario)
    plan = {
        character: choices
        for character, choices in _load("plans", req.get("plan")).items()
        if not character.startswith("_")
    }
    party_data = party.build_parties.party(
        level, {**plan, **scenario.get("_plan", {})}, **req.get("subclasses", {})
    )
    for name, item in req.get("items", {}).items():
        party_data[name] = plus_one(party_data[name], item)
    seed = req.get("seed", 0)
    if req.get("log"):
        result, lines = golem.golem_sim.fight.campaign(party_data, scenario, seed, verbose=True)
        return {"level": level, "result": result, "log": lines}
    fights: int = req.get("fights", 1000)
    rs = [
        golem.golem_sim.fight.campaign(party_data, scenario, seed + offset)[0]
        for offset in range(fights)
    ]
    outcomes = collections.Counter(result["outcome"] for result in rs)

    def pct(count: int) -> float:
        return 100 * count / fights
    return {
        "level": level,
        "fights": fights,
        "win": pct(outcomes["win"]),
        "retreat": pct(outcomes["retreat"]),
        "wipe": pct(outcomes["wipe"]),
        "timeout": pct(outcomes["timeout"]),
        "someone_dies": pct(sum(bool(result["dead"]) for result in rs)),
        "rounds": statistics.mean(result["rounds"] for result in rs),
        "staggers": statistics.mean(result["staggers"] for result in rs),
    }

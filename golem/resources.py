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
import collections.abc
import json
import statistics
import multiprocessing
import pathlib

import golem.shared
import golem.golem_sim.fight
import lib.jsonfmt
import lib.settings
import party.build_parties

ROOT = pathlib.Path(__file__).parent

# What one character has (hp, slots by spell level, ki, buffs and the rest), as in a --start file
type Resources = lib.settings.JsonObject
# One fight, as a worker sends it back: its outcome, how many died, how many rounds it took, and
# each character's resources left, by name
type FightOutcome = tuple[str, int, int, dict[str, Resources]]


def one(job: tuple[lib.settings.JsonObject, lib.settings.JsonObject, int]) -> FightOutcome:
    party_data, scenario, seed = job
    result = golem.golem_sim.fight.campaign(party_data, scenario, seed)[0]
    return result["outcome"], len(result["dead"]), result["rounds"], result["left"]


def flat(left: Resources) -> dict[str, int]:
    # {"hp": 30, "slots": {1: 2, 3: 1}, ...} -> {"hp": 30, "slot 1": 2, "slot 3": 1, ...}
    out = {key: value for key, value in left.items() if key not in ("slots", "buffs")}
    out.update({f"level {lvl} slots": count for lvl, count in left.get("slots", {}).items()})
    return out


def main() -> None:
    """The command line (see the top of this file)."""
    args = parse_args()
    scenario = load_scenario(args)
    party_data = party.build_parties.party(args.level, load_plan(args.plan))
    no_rounds = lib.settings.merge(scenario["changes"], {"rules": {"max_rounds": 0}})
    full = golem.golem_sim.fight.campaign(
        party_data, {**scenario, "start": {}, "changes": no_rounds}, 0
    )[0]["start"]
    start = golem.golem_sim.fight.campaign(party_data, {**scenario, "changes": no_rounds}, 0)[0][
        "start"
    ]
    with multiprocessing.Pool() as pool:
        rs = pool.map(one, [(party_data, scenario, seed) for seed in range(args.fights)])
    print_outcomes(args, rs)
    print_left(rs, start, full)
    if args.out:
        pathlib.Path(args.out).write_text(
            lib.jsonfmt.dumps(result_as_start(rs, start, full)), encoding="utf-8"
        )


def parse_args() -> argparse.Namespace:
    """The command line's options."""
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
    return ap.parse_args()


def load_scenario(args: argparse.Namespace) -> lib.settings.JsonObject:
    """The scenario, with what the characters have going in (--start) and the round limit."""
    scenario: lib.settings.JsonObject = json.loads(
        (ROOT / "scenarios" / f"{args.scenario}.json").read_text()
    )
    if args.start:
        scenario["start"] = json.loads(pathlib.Path(args.start).read_text(encoding="utf-8"))
    if args.rounds:
        scenario["changes"] = lib.settings.merge(
            scenario["changes"], {"rules": {"max_rounds": args.rounds}}
        )
    return scenario


def load_plan(plan_name: str | None) -> lib.settings.JsonObject:
    """The build plan's choices for each character (none without a plan)."""
    if not plan_name:
        return {}
    return {
        character: choices
        for character, choices in json.loads(
            (golem.shared.PARTY / "plans" / f"{plan_name}.json").read_text()
        ).items()
        if not character.startswith("_")
    }


def fight_stats(rs: list[FightOutcome]) -> tuple[int, collections.Counter[str], list[int]]:
    """How many fights, a count of their outcomes, and the deaths in each."""
    return len(rs), collections.Counter(result[0] for result in rs), [result[1] for result in rs]


def print_outcomes(args: argparse.Namespace, rs: list[FightOutcome]) -> None:
    """Print the outcomes, deaths and rounds of the fights."""
    total, outcomes, deaths = fight_stats(rs)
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


def print_left(
    rs: list[FightOutcome], start: dict[str, Resources], full: dict[str, Resources]
) -> None:
    """Print what each character has left at the end of the fights."""
    print(
        "\nLeft at the end: median (middle half of fights), out of what they started with [full];"
        " pre-fight buffs count as spent"
    )
    for name in start:
        print(f"  {name}: " + "; ".join(left_rows(rs, name, start[name], full[name])))


def left_rows(
    rs: list[FightOutcome], name: str, started: Resources, full_up: Resources
) -> list[str]:
    """One character's resources left at the end: the median (and the middle half of fights) of
    each, out of what they started with (and what full is, if that differs)."""
    total = len(rs)
    start_flat, full_flat = flat(started), flat(full_up)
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
    return rows


def median_low(values: collections.abc.Iterable[int]) -> int:
    return statistics.median_low(sorted(values))


def result_as_start(
    rs: list[FightOutcome], start: dict[str, Resources], full: dict[str, Resources]
) -> lib.settings.JsonObject:
    """The --out file: each character's median resources left, in the --start format, plus
    "_result" (outcomes, deaths, rounds)."""
    total, outcomes, deaths = fight_stats(rs)
    out: lib.settings.JsonObject = {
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
        out[name] = median_left(rs, name, s0, full[name])
    return out


def median_left(
    rs: list[FightOutcome], name: str, s0: Resources, full_up: Resources
) -> Resources:
    """One character's median resources left at the end, in the --start format: hp and the like,
    the buffs still up at the end of most fights, and spell slots."""
    total = len(rs)
    left: Resources = {
        resource: median_low(result[3][name][resource] for result in rs)
        for resource in s0
        # leave out what they never have
        if resource not in ("slots", "buffs") and (s0[resource] or full_up[resource])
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
    slots = {lvl for lvl in s0.get("slots", {}) if s0["slots"][lvl] or full_up["slots"].get(lvl)}
    if slots:
        left["slots"] = {
            str(lvl): median_low(result[3][name]["slots"][lvl] for result in rs)
            for lvl in sorted(slots)
        }
    return left


if __name__ == "__main__":
    main()

"""The banshee on the face-stairs, then the golem's first smash, with what the party has left
carried over. python3 -m chain.banshee_then_golem [--fights 2000] [--rest short|none]
For each banshee fight the party wins, the survivors go on to the golem
(golem/scenarios/first_smash_thun_duck9.json) with the HP, slots, Lay on Hands, potions, ki, sorcery
points and Bardic Inspiration they have left. rest none: straight on; anyone at 0 HP sits the golem
out. rest short (the default): an hour's rest first; everyone alive spends Hit Dice (2 each at level
2) to heal, Thun gets his ki back, and anyone at 0 HP has been stabilised and heals the same way.*
The dead stay dead. Banshee settings: Joseph's Dec 22 version (see ../mara_banshee/README.md).
"""

import json
import os
import random
import sys
import typing

import mara_banshee.mara_banshee
import golem.golem_sim.fight
import lib.engine
import lib.settings
import party.build_parties
import party.load

HERE = os.path.dirname(os.path.abspath(__file__))

with open(
    os.path.join(HERE, "..", "golem", "scenarios", "first_smash_thun_duck9.json"), encoding="utf-8"
) as golem_file:
    GOLEM: lib.settings.JsonObject = json.load(golem_file)


class ChainResults(typing.TypedDict):
    """What the chain counts: the outcome tally, deaths in each fight, and for each golem fight the
    HP and the number of characters going in."""
    tally: dict[str, int]
    banshee_deaths: int
    golem_deaths: int
    hp_in: list[int]
    went: list[int]


def left_after(
    unit: lib.engine.Unit, rest: str, rng: random.Random, dice: dict[str, tuple[int, int]]
) -> lib.settings.JsonObject:
    """What one survivor takes into the golem fight, in the golem sim's start format."""
    hp = unit.hp
    if rest == "short":
        die, con = dice[unit.name]
        for _ in range(2):  # two Hit Dice at level 2
            if hp < unit.max:
                hp = min(unit.max, hp + max(1, rng.randint(1, die) + con))
    out: lib.settings.JsonObject = {
        "hp": hp,
        "slots": {"1": unit.res["slots"]},
        "lay_on_hands": unit.res["loh"],
        "potions": unit.res["potion"],
        "sorcery_points": unit.res["sp"],
        "bardic_inspiration": unit.res["bi"],
        "ki": unit.start["ki"] if rest == "short" else unit.res["ki"],
    }
    return out


def main() -> None:
    """The command line (see the top of this file)."""
    args = sys.argv[1:]
    fights = int(args[args.index("--fights") + 1]) if "--fights" in args else 2000
    rest = args[args.index("--rest") + 1] if "--rest" in args else "short"
    print_results(fights, rest, run_chain(fights, rest))


def run_chain(fights: int, rest: str) -> ChainResults:
    """Run the banshee fights, and the golem for the survivors of each win. Gives the results: the
    outcome tally, deaths in each fight, and the HP and characters going into the golem."""
    # the tuned stairs fight (Dec 22): the defaults
    cfg, tactics = mara_banshee.mara_banshee.setup()
    rng = random.Random(1)
    heal_rng = random.Random(2)
    dice = party.load.hit_dice()
    party_data = party.build_parties.party(2, {})
    results: ChainResults = {
        "tally": {
            "banshee loss": 0,
            "banshee timeout": 0,
            "golem win": 0,
            "golem retreat": 0,
            "golem wipe": 0,
            "golem timeout": 0,
        },
        "banshee_deaths": 0,
        "golem_deaths": 0,
        "hp_in": [],
        "went": [],
    }
    for index in range(fights):
        pcs_in = lib.engine.party_units(2, party.load.PARTY)
        fight = mara_banshee.mara_banshee.Hooked(
            *mara_banshee.mara_banshee.units(cfg, pcs_in), tactics, rng=rng
        ).run()
        pcs = [unit for unit in fight.units if unit.pc]
        results["banshee_deaths"] += sum(unit.dead for unit in pcs)
        if fight.result != "win":
            count_outcome(results, f"banshee {fight.result}")
            continue
        alive = [unit for unit in pcs if not unit.dead and (rest == "short" or unit.hp > 0)]
        start = {unit.name: left_after(unit, rest, heal_rng, dice) for unit in alive}
        if not alive:
            results["tally"]["golem wipe"] += 1
            continue
        golem_fight(party_data, alive, start, index, results)
    return results


def count_outcome(results: ChainResults, outcome: str) -> None:
    results["tally"][outcome] = results["tally"].get(outcome, 0) + 1


def golem_fight(
    party_data: lib.settings.JsonObject,
    alive: list[lib.engine.Unit],
    start: dict[str, lib.settings.JsonObject],
    index: int,
    results: ChainResults,
) -> None:
    """The golem's first smash for the survivors of one banshee win (alive, with what they have
    left in start); adds it to the results."""
    scen: lib.settings.JsonObject = {
        **GOLEM,
        "party": [member for member in GOLEM["party"] if member in start],
        "start": start,
    }
    result = golem.golem_sim.fight.campaign(party_data, scen, index)[0]
    count_outcome(results, "golem " + result["outcome"])
    results["golem_deaths"] += len(result["dead"])
    results["hp_in"].append(sum(survivor["hp"] for survivor in start.values()))
    results["went"].append(len(alive))


def print_results(fights: int, rest: str, results: ChainResults) -> None:
    """Print the outcomes, deaths and what the party takes into the golem fight."""
    print(f"{fights} banshee fights, then the golem for every win (rest: {rest})")
    for outcome, count in results["tally"].items():
        print(f"  {outcome:16s} {100 * count / fights:5.1f}%")
    print(
        f"  deaths per run: banshee {results['banshee_deaths'] / fights:.2f},"
        f" golem {results['golem_deaths'] / fights:.2f}"
    )
    hp_in = results["hp_in"]
    went = results["went"]
    if hp_in:
        print(
            f"  going into the golem: {sum(went) / len(went):.1f} characters,"
            f" {sum(hp_in) / len(hp_in):.0f} HP between them (of 104)"
        )


if __name__ == "__main__":
    main()

"""The banshee on the face-stairs, then the golem's first smash, with what the party has left
carried over. python3 banshee_then_golem.py [--fights 2000] [--rest short|none]
For each banshee fight the party wins, the survivors go on to the golem
(golem/scenarios/first_smash_thun_duck9.json) with the HP, slots, Lay on Hands, potions, ki, sorcery
points and Bardic Inspiration they have left. rest none: straight on; anyone at 0 HP sits the golem
out. rest short (the default): an hour's rest first; everyone alive spends Hit Dice (2 each at level
2) to heal, Thun gets his ki back, and anyone at 0 HP has been stabilised and heals the same way.*
The dead stay dead. Banshee settings: Joseph's Dec 22 version (see ../banshee/README.md).
"""

import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for folder in ("banshee", "golem", "lib", "party"):
    sys.path.insert(0, os.path.join(HERE, "..", folder))
import banshee
from build_parties import party
from golem_sim.fight import campaign
from load import hit_dice

BANSHEE = {
    "belladonna": False,
    "pattern": True,
    "catch": True,
    "flier": "Nokka",
    "hover": True,
    "visage_start": True,
    "hp": 80,
    "scream_min_dice": 3,
    "descend": True,
    "last_flight": 2,
}
with open(
    os.path.join(HERE, "..", "golem", "scenarios", "first_smash_thun_duck9.json"), encoding="utf-8"
) as golem_file:
    GOLEM = json.load(golem_file)


def left_after(unit, rest, rng, dice):
    """What one survivor takes into the golem fight, in the golem sim's start format."""
    hp = unit.hp
    if rest == "short":
        die, con = dice[unit.name]
        for _ in range(2):  # two Hit Dice at level 2
            if hp < unit.max:
                hp = min(unit.max, hp + max(1, rng.randint(1, die) + con))
    out = {
        "hp": hp,
        "slots": {"1": unit.res["slots"]},
        "lay_on_hands": unit.res["loh"],
        "potions": unit.res["potion"],
        "sorcery_points": unit.res["sp"],
        "bardic_inspiration": unit.res["bi"],
        "ki": unit.start["ki"] if rest == "short" else unit.res["ki"],
    }
    return out


def main():
    """The command line (see the top of this file)."""
    args = sys.argv[1:]
    fights = int(args[args.index("--fights") + 1]) if "--fights" in args else 2000
    rest = args[args.index("--rest") + 1] if "--rest" in args else "short"
    cfg, tactics = banshee.setup(BANSHEE)
    rng = random.Random(1)
    heal_rng = random.Random(2)
    dice = hit_dice()
    party_data = party(2, {})
    tally = {
        "banshee loss": 0,
        "banshee timeout": 0,
        "golem win": 0,
        "golem retreat": 0,
        "golem wipe": 0,
        "golem timeout": 0,
    }
    deaths_b = deaths_g = 0
    hp_in = []
    went = []
    for index in range(fights):
        fight = banshee.Hooked(*banshee.units(cfg), tactics, rng=rng).run()
        pcs = [unit for unit in fight.units if unit.pc]
        deaths_b += sum(unit.dead for unit in pcs)
        if fight.result != "win":
            tally["banshee " + fight.result] = tally.get("banshee " + fight.result, 0) + 1
            continue
        alive = [unit for unit in pcs if not unit.dead and (rest == "short" or unit.hp > 0)]
        start = {unit.name: left_after(unit, rest, heal_rng, dice) for unit in alive}
        if not alive:
            tally["golem wipe"] += 1
            continue
        scen = {
            **GOLEM,
            "party": [member for member in GOLEM["party"] if member in start],
            "start": start,
        }
        result = campaign(party_data, scen, index)[0]
        tally["golem " + result["outcome"]] = tally.get("golem " + result["outcome"], 0) + 1
        deaths_g += len(result["dead"])
        hp_in.append(sum(survivor["hp"] for survivor in start.values()))
        went.append(len(alive))
    print(f"{fights} banshee fights, then the golem for every win (rest: {rest})")
    for outcome, count in tally.items():
        print(f"  {outcome:16s} {100 * count / fights:5.1f}%")
    print(f"  deaths per run: banshee {deaths_b / fights:.2f}, golem {deaths_g / fights:.2f}")
    if hp_in:
        print(
            f"  going into the golem: {sum(went) / len(went):.1f} characters,"
            f" {sum(hp_in) / len(hp_in):.0f} HP between them (of 104)"
        )


if __name__ == "__main__":
    main()

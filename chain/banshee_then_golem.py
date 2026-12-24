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
sys.path.insert(0, os.path.join(HERE, "..", "banshee"))
sys.path.insert(0, os.path.join(HERE, "..", "golem"))
import banshee
# puts ../party and ../lib on the path
import shared  # noqa: F401  # pylint: disable=unused-import
from build_parties import party
from golem_sim.fight import campaign

sys.path.insert(0, os.path.join(HERE, "..", "party"))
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
GOLEM = json.load(
    open(os.path.join(HERE, "..", "golem", "scenarios", "first_smash_thun_duck9.json"))
)


def left_after(u, rest, rng, dice):
    """What one survivor takes into the golem fight, in the golem sim's start format."""
    hp = u.hp
    if rest == "short":
        die, con = dice[u.name]
        for _ in range(2):  # two Hit Dice at level 2
            if hp < u.max:
                hp = min(u.max, hp + max(1, rng.randint(1, die) + con))
    out = {
        "hp": hp,
        "slots": {"1": u.res["slots"]},
        "lay_on_hands": u.res["loh"],
        "potions": u.res["potion"],
        "sorcery_points": u.res["sp"],
        "bardic_inspiration": u.res["bi"],
        "ki": u.start["ki"] if rest == "short" else u.res["ki"],
    }
    return out


def main():
    a = sys.argv[1:]
    n = int(a[a.index("--fights") + 1]) if "--fights" in a else 2000
    rest = a[a.index("--rest") + 1] if "--rest" in a else "short"
    cfg, t = banshee.setup(BANSHEE)
    rng = random.Random(1)
    heal_rng = random.Random(2)
    dice = hit_dice()
    P = party(2, {})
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
    for i in range(n):
        f = banshee.Hooked(*banshee.units(cfg), t, rng=rng).run()
        pcs = [u for u in f.units if u.pc]
        deaths_b += sum(u.dead for u in pcs)
        if f.result != "win":
            tally["banshee " + f.result] = tally.get("banshee " + f.result, 0) + 1
            continue
        alive = [u for u in pcs if not u.dead and (rest == "short" or u.hp > 0)]
        start = {u.name: left_after(u, rest, heal_rng, dice) for u in alive}
        if not alive:
            tally["golem wipe"] += 1
            continue
        scen = {**GOLEM, "party": [x for x in GOLEM["party"] if x in start], "start": start}
        r = campaign(P, scen, i)[0]
        tally["golem " + r["outcome"]] = tally.get("golem " + r["outcome"], 0) + 1
        deaths_g += len(r["dead"])
        hp_in.append(sum(s["hp"] for s in start.values()))
        went.append(len(alive))
    print(f"{n} banshee fights, then the golem for every win (rest: {rest})")
    for k, v in tally.items():
        print(f"  {k:16s} {100 * v / n:5.1f}%")
    print(f"  deaths per run: banshee {deaths_b / n:.2f}, golem {deaths_g / n:.2f}")
    if hp_in:
        print(
            f"  going into the golem: {sum(went) / len(went):.1f} characters,"
            f" {sum(hp_in) / len(hp_in):.0f} HP between them (of 104)"
        )


if __name__ == "__main__":
    main()

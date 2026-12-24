"""Mara's physical form (reunited with her body, "Mara the armor") vs the level-2 party in the Tower
Chamber (Room 26), with her lair actions. Plain Python 3, stdlib only. Runs on ../lib/engine.py
through ../lib/haunts.py. From the repo's top folder:
    python3 -m mara.armor --log --seed 7                   one fight, blow by blow
    python3 -m mara.armor '{"held": false}' --fights 2000  freed from the pentagram (the cat walked
                                                           it again)
    python3 -m mara.armor '{"iago": true}' --fights 2000   Iago fights beside the party (his Scream
                                                           Dampener)
Her numbers: ../lib/monsters/lady_mara_silva.json; lair actions from NPCs & Entities."""

import json
import sys

from lib import engine
from lib import grid
from lib import haunts
from lib import house

SCENE = {
    "party": ["Thun", "Blaze", "G'Norma", "Nokka", "Iver"],
    "level": 2,
    # the candles are down but the pentagram holds her body: she can't step out of it
    "held": True,
    "iago": False,  # Iago on the party's side
    # Joseph's ideas (Dec 20) for her: legendary actions a round (Kick, costs 1; Quake, costs 2;
    # haunts.EdgeFight), Undead Fortitude, and kicking or shaking people off the platform down the
    # open shaft (30 ft, 3d6) Kick uses her maneuver DC, 15
    "legendary": 2,
    "fortitude": True,
    "fall_dice": "3d6",
    "kick_dc": 15,
    "quake_dc": 13,
    "no_potion": ["Thun"],  # Thun drank his potion in the peryton fight
    # Room 26 is 4 x 4; the pentagram is drawn around the armor in the middle (a guess: the middle 2
    # x 2)
    "pentagram": [[0, 3], [1, 3], [0, 4], [1, 4]],
    "mara_at": [0, 4],
    "party_at": [[-1, 2], [2, 2], [-1, 5], [2, 5], [2, 3]],
    "iago_at": [-1, 3],
}

# the bottom of the tower shaft (5a): out of reach, no way back mid-fight
SHAFT = [[9, 9], [10, 9], [9, 10], [10, 10], [11, 9]]


class TowerFight(haunts.EdgeFight):
    """Mara's physical form in the Tower Chamber: an EdgeFight with her lair actions, never the same
    one twice running."""
    boss_name = "Lady Mara Silva"

    def lair(self):
        """Initiative 20 (she loses ties; here, the start of each round): never the same one twice
        running.
        1. Agonized Scream (Joseph, Dec 21): everyone within 30 ft, 1d10 psychic per Hit Die she's
           missing (12 HP each), DC 13 Wis half.
        2. Phantom Tactical Shift: she moves without provoking (no effect while held; the sim skips
           it then). (Warlord's Command needs an ally echo or guard; she has none here.)"""
        mara = next(
            (unit for unit in self.units if unit.name == "Lady Mara Silva" and unit.up), None
        )
        if not mara: return  # noqa: E701  # pylint: disable=multiple-statements
        for unit in self.units:
            if (
                unit.name == "Iago Drastrom"
                and unit.up
                and not unit.data.get("dampener_ready")
                and self.rng.randint(1, 6) == 1
            ):
                unit.data["dampener_ready"] = True
        missing = (mara.max - mara.hp) // (mara.max // 5)
        if self.last_lair == "scream" or not missing:
            self.last_lair = "shift"
            self.log(" (lair) Phantom Tactical Shift")
            return
        self.last_lair = "scream"
        hit = [foe for foe in self.foes_of(mara) if foe.up and self.dist(mara, foe) <= 6]
        self.log(f" (lair) Agonized Scream ({missing}d10) at {len(hit)} within 30 ft")
        for target in hit:
            made = self.save(target, "wis", 13)
            damage = self.roll(f"{missing}d10")
            damage = damage // 2 if made else damage
            damp = haunts.dampener(self, target)
            if damp:
                damage = int(damage * (damp[1] if made else damp[0]))
            self.hurt(target, damage, "Agonized Scream", magic=True)

    last_lair = None


def units(cfg):
    """The fight's combatants and room, from its settings (cfg): the party, Mara with her crossbow
    (held to the pentagram if cfg says so), and Iago when cfg says so; the room takes in the tower
    shaft."""
    pcs = engine.party(cfg["level"], cfg["party"])
    mara = engine.monster("lady_mara_silva", brain=haunts.warlord)
    mara.data["leader"] = True
    xb = next(action for action in mara.data["actions"] if action["name"] == "Light Crossbow")
    mara.data["crossbow"] = {
        "name": "light crossbow",
        "hit": xb["to_hit"],
        "dmg": xb["damage"],
        "melee": False,
        "magic": False,
        "reach": 5,
    }
    if cfg["held"]:
        mara.data["held_to"] = {tuple(cell) for cell in cfg["pentagram"]}
    for unit in pcs:
        if unit.name in cfg["no_potion"]:
            unit.res["potion"] = 0
            unit.start["potion"] = 0
    us = pcs + [mara]
    if cfg["iago"]:
        iago = engine.monster("iago_drastrom", side="party", brain=haunts.ally)
        iago.res["slots"] = iago.data["slots"]
        iago.data["dampener_ready"] = True
        iago.pos = tuple(cfg["iago_at"])
        us.append(iago)
    for unit, at in zip(pcs, cfg["party_at"]):
        unit.pos = tuple(at)
    mara.pos = tuple(cfg["mara_at"])
    room = grid.Grid(house.room("26"))
    room.cells |= {tuple(cell) for cell in SHAFT}
    return us, room


def setup(over=None):
    cfg = {**SCENE, **(over or {})}
    return cfg, {
        **cfg.get("tactics", {}),
        "legendary": cfg["legendary"],
        "fortitude": cfg["fortitude"],
        "fall_dice": cfg["fall_dice"],
        "kick_dc": cfg["kick_dc"],
        "quake_dc": cfg["quake_dc"],
        "landing": SHAFT,
        "catch_dc": None,
        "feather_fall": True,
    }


def batch(over=None, runs=2000, seed=1):
    cfg, tactics = setup(over)
    return engine.batch(lambda: units(cfg), tactics, runs, seed, fight=TowerFight)


def one_fight(over=None, seed=1):
    cfg, tactics = setup(over)
    fight = TowerFight(*units(cfg), tactics, seed=seed, log=True).run()
    return {
        "result": fight.result,
        "rounds": fight.round,
        "log": ["In the Tower Chamber"] + fight.lines,
    }


def main():
    """The command line (see the top of this file)."""
    args = sys.argv[1:]
    over = json.loads(args.pop(0)) if args and args[0].startswith("{") else {}

    def opt(flag, default):
        return int(args[args.index(flag) + 1]) if flag in args else default
    if "--log" in args:
        print("\n".join(one_fight(over, opt("--seed", 1))["log"]))
    else:
        print(json.dumps(batch(over, opt("--fights", 2000), opt("--seed", 1)), indent=1))


if __name__ == "__main__":
    main()

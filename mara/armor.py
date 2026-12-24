"""Mara's physical form (reunited with her body, "Mara the armor") vs the level-2 party in the Tower
Chamber (Room 26), with her lair actions. Plain Python 3, stdlib only. Runs on ../lib/engine.py
through ../lib/haunts.py. From the repo's top folder:
    python3 -m mara.armor --log --seed 7                   one fight, blow by blow
    python3 -m mara.armor '{"held": false}' --fights 2000  freed from the pentagram (the cat walked
                                                           it again)
    python3 -m mara.armor '{"iago": true}' --fights 2000   Iago fights beside the party (his Scream
                                                           Dampener)
Her numbers: ../lib/monsters/lady_mara_silva.json; lair actions from NPCs & Entities."""

import lib.command_line
import lib.engine
import lib.grid
import lib.haunts
import lib.house
import lib.settings

SCENE: lib.settings.JsonObject = {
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
SHAFT: list[list[int]] = [[9, 9], [10, 9], [9, 10], [10, 10], [11, 9]]


class TowerFight(lib.haunts.EdgeFight):
    """Mara's physical form in the Tower Chamber: an EdgeFight with her lair actions, never the same
    one twice running."""
    boss_name = "Lady Mara Silva"

    def lair(self) -> None:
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
            damp = lib.haunts.dampener(self, target)
            if damp:
                damage = int(damage * (damp[1] if made else damp[0]))
            self.hurt(target, damage, "Agonized Scream", magic=True)

    last_lair: str | None = None


def units(cfg: lib.settings.JsonObject) -> tuple[list[lib.engine.Unit], lib.grid.Grid]:
    """The fight's combatants and room, from its settings (cfg): the party, Mara with her crossbow
    (held to the pentagram if cfg says so), and Iago when cfg says so; the room takes in the tower
    shaft."""
    pcs = lib.engine.party_units(cfg["level"], cfg["party"])
    mara = lib.engine.monster("lady_mara_silva", brain=lib.haunts.warlord)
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
        us.append(lib.haunts.iago_ally(cfg["iago_at"]))
    for unit, at in zip(pcs, cfg["party_at"]):
        unit.pos = tuple(at)
    mara.pos = tuple(cfg["mara_at"])
    room = lib.grid.Grid(lib.house.room("26"))
    room.cells |= {(column, row) for column, row in SHAFT}
    return us, room


def setup(
    over: lib.settings.JsonObject | None = None,
) -> tuple[lib.settings.JsonObject, lib.settings.JsonObject]:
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


def batch(
    over: lib.settings.JsonObject | None = None, runs: int = 2000, seed: int = 1
) -> lib.settings.JsonObject:
    cfg, tactics = setup(over)
    return lib.engine.batch(lambda: units(cfg), tactics, runs, seed, fight=TowerFight)


def one_fight(
    over: lib.settings.JsonObject | None = None, seed: int = 1
) -> lib.settings.JsonObject:
    cfg, tactics = setup(over)
    fight = TowerFight(*units(cfg), tactics, seed=seed, log=True).run()
    return {
        "result": fight.result,
        "rounds": fight.round,
        "log": ["In the Tower Chamber"] + fight.lines,
    }


def main() -> None:
    """The command line (see the top of this file)."""
    lib.command_line.run(one_fight, batch)


if __name__ == "__main__":
    main()

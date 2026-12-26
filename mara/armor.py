"""Mara's physical form (reunited with her body, "Mara the armor") vs the party in the Tower Chamber
(Room 26), with her lair actions. Runs on ../lib/engine.py through ../lib/haunts.py. Its settings:
../lib/configs/fights/mara_tower.defaults.json (the room, where the party starts, Mara at the
pentagram and whether it holds her, the fall down the shaft, and Iago at the party's side),
inheriting fight.defaults.json and checked against mara_tower.schema.json. Her body's own settings
are in ../lib/configs/monsters/mara_armor.* (her breakfast settings with Kick, Quake and Undead
Fortitude); her lair actions are in TowerFight below (NPCs & Entities). The party and its level
aren't in its settings: they're given when it's run. On the command line they default to Joseph's
party (party/load.py PARTY) at level 2. From the repo's top folder:
    python3 -m mara.armor --log --seed 7                    one fight, blow by blow
    python3 -m mara.armor '{"held": false}' --fights 2000   freed from the pentagram (the cat
                                                            walked it again)
    python3 -m mara.armor '{"iago": {"joins": true}}'       Iago fights beside the party (his
                                                            Scream Dampener)"""

import lib.command_line
import lib.engine
import lib.grid
import lib.haunts
import lib.house
import lib.settings
import mara.mara

# its settings: ../lib/configs/fights/mara_tower.*. lineup.py gives it the party when it runs it
FIGHT = "mara_tower"
BRAINS: dict[str, lib.engine.Brain] = {"monsters/mara_armor": lib.haunts.warlord}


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
        boss = next(
            (unit for unit in self.units if unit.name == "Lady Mara Silva" and unit.up), None
        )
        if not boss: return  # noqa: E701  # pylint: disable=multiple-statements
        for unit in self.units:
            if (
                unit.name == "Iago Drastrom"
                and unit.up
                and not unit.data.get("dampener_ready")
                and self.rng.randint(1, 6) == 1
            ):
                unit.data["dampener_ready"] = True
        missing = (boss.max - boss.hp) // (boss.max // 5)
        if self.last_lair == "scream" or not missing:
            self.last_lair = "shift"
            self.log(" (lair) Phantom Tactical Shift")
            return
        self.last_lair = "scream"
        hit = [foe for foe in self.foes_of(boss) if foe.up and self.dist(boss, foe) <= 6]
        self.log(f" (lair) Agonized Scream ({missing}d10) at {len(hit)} within 30 ft")
        for target in hit:
            made = self.save(target, "wis", 13)
            damage = self.roll(f"{missing}d10")
            damage = damage // 2 if made else damage
            damp = lib.haunts.dampener(self, target)
            if damp:
                damage = int(damage * (damp[1] if made else damp[0]))
            self.hurt(target, damage, "Agonized Scream", True, "psychic")

    last_lair: str | None = None


def arm(unit: lib.engine.Unit, held_to: list[list[int]] | None) -> None:
    """Her light crossbow ready for when nobody is in reach, and the pentagram's squares if it
    holds her (held_to; None: freed)."""
    xb = next(action for action in unit.data["actions"] if action["name"] == "Light Crossbow")
    unit.data["crossbow"] = {
        "name": "light crossbow",
        "hit": xb["to_hit"],
        "dmg": xb["damage"],
        "type": xb["type"],
        "melee": False,
        "magic": False,
        "reach": 5,
    }
    if held_to is not None:
        unit.data["held_to"] = {tuple(cell) for cell in held_to}


def units(
    cfg: lib.settings.JsonObject, pcs: list[lib.engine.Unit]
) -> tuple[list[lib.engine.Unit], lib.grid.Grid]:
    """The fight's combatants and room, from its settings (cfg: settings.fight("mara_tower")
    .as_dict()): the party in formation, Mara with her crossbow (held to the pentagram if cfg says
    so), and Iago when cfg says so; the room takes in the bottom of the tower shaft. pcs: the
    party's units, in marching order, given when the fight is run."""
    room = lib.grid.Grid(lib.house.room(cfg["room"]))
    room.cells |= {(cell[0], cell[1]) for cell in cfg["landing"]}
    taken = mara.mara.place(room, cfg["party_formation"], pcs)
    us = list(pcs)
    for group in cfg["groups"]:
        for entry in group["monsters"]:
            unit = mara.mara.monster_unit(entry, BRAINS)
            unit.data["leader"] = True
            arm(unit, cfg["pentagram"] if cfg["held"] else None)
            want = lib.grid.start_square(entry["position"], cfg["party_formation"], len(pcs))
            unit.pos = lib.grid.nearest_open(room, want, taken)
            taken.append(unit.pos)
            us.append(unit)
    if cfg["iago"]["joins"]:
        us.append(lib.haunts.iago_ally(cfg["iago"]["at"]))
    return us, room


def setup(
    changes: lib.settings.JsonObject | None = None,
) -> tuple[lib.settings.JsonObject, lib.settings.JsonObject]:
    """The fight's settings with changes (a plain dict) on top, checked, and the tactics the fight
    plays by: her body's legendary actions, Undead Fortitude and save DCs (lib/haunts.py EdgeFight
    reads them as tactics; Kick uses her maneuver DC), and the fall down the shaft."""
    cfg = lib.settings.fight(FIGHT, changes).as_dict()
    body = lib.settings.monster_of(cfg["groups"][0]["monsters"][0]["monster"])[0]
    return cfg, {
        "legendary": body.legendary_actions,
        "fortitude": body.undead_fortitude,
        "kick_dc": body.maneuver_dc,
        "quake_dc": body.quake_dc,
        "fall_dice": cfg["fall_dice"],
        "landing": cfg["landing"],
        "catch_dc": None,
        "feather_fall": True,
    }


def batch(
    party_names: list[str],
    level: int,
    over: lib.settings.JsonObject | None = None,
    runs: int = 2000,
    seed: int = 1,
) -> lib.settings.JsonObject:
    """Counts over runs fights. party_names: the characters (party/), in marching order, at
    level."""
    return lib.engine.party_batch(setup, units, TowerFight, party_names, level, over, runs, seed)


def one_fight(
    pcs: list[lib.engine.Unit], over: lib.settings.JsonObject | None = None, seed: int = 1
) -> lib.settings.JsonObject:
    """One fight with its log. pcs: the party's units, in marching order (engine.party_units(level,
    names), or test characters)."""
    cfg, tactics = setup(over)
    fight = TowerFight(*units(cfg, pcs), tactics, seed=seed, log=True).run()
    return {
        "result": fight.result,
        "rounds": fight.round,
        "log": ["In the Tower Chamber"] + fight.lines,
    }


def main() -> None:
    """The command line (see the top of this file)."""
    lib.command_line.run_with_party(one_fight, batch)


if __name__ == "__main__":
    main()

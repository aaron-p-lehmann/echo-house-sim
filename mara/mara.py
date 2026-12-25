"""Mara's echo at breakfast in the Master's Library (Room 15) vs the party, with the belladonna out:
fresh belladonna makes her echo solid (Estate Metaphysics). Runs on ../lib/engine.py. Its
settings: ../lib/configs/fights/mara_breakfast.defaults.json (the room, where the party starts,
Mara and her two guards with their roles, the screen, the rescue of Chamas and the what-if
tactics), inheriting fight.defaults.json and checked against mara_breakfast.schema.json. Mara's
and her guards' own settings are in ../lib/configs/monsters/lady_mara_silva.* and mara_guard.*.
The party and its level aren't in its settings: they're given when it's run. On the command line
they default to Joseph's party (party/load.py PARTY) at level 2. From the repo's top folder:
    python3 -m mara.mara --log --seed 7                 one fight, blow by blow
    python3 -m mara.mara --fights 2000                  counts over many fights
    python3 -m mara.mara --party Thun,Nokka,Iver        another party, in marching order
    python3 -m mara.mara '{"rescue": {"captive": false}}'   any of the fight's settings changed:
                                                        here no Chamas, so they fight to drop her
"""

import collections.abc

import lib.command_line
import lib.engine
import lib.grid
import lib.house
import lib.settings

# its settings: ../lib/configs/fights/mara_breakfast.*. lineup.py gives it the party when it runs it
FIGHT = "mara_breakfast"
# each kind of monster in the fight and its brain
BRAINS: dict[str, lib.engine.Brain] = {
    "monsters/lady_mara_silva": lib.engine.fighter,
    "monsters/mara_guard": lib.engine.bodyguard,
}
# what a guard's reaction setting turns on (Joseph, 2026-12-13: one keeps its reaction for
# Interception on her, one stops attackers with Sentinel)
REACTIONS: dict[str, lib.settings.JsonObject] = {
    "interception": {"interception": True, "saves_reaction": True},
    "sentinel": {"sentinel": True},
    "": {},
}


def monster_unit(
    entry: lib.settings.JsonObject, brains: collections.abc.Mapping[str, lib.engine.Brain]
) -> lib.engine.Unit:
    """A monster from a group entry of one of Mara's fights: its settings with the fight's changes,
    and the brain its kind plays by (brains: kind -> brain). Mara's brains don't pick a character
    to go for and her fights have nobody who wakes late, so an entry that asks for either is
    refused, like a kind with no brain here."""
    settings, kinds = lib.settings.monster_of(entry["monster"])
    kind = next((name for name in kinds if name in brains), None)
    if kind is None:
        raise ValueError(f"Mara's fights have no brain for {settings.name!r} ({kinds[0]})")
    if entry["goes_for"] or entry["wakes"] != 1:
        raise ValueError(
            f"{settings.name!r}: Mara's fights don't use goes_for or wakes (goes_for"
            f" {entry['goes_for']!r}, wakes {entry['wakes']})"
        )
    return lib.engine.monster(settings.as_dict(), brain=brains[kind])


def place(
    ground: lib.grid.Grid,
    formation: lib.settings.JsonObject,
    pcs: list[lib.engine.Unit],
) -> list[lib.grid.Square]:
    """Puts the party in formation, in marching order, and returns the squares taken."""
    squares = lib.grid.party_squares(ground, formation, len(pcs))
    for unit, at in zip(pcs, squares):
        unit.pos = at
    return list(squares)


def foes(
    cfg: lib.settings.JsonObject,
    ground: lib.grid.Grid,
    pcs: list[lib.engine.Unit],
    taken: list[lib.grid.Square],
) -> list[lib.engine.Unit]:
    """Mara and her guards from the fight's groups, each where its position says. A group's leader
    is the one its guards keep beside and protect, and the group gives up when it falls."""
    out = []
    for group in cfg["groups"]:
        group_units = []
        for entry in group["monsters"]:
            unit = monster_unit(entry, BRAINS)
            unit.data.update(REACTIONS[entry["reaction"]])
            if entry["leader"]:
                unit.data["leader"] = True
            want = lib.grid.start_square(entry["position"], cfg["party_formation"], len(pcs))
            unit.pos = lib.grid.nearest_open(ground, want, taken)
            taken.append(unit.pos)
            group_units.append(unit)
        leader = next((unit for unit in group_units if unit.data.get("leader")), None)
        for unit in group_units:
            if leader is not None and unit is not leader:
                unit.data["ward"] = leader.name
        out += group_units
    return out


def chamas(rescue: lib.settings.JsonObject, pcs: list[lib.engine.Unit]) -> lib.engine.Unit:
    """Chamas, the captive the party came to free (Joseph, 2026-12-13), with his rescuers named
    from their places in the marching order."""
    rescuers = [pcs[place - 1].name for place in rescue["rescuers"] if place <= len(pcs)]
    captive = lib.engine.Unit(
        "Chamas",
        "captive",
        rescue["max_hp"],
        rescue["ac"],
        0,
        {},
        {"freed": False, "exit": rescue["exit"], "dc": rescue["dc"], "rescuers": rescuers},
        lib.engine.captive,
        {},
        killable=False,
    )
    captive.hp = rescue["hp"]
    captive.pos = tuple(rescue["at"])
    return captive


def units(
    cfg: lib.settings.JsonObject, pcs: list[lib.engine.Unit]
) -> tuple[list[lib.engine.Unit], lib.grid.Grid]:
    """The fight's combatants and room, from its settings (cfg: settings.fight("mara_breakfast")
    .as_dict()): the party in formation, Mara and her guards, Chamas if there's a rescue, and the
    screen unless cfg leaves it out. pcs: the party's units, in marching order, given when the fight
    is run."""
    room = lib.grid.Grid(lib.house.room(cfg["room"]))
    if not cfg["screen"]:
        room.furniture.pop("screen", None)
    taken = place(room, cfg["party_formation"], pcs)
    rescue = cfg["rescue"]
    if rescue["captive"]:
        taken.append(tuple(rescue["at"]))
    us = pcs + foes(cfg, room, pcs, taken)
    if rescue["captive"]:
        us.append(chamas(rescue, pcs))
    return us, room


# the fight's settings that are tactics, as lib/engine.py reads them, by their name there
TACTICS = {
    "mindless": "mindless",
    "focus": "focus",
    "laugh_at": "laugh_at",
    "laugh_first": "laugh_first",
    "spare_laughing": "spare_laughing",
    "cover_rescuer": "screen",
    "fight_out": "fight_out",
    "wait_behind_screen": "wait_behind_screen",
    "commanders_strike": "commanders_strike",
}


def setup(
    changes: lib.settings.JsonObject | None = None,
) -> tuple[lib.settings.JsonObject, lib.settings.JsonObject]:
    """The fight's settings with changes (a plain dict) on top, checked, and the tactics the fight
    plays by."""
    cfg = lib.settings.fight(FIGHT, changes).as_dict()
    return cfg, {engine_name: cfg[name] for name, engine_name in TACTICS.items()}


def batch(
    party_names: list[str],
    level: int,
    over: lib.settings.JsonObject | None = None,
    runs: int = 2000,
    seed: int = 1,
) -> lib.settings.JsonObject:
    """Counts over runs fights. party_names: the characters (party/), in marching order, at
    level."""
    return lib.engine.party_batch(
        setup, units, lib.engine.Fight, party_names, level, over, runs, seed
    )


def one_fight(
    pcs: list[lib.engine.Unit], over: lib.settings.JsonObject | None = None, seed: int = 1
) -> lib.settings.JsonObject:
    """One fight with its log. pcs: the party's units, in marching order (engine.party_units(level,
    names), or test characters)."""
    cfg, tactics = setup(over)
    fight = lib.engine.Fight(*units(cfg, pcs), tactics, seed=seed, log=True).run()
    return {
        "result": fight.result,
        "rounds": fight.round,
        "log": [f"In the {lib.house.room(cfg['room'])['name']}"] + fight.lines,
    }


def main() -> None:
    """The command line (see the top of this file)."""
    lib.command_line.run_with_party(one_fight, batch)


if __name__ == "__main__":
    main()

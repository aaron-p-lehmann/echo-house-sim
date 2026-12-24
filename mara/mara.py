"""Mara's echo at breakfast in the Master's Library (Room 15) vs the level-2 party, with the
belladonna out. Plain Python 3, stdlib only.
python3 -m mara.mara --log --seed 7              one fight, blow by blow
python3 -m mara.mara --fights 2000               counts over many fights
python3 -m mara.mara '{"guards": 0, "haste": "always"}' --fights 2000
Fresh belladonna makes her echo solid (Estate Metaphysics). Her numbers:
lib/monsters/lady_mara_silva.json.
"""

import lib.command_line
import lib.engine
import lib.grid
import lib.house
import lib.settings

# Joseph, 2026-12-13: moved here from Room 68 (now the small guest room), which is too small
SCENE: lib.settings.JsonObject = {
    "room": "15",
    "party": ["Thun", "Blaze", "G'Norma", "Nokka", "Iver"],
    "level": 2,
    # Joseph: two, one each side of the hall door, inside: one intercepts, one is the
    # sentinel
    "guards": 2,
    # Joseph, 2026-12-13: a screen hides her table from the hall door until knocked over
    "screen": True,
    # a ring of haste (Joseph left it off): None, "always", or "concentration"
    "haste": None,
    # Joseph, 2026-12-13: the party fights to save Chamas, Mara's table, not to kill guards. Freeing
    # him from the copper frame is an action next to him (d20 + Str or Dex + proficiency vs dc).
    # Joseph, 2026-12-19: the melee fighters cover whoever frees him (Nokka did best of the
    # casters). The rest is a guess: his square, 58 max HP (a veteran's) at 1 left, AC 10. None = no
    # Chamas: fight to drop her.
    "rescue": {
        "at": [2, 13],
        "exit": "13",
        "dc": 15,
        "rescuers": ["Nokka"],
        "max_hp": 58,
        "hp": 1,
        "ac": 10,
    },
    # where everyone starts, in squares of Room 15 (the hall door is on its east wall at (5, 10.5)).
    # Joseph: the guards flank the door inside and the party is all in the room, on the door side of
    # the screen. The squares themselves are a guess.
    "at": {
        "Lady Mara Silva": [3, 13],
        "Guard 1": [4, 9],
        "Guard 2": [4, 11],
        "Thun": [3, 10],
        "Blaze": [3, 11],
        "G'Norma": [2, 10],
        "Nokka": [2, 9],
        "Iver": [4, 10],
    },
}


def units(cfg: lib.settings.JsonObject) -> tuple[list[lib.engine.Unit], lib.grid.Grid]:
    """The fight's combatants and room, from its settings (cfg): the party, Mara and her guards,
    Chamas if there's a rescue, and the screen unless cfg leaves it out."""
    pcs = lib.engine.party_units(cfg["level"], cfg["party"])
    # her guards give up when she falls
    mara = lib.engine.monster("lady_mara_silva", brain=lib.engine.fighter)
    mara.data["leader"] = True
    guards = [
        lib.engine.monster("mara_guard", brain=lib.engine.bodyguard, name=f"Guard {index + 1}")
        for index in range(cfg["guards"])
    ]
    # Joseph: one keeps its reaction for Interception on her, one stops attackers (Sentinel)
    for index, guard in enumerate(guards):
        guard.data.update(
            ward=mara.name,
            **({
                "interception": True,
                "saves_reaction": True,
            } if index % 2 == 0 else {"sentinel": True}),
        )
    us = pcs + [mara] + guards
    rescue = cfg["rescue"]
    if rescue:
        chamas = lib.engine.Unit(
            "Chamas",
            "captive",
            rescue["max_hp"],
            rescue["ac"],
            0,
            {},
            {
                "freed": False,
                "exit": rescue["exit"],
                "dc": rescue["dc"],
                "rescuers": rescue["rescuers"],
            },
            lib.engine.captive,
            {},
            killable=False,
        )
        chamas.hp = rescue["hp"]
        cfg["at"] = {**cfg["at"], "Chamas": rescue["at"]}
        us.append(chamas)
    for unit in us:
        unit.pos = tuple(cfg["at"][unit.name])
    room = lib.grid.Grid(lib.house.room(cfg["room"]))
    if not cfg["screen"]:
        room.furniture.pop("screen", None)
    return us, room


def setup(
    over: lib.settings.JsonObject | None = None,
) -> tuple[lib.settings.JsonObject, lib.settings.JsonObject]:
    cfg = {**SCENE, **(over or {})}
    # Joseph: echoes can't be charmed or controlled
    return cfg, {"mindless": True, **cfg.get("tactics", {}), "haste": cfg["haste"]}


def batch(
    over: lib.settings.JsonObject | None = None, runs: int = 2000, seed: int = 1
) -> lib.settings.JsonObject:
    cfg, tactics = setup(over)
    return lib.engine.batch(lambda: units(cfg), tactics, runs, seed)


def one_fight(
    over: lib.settings.JsonObject | None = None, seed: int = 1
) -> lib.settings.JsonObject:
    cfg, tactics = setup(over)
    fight = lib.engine.Fight(*units(cfg), tactics, seed=seed, log=True).run()
    return {
        "result": fight.result,
        "rounds": fight.round,
        "log": [f"In the {lib.house.room(cfg['room'])['name']}"] + fight.lines,
    }


def main() -> None:
    """The command line (see the top of this file)."""
    lib.command_line.run(one_fight, batch)


if __name__ == "__main__":
    main()

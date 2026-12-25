"""Iago Drastrom vs the party, the night he climbs out of the grave they dug for Loren. Runs on
../lib/engine.py through ../lib/haunts.py, which has his brain (blackguard). Its settings:
../lib/configs/fights/iago.defaults.json (open ground outdoors, where the party starts, and Iago
at the grave), inheriting fight.defaults.json and checked against iago.schema.json. Iago's own
settings, his stat block and class resources among them, are in
../lib/configs/monsters/iago_drastrom.*: level 5 at 90 HP, without Dreadful Aspect (Joseph, Dec 25).
The party and its level aren't in its settings: they're given when it's run. On the command line
they default to Joseph's party (party/load.py PARTY) at level 2. From the repo's top folder:
    python3 -m iago.iago --log --seed 7             one fight, blow by blow
    python3 -m iago.iago --fights 2000 --level 3    counts over many fights, the party at level 3
    python3 -m iago.iago --party Thun,Nokka,Iver    another party, in marching order
    python3 -m iago.iago '{"gasping": true}'        any of the fight's settings changed: here he's
                                                    still half-suffocated and starts at half HP
Iago in the fight's group is his kind and what this fight changes, such as
{"inherits": "monsters/iago_drastrom", "aspect_dc": 13}; his entry's goes_for can be "casters"."""

import lib.command_line
import lib.engine
import lib.grid
import lib.haunts
import lib.house
import lib.settings

# its settings: ../lib/configs/fights/iago.*. lineup.py gives it the party when it runs it
FIGHT = "iago"
KIND = "monsters/iago_drastrom"


class IagoFight(lib.haunts.HauntFight):
    """Dreadful Aspect's fear: a frightened character can't move closer to Iago, and only shakes
    it off when it ends a turn more than 30 ft from him. It ends after a minute."""

    def iago(self) -> lib.engine.Unit | None:
        return next((unit for unit in self.units if unit.data.get("is_iago")), None)

    def approach(self, mover: lib.engine.Unit, goal: lib.engine.Placed, sq: int = 1) -> bool:
        iago = self.iago()
        if mover.data.get("iago_fear") and iago is not None and iago.up:
            if self.dist(mover, iago) <= lib.haunts.ASPECT_RANGE:
                if self.within(mover, goal, sq):
                    return True
                # every useful step toward a goal nearer Iago is a step closer to him
                if goal is iago or self.dist(goal, iago) < self.dist(mover, iago):
                    return False
        return super().approach(mover, goal, sq)

    def turn(self, actor: lib.engine.Unit) -> None:
        super().turn(actor)
        fear = actor.data.get("iago_fear")
        if not fear or not actor.up:
            return
        iago = self.iago()
        far = iago is not None and self.dist(actor, iago) > lib.haunts.ASPECT_RANGE
        if self.round >= fear["until"] or (far and self.save(actor, "wis", fear["dc"])):
            actor.data["iago_fear"] = None
            actor.fx.discard("frightened")
            self.log(f"  {actor.name} is no longer frightened of Iago")


def iago_unit(entry: lib.settings.JsonObject) -> lib.engine.Unit:
    """Iago from a group entry of the fight: his settings with this fight's changes, his class
    resources ready, and who he goes for."""
    settings, kinds = lib.settings.monster_of(entry["monster"])
    if KIND not in kinds:
        raise ValueError(f"the Iago fight has no brain for {settings.name!r} ({kinds[0]})")
    unit = lib.haunts.paladin(lib.engine.monster(settings.as_dict(), brain=lib.haunts.blackguard))
    unit.data.update(is_iago=True, goes_for=entry["goes_for"])
    return unit


def units(
    cfg: lib.settings.JsonObject, pcs: list[lib.engine.Unit]
) -> tuple[list[lib.engine.Unit], lib.grid.Grid]:
    """The fight's combatants and ground, from its settings (cfg: settings.fight("iago")
    .as_dict()). pcs: the party's units, in marching order, given when the fight is run."""
    if cfg["room"] == lib.settings.OUTDOORS:
        width, depth = cfg["area"]
        ground = lib.grid.Grid(lib.haunts.box(width, depth, "the grounds"))
    else:
        ground = lib.grid.Grid(lib.house.room(cfg["room"]))
    formation = cfg["party_formation"]
    squares = lib.grid.formation(
        ground,
        formation["front"],
        formation["width"],
        formation["row"],
        formation["back"],
        len(pcs),
    )
    for index, (unit, at) in enumerate(zip(pcs, squares)):
        unit.pos = at
        unit.data = dict(unit.data, order=index + 1)  # marching order, for goes_for
    taken = list(squares)
    foes = []
    for group in cfg["groups"]:
        for entry in group["monsters"]:
            unit = iago_unit(entry)
            if cfg["gasping"]:
                unit.hp = unit.max // 2
            want = lib.grid.start_square(entry["position"], formation, len(pcs))
            unit.pos = lib.grid.nearest_open(ground, want, taken)
            taken.append(unit.pos)
            foes.append(unit)
    return pcs + foes, ground


def setup(
    changes: lib.settings.JsonObject | None = None,
) -> tuple[lib.settings.JsonObject, lib.settings.JsonObject]:
    """The fight's settings with changes (a plain dict) on top, checked, and the tactics the fight
    plays by: with Dreadful Aspect, a frightened melee character who can't close in throws
    instead."""
    cfg = lib.settings.fight(FIGHT, changes).as_dict()
    aspect = any(
        lib.settings.monster_of(entry["monster"])[0].aspect_dc
        for group in cfg["groups"]
        for entry in group["monsters"]
    )
    tactics: lib.settings.JsonObject = {"melee_throw": True} if aspect else {}
    return cfg, tactics


def batch(
    party_names: list[str],
    level: int,
    over: lib.settings.JsonObject | None = None,
    runs: int = 2000,
    seed: int = 1,
) -> lib.settings.JsonObject:
    """Counts over runs fights. party_names: the characters (party/), in marching order, at
    level."""
    return lib.engine.party_batch(setup, units, IagoFight, party_names, level, over, runs, seed)


def one_fight(
    pcs: list[lib.engine.Unit], over: lib.settings.JsonObject | None = None, seed: int = 1
) -> lib.settings.JsonObject:
    """One fight with its log. pcs: the party's units, in marching order (engine.party_units(level,
    names), or test characters)."""
    cfg, tactics = setup(over)
    fight = IagoFight(*units(cfg, pcs), tactics, seed=seed, log=True).run()
    return {
        "result": fight.result,
        "rounds": fight.round,
        "log": ["On the grounds, by the open grave"] + fight.lines,
    }


def main() -> None:
    """The command line (see the top of this file)."""
    lib.command_line.run_with_party(one_fight, batch)


if __name__ == "__main__":
    main()

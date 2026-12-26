"""Mother Scullery (the fallen brownie, NPCs & Entities) vs the party, in the Kitchen (Room 10, her
home hearth) and the First-Floor Hall (Room 9) outside it*. Runs on ../lib/engine.py through
../lib/haunts.py. Its settings: ../lib/configs/fights/scullery.defaults.json (the Kitchen, where the
party starts, her hearth, when she leaves, and Mother Scullery beside the hearth), inheriting
fight.defaults.json and checked against scullery.schema.json. Her stat block is in her own settings,
../lib/configs/monsters/mother_scullery.*. The party and its level aren't in its settings: they're
given when it's run. On the command line they default to Joseph's party (party/load.py PARTY) at
level 2. From the repo's top folder:
    python3 -m scullery.scullery --log --seed 7          one fight, blow by blow
    python3 -m scullery.scullery --fights 2000           counts over many fights
    python3 -m scullery.scullery --party Thun,Nokka,Iver another party, in marching order
    python3 -m scullery.scullery '{"flee_at": 0.5}'      she leaves at half HP (by default she ducks
                                                         up the chimney on her first turn, counted
                                                         as "fled"); 0: she never leaves
"""

import math

import lib.command_line
import lib.engine
import lib.events
import lib.grid
import lib.haunts
import lib.house
import lib.settings

# its settings: ../lib/configs/fights/scullery.*. lineup.py gives it the party when it runs it
FIGHT = "scullery"
KIND = "monsters/mother_scullery"
# the room outside the kitchen door, where the party comes from*
HALL = "9"

FIRE = ("skillet's fire", "Cinders", "Grease", "Soot")


def fire_resistance(
    _subscription: lib.events.Subscription,
    subscriber: lib.events.Subscriber,
    publisher: lib.events.Publisher,
    _resubscribed: list[lib.events.Subscription],
    data: lib.events.Data,
) -> tuple[bool, lib.events.Data]:
    """The kitchen's rule on a hit: a creature that resists fire takes half from fire."""
    assert isinstance(subscriber, KitchenFight) and isinstance(publisher, lib.engine.Unit)
    if not subscriber.current(subscriber, data):
        return False, {}
    if resists_fire(publisher) and any(word in data["source"] for word in FIRE):
        data["damage"] //= 2
    return True, {}


class KitchenFight(lib.haunts.HauntFight):
    """Mother Scullery's fight: a blinded attacker has disadvantage and a blinded target gives
    advantage, a character whose sheet resists fire (Blaze: Hellish Resistance) takes half her
    fire, and her escape counts as fled, not a win."""

    def attack(
        self,
        attacker: lib.engine.Unit,
        target: lib.engine.Unit,
        weapon: lib.engine.Weapon,
        adv: int = 0,
        extra: str | None = None,
    ) -> bool:
        if "blinded" in attacker.fx: adv -= 1  # noqa: E701  # pylint: disable=multiple-statements
        if "blinded" in target.fx: adv += 1  # noqa: E701  # pylint: disable=multiple-statements
        return super().attack(attacker, target, weapon, adv, extra)

    def file_rules(self, unit: lib.engine.Unit) -> None:
        super().file_rules(unit)
        unit.subscribe(lib.events.Subscription(self, {"hit": fire_resistance}))

    def check(self) -> None:
        super().check()
        mother = next((unit for unit in self.units if unit.data.get("is_scullery")), None)
        if mother and mother.gone and self.result == "win":
            self.result = "fled"


def resists_fire(unit: lib.engine.Unit) -> bool:
    """Whether a character's sheet says it resists fire (party/characters: "resist")."""
    return unit.pc and "fire" in unit.data.get("resist", ())


def cone(
    fight: lib.engine.Fight, me: lib.engine.Unit, target: lib.engine.Unit
) -> list[lib.engine.Unit]:
    """Who a 15-ft cone aimed at target catches: target, and anyone within 3 squares of her within
    about 27 degrees of the line to target (a 5e cone is as wide as it is long)*."""
    vx, vy = target.pos[0] - me.pos[0], target.pos[1] - me.pos[1]
    out: list[lib.engine.Unit] = []
    for foe in fight.foes_of(me):
        if fight.dist(me, foe) > 3: continue  # noqa: E701  # pylint: disable=multiple-statements
        ux, uy = foe.pos[0] - me.pos[0], foe.pos[1] - me.pos[1]
        if foe is target or (
            math.hypot(ux, uy)
            and math.degrees(abs(math.atan2(vx * uy - vy * ux, vx * ux + vy * uy))) <= 27
        ):
            out.append(foe)
    return out


def scullery(fight: lib.engine.Fight, me: lib.engine.Unit) -> None:
    """Joseph, 2026-12-22: she stays within reach of the chimney so she can duck out whenever she
    wants. Each turn: recharge rolls; at flee_at she steps into the hearth and is gone; else she
    takes the square beside the hearth that puts the most characters in her reach, then a cone
    (Grease first, then Soot) if it would catch two or more, else her Multiattack: the skillet at
    someone beside her (lowest AC) plus Scorching Cinders (at the same target, or the nearest
    character she can see if nobody is beside her)."""
    data = me.data
    hearth = tuple(fight.tactics["hearth"])
    recharge_cones(fight, data)
    if fight.tactics.get("flee_at") and me.hp <= me.max * fight.tactics["flee_at"]:
        me.gone = True
        fight.log("   she steps into the hearth and rides the smoke away")
        return
    foes = fight.foes_of(me)
    if not foes: return  # noqa: E701  # pylint: disable=multiple-statements
    step_beside_hearth(fight, me, foes, hearth)
    close = [foe for foe in foes if fight.within(me, foe, 1)]
    target = (
        min(close, key=lambda foe: (foe.ac, foe.hp))
        if close
        else min(foes, key=lambda foe: fight.dist(me, foe))
    )
    if try_cones(fight, me, target):
        return
    if close and fight.attack(me, target, data["weapon"]) and target.up:
        fight.hurt(
            target, fight.roll("1d6"), "Mother Scullery's skillet's fire", True, "fire"
        )
    if target.up and fight.sees(me, target) and fight.dist(me, target) <= 6:
        fight.attack(me, target, data["cinders"])


def recharge_cones(fight: lib.engine.Fight, data: lib.settings.JsonObject) -> None:
    for kind in ("grease", "soot"):
        if not data.get(kind + "_ready", True) and fight.rng.randint(1, 6) >= 5:
            data[kind + "_ready"] = True


def step_beside_hearth(
    fight: lib.engine.Fight,
    me: lib.engine.Unit,
    foes: list[lib.engine.Unit],
    hearth: lib.grid.Square,
) -> None:
    """She takes the free square beside the hearth that puts the most characters in her reach (then
    the one nearest a character, then staying put)."""
    taken = fight.taken(me)
    spots = [
        cell
        for cell in fight.grid.cells
        if fight.grid.dist(cell, hearth) <= 1 and cell not in taken
    ]
    if spots:  # *she moves freely between these squares (no opportunity attacks counted)
        me.pos = max(
            spots,
            key=lambda cell: (
                sum(fight.grid.dist(cell, foe.pos) <= 1 for foe in foes),
                -min(fight.grid.dist(cell, foe.pos) for foe in foes),
                cell == me.pos,
            ),
        )


def try_cones(fight: lib.engine.Fight, me: lib.engine.Unit, target: lib.engine.Unit) -> bool:
    """A cone at target (Grease first, then Soot) if one is ready, target is within 15 ft and it
    would catch two or more; True if she used one."""
    for kind, dc, ab, dmg, fx, name in (
        ("grease", 13, "dex", "3d6", "prone", "Scorching Grease"),
        ("soot", 12, "con", "2d6", "blinded", "Soot and Cinder Cloud"),
    ):
        if me.data.get(kind + "_ready", True) and fight.dist(me, target) <= 3:
            hit = cone(fight, me, target)
            if len(hit) >= 2:
                me.data[kind + "_ready"] = False
                fight.log(f"   {name} ({len(hit)} caught)")
                for foe in hit:
                    cone_hits(fight, foe, (ab, dc, dmg, fx, name))
                return True
    return False


def cone_hits(
    fight: lib.engine.Fight, foe: lib.engine.Unit, cone_kind: tuple[str, int, str, str, str]
) -> None:
    """One character caught in a cone makes the save; a failure takes the damage and the effect."""
    ab, dc, dmg, fx, name = cone_kind
    if not fight.save(foe, ab, dc):
        foe.fx.add(fx)
        fight.hurt(foe, fight.roll(dmg), name, magic=True)
        if foe.up:
            fight.log(f"   {foe.name} is {fx}")


def scullery_unit(entry: lib.settings.JsonObject) -> lib.engine.Unit:
    """Mother Scullery from a group entry of the fight: her settings with this fight's changes and
    her Scorching Cinders ready as a second weapon."""
    settings, kinds = lib.settings.monster_of(entry["monster"])
    if KIND not in kinds:
        raise ValueError(f"the Kitchen fight has no brain for {settings.name!r} ({kinds[0]})")
    mother = lib.engine.monster(settings.as_dict(), brain=scullery)
    cinders = next(
        action for action in mother.data["actions"] if action["name"] == "Scorching Cinders"
    )
    mother.data["cinders"] = {
        "name": "Scorching Cinders",
        "hit": cinders["to_hit"],
        "dmg": cinders["damage"],
        "type": cinders["type"],
        "melee": False,
        "magic": True,
        "reach": 5,
        "range": cinders["range"],
    }
    mother.data.update(is_scullery=True, goes_for=entry["goes_for"])
    return mother


def kitchen(number: str) -> lib.grid.Grid:
    """The Kitchen (room number) and the hall outside its door*."""
    ground = lib.grid.Grid(lib.house.room(number))
    ground.cells |= lib.grid.Grid(lib.house.room(HALL)).cells
    return ground


def units(
    cfg: lib.settings.JsonObject, pcs: list[lib.engine.Unit]
) -> tuple[list[lib.engine.Unit], lib.grid.Grid]:
    """The fight's combatants and ground, from its settings (cfg: settings.fight("scullery")
    .as_dict()). pcs: the party's units, in marching order, given when the fight is run."""
    ground = kitchen(cfg["room"])
    taken = lib.engine.place_party(ground, cfg["party_formation"], pcs)
    foes = lib.engine.place_monsters(ground, cfg, len(pcs), taken, scullery_unit)
    return pcs + foes, ground


def setup(
    changes: lib.settings.JsonObject | None = None,
) -> tuple[lib.settings.JsonObject, lib.settings.JsonObject]:
    """The fight's settings with changes (a plain dict) on top, checked, and the tactics her brain
    plays by: her hearth and when she leaves."""
    cfg = lib.settings.fight(FIGHT, changes).as_dict()
    return cfg, {"flee_at": cfg["flee_at"], "hearth": cfg["hearth"]}


def batch(
    party_names: list[str],
    level: int,
    over: lib.settings.JsonObject | None = None,
    runs: int = 2000,
    seed: int = 1,
) -> lib.settings.JsonObject:
    """Counts over runs fights. party_names: the characters (party/), in marching order, at
    level."""
    return lib.engine.party_batch(setup, units, KitchenFight, party_names, level, over, runs, seed)


def one_fight(
    pcs: list[lib.engine.Unit], over: lib.settings.JsonObject | None = None, seed: int = 1
) -> lib.settings.JsonObject:
    """One fight with its log. pcs: the party's units, in marching order (engine.party_units(level,
    names), or test characters)."""
    cfg, tactics = setup(over)
    fight = KitchenFight(*units(cfg, pcs), tactics, seed=seed, log=True).run()
    return {"result": fight.result, "rounds": fight.round, "log": ["In the Kitchen"] + fight.lines}


def main() -> None:
    """The command line (see the top of this file)."""
    lib.command_line.run_with_party(one_fight, batch)


if __name__ == "__main__":
    main()

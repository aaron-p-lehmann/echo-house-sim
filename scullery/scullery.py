"""Mother Scullery (the fallen brownie, NPCs & Entities) vs the level-2 party, in the Kitchen (Room
10, her home hearth) and the First-Floor Hall (Room 9) outside it*. Runs on ../lib/engine.py through
../lib/haunts.py. Stat block: ../lib/monsters/mother_scullery.json. From the repo's top folder:
    python3 -m scullery.scullery --log --seed 7       one fight, blow by blow
    python3 -m scullery.scullery --fights 2000        counts over many fights
    python3 -m scullery.scullery '{"flee_at": null}'  she never leaves (by default she ducks up the
                                                      chimney at half HP, counted as "fled")"""

import math

import lib.command_line
import lib.engine
import lib.grid
import lib.haunts
import lib.house
import lib.settings

# Fauna out, as in the other sims
SCENE: lib.settings.JsonObject = {
    "party": ["Thun", "Blaze", "G'Norma", "Nokka", "Iver"],
    "level": 2,
    # Joseph, 2026-12-22: she doesn't fight to the end. At this fraction of her HP she
    # steps into the
    "flee_at": 0.5,
    # hearth and smoke-rides away (Smoke Ride needs no recharge); None = she fights on*
    # the kitchen hearth on stack 6 (the map's f1_stacks); she never strays more than a
    # step from it
    "hearth": [12, 12],
    # she comes out of the kitchen hearth (stack 6)*; the party comes from the hall
    "scullery_at": [12, 11],
    "party_at": [[10, 12], [10, 11], [9, 12], [9, 11], [9, 10]],
}

FIRE = ("skillet's fire", "Cinders", "Grease", "Soot")


class KitchenFight(lib.haunts.HauntFight):
    """Mother Scullery's fight: a blinded attacker has disadvantage and a blinded target gives
    advantage, Blaze resists her fire (Hellish Resistance), and her escape counts as fled, not a
    win."""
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

    def hurt(self, target: lib.engine.Unit, amount: int, src: str, magic: bool = False) -> None:
        # tiefling: Hellish Resistance
        if target.name == "Blaze" and any(word in src for word in FIRE):
            amount //= 2
        super().hurt(target, amount, src, magic)

    def check(self) -> None:
        super().check()
        mother = next((unit for unit in self.units if unit.name == "Mother Scullery"), None)
        if mother and mother.gone and self.result == "win":
            self.result = "fled"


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
        fight.hurt(target, fight.roll("1d6"), "Mother Scullery's skillet's fire", magic=True)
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


def units(cfg: lib.settings.JsonObject) -> tuple[list[lib.engine.Unit], lib.grid.Grid]:
    """The fight's combatants and room, from its settings (cfg): the party and Mother Scullery with
    her Scorching Cinders, in the Kitchen and the hall outside it."""
    pcs = lib.engine.party_units(cfg["level"], cfg["party"])
    mother = lib.engine.monster("mother_scullery", brain=scullery)
    cinders = next(
        action for action in mother.data["actions"] if action["name"] == "Scorching Cinders"
    )
    mother.data["cinders"] = {
        "name": "Scorching Cinders",
        "hit": cinders["to_hit"],
        "dmg": cinders["damage"],
        "melee": False,
        "magic": True,
        "reach": 5,
        "range": 30,
    }
    mother.pos = tuple(cfg["scullery_at"])
    for unit, at in zip(pcs, cfg["party_at"]):
        unit.pos = tuple(at)
    room = lib.grid.Grid(lib.house.room("10"))
    room.cells |= lib.grid.Grid(lib.house.room("9")).cells
    return pcs + [mother], room


def setup(
    over: lib.settings.JsonObject | None = None,
) -> tuple[lib.settings.JsonObject, lib.settings.JsonObject]:
    cfg = {**SCENE, **(over or {})}
    return cfg, {**cfg.get("tactics", {}), "flee_at": cfg["flee_at"], "hearth": cfg["hearth"]}


def batch(
    over: lib.settings.JsonObject | None = None, runs: int = 2000, seed: int = 1
) -> lib.settings.JsonObject:
    cfg, tactics = setup(over)
    return lib.engine.batch(lambda: units(cfg), tactics, runs, seed, fight=KitchenFight)


def one_fight(
    over: lib.settings.JsonObject | None = None, seed: int = 1
) -> lib.settings.JsonObject:
    cfg, tactics = setup(over)
    fight = KitchenFight(*units(cfg), tactics, seed=seed, log=True).run()
    return {"result": fight.result, "rounds": fight.round, "log": ["In the Kitchen"] + fight.lines}


def main() -> None:
    """The command line (see the top of this file)."""
    lib.command_line.run(one_fight, batch)


if __name__ == "__main__":
    main()

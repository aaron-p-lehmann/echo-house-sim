"""The gremlins in the Wine Cellar (Room 27) vs the level-2 party. Plain Python 3, stdlib only. Runs
on ../lib/engine.py through ../lib/haunts.py.
python3 -m gremlins.gremlins --log --seed 7                 one fight, blow by blow
python3 -m gremlins.gremlins --fights 2000                  counts over many fights
python3 -m gremlins.gremlins '{"count": 8, "returns": 2}' --fights 2000
Stat blocks: ../lib/monsters/gremishka.json and gremishka_swarm.json (partly unchecked: see their
notes).
"""

import lib.command_line
import lib.engine
import lib.grid
import lib.haunts
import lib.house
import lib.settings

# Fauna: Heather wanders off
SCENE: lib.settings.JsonObject = {
    "room": "27",
    "party": ["Thun", "Blaze", "G'Norma", "Nokka", "Iver"],
    "level": 2,
    "count": 3,  # Joseph, 2026-12-22: three
    # times they've reformed since being killed (once, in the October 24 fight)
    "returns": 1,
    # a guess at "come back stronger", per return
    "stronger": {"hp": 5, "to_hit": 1, "damage": 1},
    # Magic Allergy: each gremlin reacts once to a spell cast within 30 ft
    "allergy": True,
    # the casters cast nothing (no cantrips either) and fight with weapons instead
    "hold_spells": False,
    # the party comes down the stairs at the west end; the meowing comes from the back (east) corner
    "party_at": [[4, 12], [4, 13], [4, 11], [5, 12], [5, 13]],
    "gremlins_at": [
        [11, 14],
        [11, 13],
        [10, 14],
        [11, 12],
        [10, 13],
        [10, 12],
        [9, 14],
        [9, 13],
        [11, 11],
        [10, 11],
    ],
}

# the party's spell attack rolls
SPELL_ATTACKS = ("Starry Wisp", "Sorcerous Burst", "Fire Bolt", "Produce Flame")


class CellarFight(lib.haunts.HauntFight):
    """The Wine Cellar fight: the gremlins' Magic Allergy to spells cast nearby, and the swarms it
    can make, which take half damage from weapons and turn spell attacks aside."""
    def on_cast(self, caster: lib.engine.Unit) -> None:
        """Magic Allergy (VRGtR): right after a spell within 30 ft, each gremlin that hasn't reacted
        yet today rolls a d6."""
        if not self.tactics.get("allergy"):
            return
        for gremlin in [
            unit
            for unit in self.units
            if unit.data.get("allergy_left") and unit.up and self.dist(unit, caster) <= 6
        ]:
            gremlin.data["allergy_left"] = False
            roll = self.rng.randint(1, 6)
            if roll <= 2:
                self.log(f"   {gremlin.name} sparks: a burst of raw magic")
                for unit in [
                    unit
                    for unit in self.units
                    if unit.up and unit is not gremlin and self.dist(unit, gremlin) <= 6
                ]:
                    if not self.save(unit, "con", 10):
                        self.hurt(unit, self.roll("1d6"), f"{gremlin.name}'s burst", magic=True)
            elif roll <= 4:
                self.heal(gremlin, self.roll("1d6"), f"{gremlin.name} feeds on the spell")
            else:
                self.log(f"   {gremlin.name} EXPLODES into a swarm")
                gremlin.hp = 0
                gremlin.gone = True
                sw = lib.engine.monster(
                    "gremishka_swarm", brain=lib.haunts.gremlin, name=f"Swarm from {gremlin.name}"
                )
                # a swarm: weapons do half (handled in hurt below)
                sw.data["resist_physical"] = True
                sw.data["speed_sq"] = 5
                # 1d6+2 piercing (plus the force) at half HP or less
                sw.data["half_damage"] = sw.data["actions"][0]["half_damage"]
                # Limited Spell Immunity: it passes saves against spells
                for ab in ("wis", "dex", "cha"):
                    sw.saves[ab] = 30
                sw.pos = gremlin.pos
                self.join(sw, gremlin)

    def attack(
        self,
        attacker: lib.engine.Unit,
        target: lib.engine.Unit,
        weapon: lib.engine.Weapon,
        adv: int = 0,
        extra: str | None = None,
    ) -> bool:
        if (
            target.data.get("resist_physical")
            and target.up
            and any(spell in weapon["name"] for spell in SPELL_ATTACKS)
        ):
            self.log(
                f"   {attacker.name}'s {weapon['name']} misses the swarm (Limited Spell Immunity)"
            )
            # Spell Redirection: the spell hits another creature of its choice within 30 ft
            if not target.reacted:
                others = [
                    unit
                    for unit in self.units
                    if unit.side == "party"
                    and unit.up
                    and self.dist(target, unit) <= 6
                    and self.sees(target, unit)
                ]
                if others:
                    target.reacted = True
                    victim = min(others, key=lambda unit: unit.hp)
                    self.log(f"   {target.name} turns it on {victim.name}")
                    self.hurt(
                        victim,
                        self.roll(weapon["dmg"]),
                        f"{attacker.name}'s {weapon['name']} (turned by the swarm)",
                        magic=True,
                    )
            return False
        return super().attack(attacker, target, weapon, adv, extra)

    def hurt(self, target: lib.engine.Unit, amount: int, src: str, magic: bool = False) -> None:
        if target.data.get("resist_physical") and target.up:
            # weapons do half
            if not any(word in src for word in lib.haunts.SPELL_WORDS + ("smite", "burst")):
                amount //= 2
        super().hurt(target, amount, src, magic)


def units(cfg: lib.settings.JsonObject) -> tuple[list[lib.engine.Unit], lib.grid.Grid]:
    """The fight's combatants and room, from its settings (cfg): the party (weapons only if
    hold_spells) and the gremlins, raised by the stronger settings once per return."""
    pcs = lib.engine.party_units(cfg["level"], cfg["party"])
    # nothing magical to set the gremlins off: weapons only, no Cure Wounds either
    if cfg["hold_spells"]:
        for unit in pcs:
            unit.res["slots"] = unit.res["sp"] = 0
            # throw the dagger or spear
            if unit.data["ranged"].get("cantrip"):
                unit.data = dict(unit.data, ranged=dict(unit.data["melee"], range=20))
    up = cfg["stronger"]
    returns = cfg["returns"]
    gs = []
    for index in range(cfg["count"]):
        gremlin = lib.engine.monster(
            "gremishka", brain=lib.haunts.gremlin, name=f"Gremlin {index + 1}"
        )
        gremlin.hp = gremlin.max = gremlin.max + up["hp"] * returns
        # Bite: 1d4+2 piercing plus 1d6 force
        weapon = gremlin.data["weapon"]
        force = gremlin.data["actions"][0]["extra"]
        gremlin.data["weapon"] = dict(
            weapon,
            hit=weapon["hit"] + up["to_hit"] * returns,
            dmg=f"{weapon['dmg']}+{force}" + (f"+{up['damage'] * returns}" if returns else ""),
        )
        gremlin.data["allergy_left"] = True
        gs.append(gremlin)
    for unit, at in zip(pcs, cfg["party_at"]):
        unit.pos = tuple(at)
    for unit, at in zip(gs, cfg["gremlins_at"]):
        unit.pos = tuple(at)
    return pcs + gs, lib.grid.Grid(lib.house.room(cfg["room"]))


def setup(
    over: lib.settings.JsonObject | None = None,
) -> tuple[lib.settings.JsonObject, lib.settings.JsonObject]:
    cfg = {**SCENE, **(over or {})}
    tactics = {**cfg.get("tactics", {}), "allergy": cfg["allergy"]}
    if cfg["hold_spells"]:
        tactics.update(booming_blade=False, gnorma_table=False, faerie_fire=False)
    return cfg, tactics


def batch(
    over: lib.settings.JsonObject | None = None, runs: int = 2000, seed: int = 1
) -> lib.settings.JsonObject:
    cfg, tactics = setup(over)
    return lib.engine.batch(lambda: units(cfg), tactics, runs, seed, fight=CellarFight)


def one_fight(
    over: lib.settings.JsonObject | None = None, seed: int = 1
) -> lib.settings.JsonObject:
    cfg, tactics = setup(over)
    fight = CellarFight(*units(cfg), tactics, seed=seed, log=True).run()
    return {
        "result": fight.result,
        "rounds": fight.round,
        "log": ["In the Wine Cellar"] + fight.lines,
    }


def main() -> None:
    """The command line (see the top of this file)."""
    lib.command_line.run(one_fight, batch)


if __name__ == "__main__":
    main()

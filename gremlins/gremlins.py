"""The gremlins in the Wine Cellar (Room 27). Runs on ../lib/engine.py through ../lib/haunts.py,
which has their brain (gremlin). Its settings: ../lib/configs/fights/gremlins.defaults.json (the
room, where the party starts, and the three gremlins in the back corner), inheriting
fight.defaults.json and checked against gremlins.schema.json. The gremlins' own settings are in
../lib/configs/monsters/cellar_gremlin.* (the gremishka's, gremishka.*, with their coming back), and
the swarm a gremlin can explode into is gremishka_swarm.*. Each time they come back stronger is a
new settings file inheriting cellar_gremlin's (Joseph, Dec 25).
The party and its level aren't in its settings: they're given when it's run. On the command line
they default to Joseph's party (party/load.py PARTY) at level 2. From the repo's top folder:
    python3 -m gremlins.gremlins --log --seed 7             one fight, blow by blow
    python3 -m gremlins.gremlins --fights 2000 --level 3    counts over many fights, at level 3
    python3 -m gremlins.gremlins --party Thun,Nokka,Iver    another party, in marching order
    python3 -m gremlins.gremlins '{"hold_spells": "from_start"}'
                                                            any of the fight's settings changed:
                                                            here the casters cast nothing
A gremlin in the fight's group is its kind and what this fight changes, such as
{"inherits": "monsters/cellar_gremlin", "name": "Gremlin 1", "allergy": false}."""

import lib.command_line
import lib.engine
import lib.events
import lib.grid
import lib.haunts
import lib.house
import lib.settings

# its settings: ../lib/configs/fights/gremlins.*. lineup.py gives it the party when it runs it
FIGHT = "gremlins"
KIND = "monsters/gremishka"

# the party's spell attack rolls
SPELL_ATTACKS = ("Starry Wisp", "Sorcerous Burst", "Fire Bolt", "Produce Flame")
# the party's spells that aren't slot spells or cantrip attacks: off while it holds its spells
HOLD_TACTICS: lib.settings.JsonObject = {
    "booming_blade": False,
    "gnorma_table": False,
    "faerie_fire": False,
}


def hold_spells(pcs: list[lib.engine.Unit]) -> None:
    """The casters cast nothing more (no Cure Wounds either) and throw or swing their dagger or
    spear: nothing magical to set the gremlins off."""
    for unit in pcs:
        unit.res["slots"] = unit.res["sp"] = 0
        if unit.data["ranged"].get("cantrip"):
            unit.data = dict(unit.data, ranged=dict(unit.data["melee"], range=20))


class CellarFight(lib.haunts.HauntFight):
    """The Wine Cellar fight: the gremlins' Magic Allergy to spells cast nearby, and the swarms it
    can make, which take half damage from weapons and turn spell attacks aside."""
    def on_cast(self, caster: lib.engine.Unit) -> None:
        """Magic Allergy (VRGtR): right after a spell within 30 ft, each gremlin that hasn't reacted
        yet today rolls a d6. With hold_spells "after_first_reaction", the party casts nothing more
        once one has."""
        reacted = False
        for gremlin in [
            unit
            for unit in self.units
            if unit.data.get("allergy_left") and unit.up and self.dist(unit, caster) <= 6
        ]:
            gremlin.data["allergy_left"] = False
            reacted = True
            roll = self.rng.randint(1, 6)
            if roll <= 2:
                self.log(f"   {gremlin.name} sparks: a burst of raw magic")
                for unit in [
                    unit
                    for unit in self.units
                    if unit.up and unit is not gremlin and self.dist(unit, gremlin) <= 6
                ]:
                    if not self.save(unit, "con", 10):
                        self.hurt(
                            unit, self.roll("1d6"), f"{gremlin.name}'s burst", True, "force"
                        )
            elif roll <= 4:
                self.heal(gremlin, self.roll("1d6"), f"{gremlin.name} feeds on the spell")
            else:
                self.log(f"   {gremlin.name} EXPLODES into a swarm")
                gremlin.hp = 0
                gremlin.gone = True
                sw = swarm_unit(gremlin.data["swarm"], f"Swarm from {gremlin.name}")
                sw.pos = gremlin.pos
                self.join(sw, gremlin)
        if reacted and self.tactics.get("hold_after_reaction"):
            self.tactics.update(HOLD_TACTICS, hold_after_reaction=False)
            hold_spells([unit for unit in self.units if unit.side == "party"])
            self.log("   The party stops casting")

    def attack(
        self,
        attacker: lib.engine.Unit,
        target: lib.engine.Unit,
        weapon: lib.engine.Weapon,
        adv: int = 0,
        extra: str | None = None,
    ) -> bool:
        if (
            target.data.get("limited_spell_immunity")
            and target.up
            and any(spell in weapon["name"] for spell in SPELL_ATTACKS)
        ):
            self.log(
                f"   {attacker.name}'s {weapon['name']} misses the swarm (Limited Spell Immunity)"
            )
            # Spell Redirection: the spell hits another creature of its choice within 30 ft
            if target.data.get("spell_redirection") and not target.reacted:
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
                        damage_type=weapon["type"],
                    )
            return False
        return super().attack(attacker, target, weapon, adv, extra)

    def file_rules(self, unit: lib.engine.Unit) -> None:
        super().file_rules(unit)
        unit.subscribe(lib.events.Subscription(self, {"hit": swarm_resistance}))


def swarm_resistance(
    _subscription: lib.events.Subscription,
    subscriber: lib.events.Subscriber,
    publisher: lib.events.Publisher,
    _resubscribed: list[lib.events.Subscription],
    data: lib.events.Data,
) -> tuple[bool, lib.events.Data]:
    """The cellar's rule on a hit: a swarm still up takes half from weapons (anything but a spell,
    a smite or a burst)."""
    assert isinstance(subscriber, CellarFight) and isinstance(publisher, lib.engine.Unit)
    if not subscriber.current(subscriber, data):
        return False, {}
    if (
        publisher.data.get("resist_physical")
        and publisher.up
        and not any(word in data["source"] for word in lib.haunts.SPELL_WORDS + ("smite", "burst"))
    ):
        data["damage"] //= 2
    return True, {}


def swarm_unit(kind: str, name: str) -> lib.engine.Unit:
    """The swarm a gremlin's Magic Allergy explodes it into, from its settings (kind:
    "gremishka_swarm"), named for the gremlin it came from."""
    settings = lib.settings.monster(kind)
    unit = lib.engine.monster(settings.as_dict(), brain=lib.haunts.gremlin, name=name)
    resist = settings.resist.lower()
    # a swarm: weapons do half (swarm_resistance)
    unit.data["resist_physical"] = all(
        word in resist for word in ("bludgeoning", "piercing", "slashing")
    )
    # Bites: 3d6+2 piercing (1d6+2 at half HP or less) plus 2d6 force; the engine ignores an
    # action's extra damage, so it's joined on here (issue #54)
    bites = unit.data["actions"][0]
    unit.data["weapon"] = dict(unit.data["weapon"], dmg=f"{bites['damage']}+{bites['extra']}")
    unit.data["half_damage"] = f"{bites['half_damage']}+{bites['extra']}"
    if settings.limited_spell_immunity:
        # it passes saves against spells (the party's spells ask for these)
        for ability in ("wis", "dex", "cha"):
            unit.saves[ability] = 30
    return unit


def gremlin_unit(entry: lib.settings.JsonObject) -> lib.engine.Unit:
    """A gremlin from a group entry of the fight: its settings with this fight's changes, its Bite
    with the force damage added in, and its Magic Allergy ready (once a day)."""
    settings, kinds = lib.settings.monster_of(entry["monster"])
    if KIND not in kinds:
        raise ValueError(f"the gremlins fight has no brain for {settings.name!r} ({kinds[0]})")
    unit = lib.engine.monster(settings.as_dict(), brain=lib.haunts.gremlin)
    # Bite: 1d4+2 piercing plus 1d6 force; the engine ignores an action's extra damage, so it's
    # joined on here (issue #54)
    bite = unit.data["actions"][0]
    unit.data["weapon"] = dict(
        unit.data["weapon"], dmg=f"{unit.data['weapon']['dmg']}+{bite['extra']}"
    )
    unit.data["allergy_left"] = settings.allergy
    return unit


def units(
    cfg: lib.settings.JsonObject, pcs: list[lib.engine.Unit]
) -> tuple[list[lib.engine.Unit], lib.grid.Grid]:
    """The fight's combatants and room, from its settings (cfg: settings.fight("gremlins")
    .as_dict()). pcs: the party's units, in marching order, given when the fight is run; with
    hold_spells "from_start", they fight with weapons only."""
    room = lib.grid.Grid(lib.house.room(cfg["room"]))
    if cfg["hold_spells"] == "from_start":
        hold_spells(pcs)
    formation = cfg["party_formation"]
    squares = lib.grid.party_squares(room, formation, len(pcs))
    for unit, at in zip(pcs, squares):
        unit.pos = at
    taken = list(squares)
    foes = []
    for group in cfg["groups"]:
        for entry in group["monsters"]:
            unit = gremlin_unit(entry)
            want = lib.grid.start_square(entry["position"], formation, len(pcs))
            unit.pos = lib.grid.nearest_open(room, want, taken)
            taken.append(unit.pos)
            foes.append(unit)
    return pcs + foes, room


def setup(
    changes: lib.settings.JsonObject | None = None,
) -> tuple[lib.settings.JsonObject, lib.settings.JsonObject]:
    """The fight's settings with changes (a plain dict) on top, checked, and the tactics the fight
    plays by: with hold_spells "from_start", nobody casts Booming Blade, Faerie Fire or G'Norma's
    table, and with "after_first_reaction", nobody does once a gremlin's Magic Allergy goes off."""
    cfg = lib.settings.fight(FIGHT, changes).as_dict()
    tactics: lib.settings.JsonObject = {}
    if cfg["hold_spells"] == "from_start":
        tactics.update(HOLD_TACTICS)
    tactics["hold_after_reaction"] = cfg["hold_spells"] == "after_first_reaction"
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
    return lib.engine.party_batch(setup, units, CellarFight, party_names, level, over, runs, seed)


def one_fight(
    pcs: list[lib.engine.Unit], over: lib.settings.JsonObject | None = None, seed: int = 1
) -> lib.settings.JsonObject:
    """One fight with its log. pcs: the party's units, in marching order (engine.party_units(level,
    names), or test characters)."""
    cfg, tactics = setup(over)
    fight = CellarFight(*units(cfg, pcs), tactics, seed=seed, log=True).run()
    return {
        "result": fight.result,
        "rounds": fight.round,
        "log": ["In the Wine Cellar"] + fight.lines,
    }


def main() -> None:
    """The command line (see the top of this file)."""
    lib.command_line.run_with_party(one_fight, batch)


if __name__ == "__main__":
    main()

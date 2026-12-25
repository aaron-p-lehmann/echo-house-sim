"""Four ghouls in the Family Room (Room 22, third floor) vs the party, two at a time (Joseph, Dec
22), on the general engine (../lib/engine.py through ../lib/haunts.py). Its settings:
../lib/configs/fights/ghouls.defaults.json (where the party starts, the two pairs of ghouls, and
when the next ones come in), inheriting fight.defaults.json and checked against ghouls.schema.json.
The ghoul's own settings, its claws' effect among them, are in ../lib/configs/monsters/ghoul.*. The
party and its level aren't in its settings: they're given when it's run. On the command line they
default to Joseph's party (party/load.py PARTY) at level 2. From the repo's top folder:
    python3 -m ghouls.ghouls --log --seed 7             one fight, blow by blow
    python3 -m ghouls.ghouls --fights 2000 --level 3    counts over many fights, at level 3
    python3 -m ghouls.ghouls --party Thun,Nokka,Iver    another party, in marching order
    python3 -m ghouls.ghouls '{"next_group": "one for each that drops"}'   a setting changed
A ghoul in the fight's groups is its kind and what this fight changes, such as
{"inherits": "monsters/ghoul", "name": "Ghoul 5", "claw_effect": "frightened"}."""

import random

import lib.command_line
import lib.engine
import lib.grid
import lib.haunts
import lib.house
import lib.settings

# its settings: ../lib/configs/fights/ghouls.*. lineup.py gives it the party when it runs it
FIGHT = "ghouls"
GHOUL = "monsters/ghoul"
WHOLE_GROUP = "once the group before is down"
ONE_FOR_ONE = "one for each that drops"


def ghoul_brain(fight: lib.engine.Fight, me: lib.engine.Unit) -> None:
    """A ghoul's turn: GhoulFight.ghoul_turn (it needs the fight's tactics and who it's holding)."""
    assert isinstance(fight, GhoulFight), "a ghoul fights only in the ghouls fight"
    fight.ghoul_turn(me)


def ghoul_unit(entry: lib.settings.JsonObject) -> lib.engine.Unit:
    """A ghoul from a fight's monster entry: its own settings with this fight's changes, its claws'
    effect and DC, and its goes_for. Raises ValueError for a monster that isn't a ghoul, and
    SettingError for a bad setting."""
    settings, kinds = lib.settings.monster_of(entry["monster"])
    if GHOUL not in kinds:
        raise ValueError(f"the ghouls fight has no brain for {settings.name!r} ({kinds[0]})")
    unit = lib.engine.monster(settings.as_dict(), brain=ghoul_brain)
    unit.data.update(
        ghoul=True,
        claw_effect=settings.claw_effect,
        claw_dc=settings.claw_dc,
        goes_for=entry["goes_for"],
        wakes=entry["wakes"],
    )
    return unit


class FamilyRoomGrid(lib.grid.Grid):
    """The Family Room: a Grid that also carries the ghouls still to come in (reserves), so they
    reach the fight through engine.batch, which hands a fight only its units and grid."""
    reserves: list[lib.engine.Unit]


def units(
    cfg: lib.settings.JsonObject, pcs: list[lib.engine.Unit]
) -> tuple[list[lib.engine.Unit], FamilyRoomGrid]:
    """The fight's combatants and room, from its settings (cfg: settings.fight("ghouls")
    .as_dict()). pcs: the party's units, in marching order, given when the fight is run. The first
    group's ghouls start on their squares; the other groups' wait in the room's reserves, in order,
    each knowing the square it comes in on. Raises SettingError for a surprise other than "none"
    (this fight has no surprise rule yet)."""
    if cfg["surprise"] != "none":
        raise lib.settings.SettingError(
            "surprise", cfg["surprise"], "should be \"none\": the ghouls fight has no surprise rule"
        )
    room = FamilyRoomGrid(lib.house.room(cfg["room"]))
    pf = cfg["party_formation"]  # any party size (Joseph, Dec 23)
    taken = lib.engine.place_party(room, pf, pcs)
    first: list[lib.engine.Unit] = []
    room.reserves = []
    for group_index, group in enumerate(cfg["groups"]):
        for entry in group["monsters"]:
            unit = ghoul_unit(entry)
            unit.data["group"] = group["name"]
            want = lib.grid.start_square(entry["position"], pf, len(pcs))
            if group_index == 0 and entry["wakes"] == 1:
                unit.pos = lib.grid.nearest_open(room, want, taken)
                taken.append(unit.pos)
                first.append(unit)
            else:
                unit.data["enters_at"] = want
                room.reserves.append(unit)
    return pcs + first, room


class GhoulFight(lib.haunts.HauntFight):
    """The ghouls' fight: a ghoul's claws can leave its target poisoned or frightened (its
    claw_effect), and the ghouls still to come in arrive by the fight's next_group."""
    grid: FamilyRoomGrid  # units() makes it

    # Accepted until Joseph's refactor (PR #14): the fight takes its fighters, grid and settings one
    # by one
    # pylint: disable-next=too-many-arguments,too-many-positional-arguments
    def __init__(
        self,
        fighters: list[lib.engine.Unit],
        grid: FamilyRoomGrid,
        tactics: lib.settings.JsonObject | None = None,
        seed: int = 1,
        log: bool = False,
        rng: random.Random | None = None,
    ) -> None:
        super().__init__(fighters, grid, tactics, seed, log, rng)
        self.reserves = list(grid.reserves)
        self.replaced: set[int] = set()  # ids of the dropped ghouls already replaced
        self.holds: dict[int, lib.engine.Unit] = {}  # each ghoul's catch, by the ghoul's id
        self.in_painting = 0  # characters shoved through the painting this fight

    # ---------- the ghouls' tactics (Joseph, Dec 25) ----------
    def ghoul_turn(self, me: lib.engine.Unit) -> None:
        """A ghoul drags the character it holds toward the painting; else grabs a helpless one it
        can reach this turn (with the painting's shove on: no roll, Joseph, Dec 25); else claws its
        target. Its catch stays held until they break free (escape) or it drops."""
        held = self.holds.get(id(me))
        if held and (held.dead or held.gone):
            del self.holds[id(me)]
            held = None
        if held:
            self.drag(me, held)
            return
        prey = self.prey_for(me)
        if prey:
            if self.approach(me, prey, 1):
                self.holds[id(me)] = prey
                self.log(f"   {me.name} grabs {prey.name}")
            return
        me.target = self.ghoul_target(me)
        if me.target and self.approach(me, me.target, self.reach(me)):
            self.attack(me, me.target, me.data["weapon"])

    @staticmethod
    def helpless(unit: lib.engine.Unit) -> bool:
        """Whether a ghoul can grab unit: a character still alive at 0 HP, or paralyzed."""
        alive = unit.pc and not unit.dead and not unit.gone
        return alive and (unit.hp <= 0 or "paralyzed" in unit.fx)

    def prey_for(self, me: lib.engine.Unit) -> lib.engine.Unit | None:
        """The nearest helpless character no ghoul holds yet, if the painting's shove is on and me
        can get beside them this turn."""
        if not self.tactics["painting"]["shove"]:
            return None
        held = {id(unit) for unit in self.holds.values()}
        reach = me.data.get("speed_sq", 6) + 1
        prey = [
            unit
            for unit in self.units
            if self.helpless(unit) and id(unit) not in held and self.dist(me, unit) <= reach
        ]
        return min(prey, key=lambda unit: self.dist(me, unit), default=None)

    def ghoul_target(self, me: lib.engine.Unit) -> lib.engine.Unit | None:
        """Who a ghoul claws: with avoid_elves, anyone but an elf while anyone else stands; then its
        goes_for character, if any; else as every monster picks (engine.pick_target)."""
        foes = self.targets_of(me)
        if self.tactics["avoid_elves"]:
            foes = [foe for foe in foes if not foe.data.get("elf")] or foes
        chosen = lib.engine.goes_for(self, me)
        if chosen in foes:
            return chosen
        if me.data.get("goes_for") == "casters":
            casters = [foe for foe in foes if foe.data.get("class") in lib.engine.CASTER_CLASSES]
            foes = casters or foes
        close = [foe for foe in foes if self.within(me, foe, self.reach(me))]
        if me.target in close:
            return me.target
        if close:
            return min(close, key=lambda foe: (foe.ac, foe.hp))
        return min(foes, key=lambda foe: (self.dist(me, foe), foe.hp), default=None)

    def contest(self, attacker: lib.engine.Unit, defender: lib.engine.Unit) -> bool:
        """A contested check: attacker's Str (a ghoul has no Athletics) against defender's
        Athletics, or their Acrobatics if better; the attacker wins only by rolling higher."""
        mine = self.d20() + attacker.saves.get("str", 0)
        skill: int = max(defender.data.get("athletics", 0), defender.data.get("acrobatics", 0))
        return mine > self.d20() + skill

    def shoves_through(self, me: lib.engine.Unit, held: lib.engine.Unit) -> bool:
        """Whether me's shove gets held through the painting: no roll while they're helpless; else
        a contest of me's Str against their Athletics or Acrobatics*."""
        if self.helpless(held) or self.contest(me, held):
            return True
        self.log(f"   {held.name} braces against {me.name}'s shove")
        return False

    def escape(self, actor: lib.engine.Unit) -> bool:
        """If actor is held, up and not paralyzed, they spend their turn trying to break free: their
        Athletics (or Str) against the ghoul's Str (Joseph, Dec 25), winning ties*. True if they
        tried."""
        holder = next((key for key, unit in self.holds.items() if unit is actor), None)
        if holder is None or not actor.up or "paralyzed" in actor.fx:
            return False
        ghoul = next(unit for unit in self.units if id(unit) == holder)
        if self.d20() + actor.data.get("athletics", actor.saves.get("str", 0)) >= (
            self.d20() + ghoul.saves.get("str", 0)
        ):
            del self.holds[holder]
            self.log(f"   {actor.name} breaks free of {ghoul.name}")
        else:
            self.log(f"   {actor.name} struggles in {ghoul.name}'s grip")
        actor.turns += 1
        return True

    def drag(self, me: lib.engine.Unit, held: lib.engine.Unit) -> None:
        """me drags held toward the painting at half speed, held following into each square me
        leaves, and shoves them through as its action once it stands in front of it (the
        fireplace's square: the painting hangs over it, Joseph, Dec 25)."""
        painting = tuple(self.tactics["painting"]["at"])
        me.move //= 2
        prev = self.grid.paths(me.pos, self.walls(me))
        if me.pos != painting and painting in prev:
            for square in self.grid.route(prev, painting)[1:]:
                before = me.pos
                self.walk(me, [before, square])
                if me.pos == before:
                    break
                held.pos = before
        if me.up and me.pos == painting and self.shoves_through(me, held):
            del self.holds[id(me)]
            held.dead = True
            held.data = dict(held.data, in_painting=True)
            self.in_painting += 1
            self.log(f"   {me.name} shoves {held.name} through the painting")

    def attack(
        self,
        attacker: lib.engine.Unit,
        target: lib.engine.Unit,
        weapon: lib.engine.Weapon,
        adv: int = 0,
        extra: str | None = None,
    ) -> bool:
        if "poisoned" in attacker.fx:
            adv -= 1  # poisoned: disadvantage on attack rolls
        if "paralyzed" in target.fx:
            adv += 1  # attacks on a paralyzed creature have advantage
        hit = super().attack(attacker, target, weapon, adv, extra)
        if hit and target.up and "paralyzed" in target.fx and weapon.get("melee"):
            if self.dist(attacker, target) <= 1:  # and a hit from within 5 ft is a critical
                lib.haunts.critical_extra(self, attacker, target, weapon, "paralyzed")
        if hit and attacker.data.get("ghoul") and target.up:
            self.claw_effect(attacker, target)
        return hit

    def save(self, target: lib.engine.Unit, ab: str, dc: int, adv: int = 0) -> bool:
        """A paralyzed creature fails Str and Dex saves."""
        if "paralyzed" in target.fx and ab in ("str", "dex"):
            return False
        return super().save(target, ab, dc, adv)

    def claw_effect(self, ghoul: lib.engine.Unit, target: lib.engine.Unit) -> None:
        """A ghoul's hit: target saves (Wis against fear, else Con) or gets its effect."""
        effect, dc = ghoul.data["claw_effect"], ghoul.data["claw_dc"]
        if effect == "paralyzed" and target.data.get("elf"):
            return  # elves are immune to a ghoul's paralysis
        if effect in target.fx or self.save(target, "wis" if effect == "frightened" else "con", dc):
            return
        target.fx.add(effect)
        if effect == "frightened":
            target.data = dict(target.data, fear_dc=dc)  # haunts gives the save each turn
        else:
            target.data = dict(target.data, claw_dc=dc)
        self.log(f"   {target.name} is {effect}")

    def turn(self, actor: lib.engine.Unit) -> None:
        if "paralyzed" in actor.fx:
            self.log(f"  {actor.name} is paralyzed")
            actor.turns += 1
            actor.reacted = True
        elif not self.escape(actor):
            super().turn(actor)
        for effect in ("poisoned", "paralyzed"):  # the save at the end of each of its turns
            if effect in actor.fx and actor.up and self.save(actor, "con", actor.data["claw_dc"]):
                actor.fx.discard(effect)
                self.log(f"  {actor.name} is no longer {effect}")

    def come_in(self, ghoul: lib.engine.Unit, after: lib.engine.Unit) -> None:
        """A reserve ghoul comes in on its square (or the nearest open one) and acts right after
        `after`."""
        self.reserves.remove(ghoul)
        ghoul.pos = lib.grid.nearest_open(self.grid, ghoul.data["enters_at"], self.taken(ghoul))
        self.log(f"   {ghoul.name} comes in")
        self.join(ghoul, after)

    def lair(self) -> None:
        """A ghoul that wakes on a later round comes in at the start of that round, acting last."""
        for ghoul in list(self.reserves):
            if 1 < ghoul.data["wakes"] <= self.round:
                self.come_in(ghoul, self.order[-1])
        super().lair()

    def check(self) -> None:
        for holder, held in list(self.holds.items()):  # a ghoul that drops lets go
            ghoul = next(unit for unit in self.units if id(unit) == holder)
            if not ghoul.up:
                del self.holds[holder]
                self.log(f"   {held.name} is free of {ghoul.name}")
        super().check()
        if self.result == "loss" or not self.reserves:
            return
        waiting = [unit for unit in self.reserves if unit.data["wakes"] == 1]  # by next_group
        ghouls = [unit for unit in self.units if unit.data.get("ghoul")]
        down = [unit for unit in ghouls if not unit.up and id(unit) not in self.replaced]
        if not waiting:
            arrivals = []
        elif self.tactics["next_group"] == ONE_FOR_ONE:
            arrivals = down
        elif any(unit.up for unit in ghouls):
            arrivals = []
        else:  # the whole next group, each after one that dropped (or after the last to drop)
            group = waiting[0].data["group"]
            size = sum(1 for unit in waiting if unit.data["group"] == group)
            arrivals = (down * size)[:size]
        for dropped in arrivals:
            waiting = [unit for unit in self.reserves if unit.data["wakes"] == 1]
            if waiting:
                self.replaced.add(id(dropped))
                self.come_in(waiting[0], dropped)
        if self.result == "win" and (
            self.reserves or any(unit.up for unit in self.units if unit.side == "foes")
        ):
            self.result = None


def setup(
    changes: lib.settings.JsonObject | None = None,
) -> tuple[lib.settings.JsonObject, lib.settings.JsonObject]:
    """The fight's settings with changes (a plain dict) on top, checked, and the tactics the fight
    plays by."""
    cfg = lib.settings.fight(FIGHT, changes).as_dict()
    return cfg, {key: cfg[key] for key in ("next_group", "avoid_elves", "painting")}


def batch(
    party_names: list[str],
    level: int,
    over: lib.settings.JsonObject | None = None,
    runs: int = 2000,
    seed: int = 1,
) -> lib.settings.JsonObject:
    """Counts over runs fights. party_names: the characters (party/), in marching order, at
    level."""
    return lib.engine.party_batch(setup, units, GhoulFight, party_names, level, over, runs, seed)


def one_fight(
    pcs: list[lib.engine.Unit], over: lib.settings.JsonObject | None = None, seed: int = 1
) -> lib.settings.JsonObject:
    """One fight with its log. pcs: the party's units, in marching order (engine.party_units(level,
    names), or test characters)."""
    cfg, tactics = setup(over)
    fight = GhoulFight(*units(cfg, pcs), tactics, seed=seed, log=True).run()
    return {
        "result": fight.result,
        "rounds": fight.round,
        "log": ["In the Family Room"] + fight.lines,
    }


def main() -> None:
    """The command line (see the top of this file)."""
    lib.command_line.run_with_party(one_fight, batch)


if __name__ == "__main__":
    main()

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
    """A ghoul: goes for its goes_for character if it has one, else as every monster picks
    (engine.pick_target); walks up and claws."""
    me.target = lib.engine.goes_for(fight, me) or lib.engine.pick_target(fight, me)
    if me.target and fight.approach(me, me.target, fight.reach(me)):
        fight.attack(me, me.target, me.data["weapon"])


def ghoul_unit(entry: lib.settings.JsonObject) -> lib.engine.Unit:
    """A ghoul from a fight's monster entry: its own settings with this fight's changes, its claws'
    effect and DC, and its goes_for. Raises ValueError for a monster that isn't a ghoul, and
    SettingError for a wakes other than 1 (newcomers come in by the fight's next_group)."""
    settings, kinds = lib.settings.monster_of(entry["monster"])
    if GHOUL not in kinds:
        raise ValueError(f"the ghouls fight has no brain for {settings.name!r} ({kinds[0]})")
    if entry["wakes"] != 1:
        raise lib.settings.SettingError(
            "wakes", entry["wakes"], "should be 1: later ghouls come in by next_group"
        )
    unit = lib.engine.monster(settings.as_dict(), brain=ghoul_brain)
    unit.data.update(
        ghoul=True,
        claw_effect=settings.claw_effect,
        claw_dc=settings.claw_dc,
        goes_for=entry["goes_for"],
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
            if group_index == 0:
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
        hit = super().attack(attacker, target, weapon, adv, extra)
        if hit and attacker.data.get("ghoul") and target.up:
            self.claw_effect(attacker, target)
        return hit

    def claw_effect(self, ghoul: lib.engine.Unit, target: lib.engine.Unit) -> None:
        """A ghoul's hit: target saves (Con against poison, Wis against fear) or gets its effect."""
        effect, dc = ghoul.data["claw_effect"], ghoul.data["claw_dc"]
        if effect in target.fx or self.save(target, "con" if effect == "poisoned" else "wis", dc):
            return
        target.fx.add(effect)
        if effect == "poisoned":
            target.data = dict(target.data, poison_dc=dc)
        else:
            target.data = dict(target.data, fear_dc=dc)  # haunts gives the save each turn
        self.log(f"   {target.name} is {effect}")

    def turn(self, actor: lib.engine.Unit) -> None:
        super().turn(actor)
        if (
            "poisoned" in actor.fx
            and actor.up
            and self.save(actor, "con", actor.data["poison_dc"])
        ):
            actor.fx.discard("poisoned")
            self.log(f"  {actor.name} shakes off the poison")

    def come_in(self, after: lib.engine.Unit) -> None:
        """The next reserve ghoul comes in on its square (or the nearest open one) and acts right
        after `after`."""
        ghoul = self.reserves.pop(0)
        ghoul.pos = lib.grid.nearest_open(self.grid, ghoul.data["enters_at"], self.taken(ghoul))
        self.log(f"   {ghoul.name} comes in")
        self.join(ghoul, after)

    def check(self) -> None:
        super().check()
        if self.result == "loss" or not self.reserves:
            return
        ghouls = [unit for unit in self.units if unit.data.get("ghoul")]
        down = [unit for unit in ghouls if not unit.up and id(unit) not in self.replaced]
        if self.tactics["next_group"] == ONE_FOR_ONE:
            arrivals = down
        elif any(unit.up for unit in ghouls):
            arrivals = []
        else:  # the whole next group, each after one that dropped (or after the last to drop)
            group = self.reserves[0].data["group"]
            size = sum(1 for unit in self.reserves if unit.data["group"] == group)
            arrivals = (down * size)[:size]
        for ghoul in arrivals:
            if self.reserves:
                self.replaced.add(id(ghoul))
                self.come_in(ghoul)
        if self.result == "win" and any(unit.up for unit in self.units if unit.side == "foes"):
            self.result = None


def setup(
    changes: lib.settings.JsonObject | None = None,
) -> tuple[lib.settings.JsonObject, lib.settings.JsonObject]:
    """The fight's settings with changes (a plain dict) on top, checked, and the tactics the fight
    plays by."""
    cfg = lib.settings.fight(FIGHT, changes).as_dict()
    return cfg, {"next_group": cfg["next_group"]}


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

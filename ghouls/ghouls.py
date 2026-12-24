"""Four ghouls, two at a time, in the Family Room (Room 22, third floor) vs the level-2 party
(Joseph, 2026-12-22: "4 modified ghouls (cause poisoned on scratch rather than paralyzed), two at a
time"). Runs on ../lib/engine.py through ../lib/haunts.py. Stat block:
../lib/monsters/ghoul_poison.json.
python3 -m ghouls.ghouls --log --seed 7          one fight, blow by blow
python3 -m ghouls.ghouls --fights 2000           counts over many fights
python3 -m ghouls.ghouls '{"waves": "trickle"}'  a fresh ghoul comes in each time one drops,
                                                 instead of a pair at a time
python3 -m ghouls.ghouls '{"effect": "frightened"}'  their claws frighten instead of poisoning
                                                 (never paralysis: Joseph)
"""

import collections.abc
import dataclasses
import random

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
    "count": 4,
    "at_once": 2,
    # "pairs": the next two come in once both are down; "trickle": one comes in as each
    # drops
    "waves": "pairs",
    "poison_dc": 10,  # the ghoul's paralysis DC, kept for its claws' effect (a guess)
    # Joseph, 2026-12-22: never paralysis. "poisoned" (default) or "frightened"
    "effect": "poisoned",
    # the party comes in from the third-floor hall door (8, 6); the ghouls start, and the rest come
    # in, at the far east end* (where they come from isn't written down)
    "party_at": [[8, 6], [9, 6], [8, 5], [9, 5], [7, 5]],
    "ghouls_at": [[11, 5], [11, 6], [10, 4], [10, 6]],
}


class GhoulFight(lib.haunts.HauntFight):
    """The ghouls' fight: a ghoul's hit can leave its target poisoned or frightened (the effect
    tactic), and reserve ghouls come in as others drop, one for one or a wave at a time."""
    # Accepted until Joseph's refactor (PR #14): the fight takes its fighters, room and settings one
    # by one
    # pylint: disable-next=too-many-arguments,too-many-positional-arguments
    def __init__(
        self,
        fighters: list[lib.engine.Unit],
        room: lib.grid.Grid,
        tactics: lib.settings.JsonObject | None = None,
        seed: int = 1,
        log: bool = False,
        rng: random.Random | None = None,
        reserves: collections.abc.Iterable[lib.engine.Unit] = (),
    ) -> None:
        super().__init__(fighters, room, tactics, seed, log, rng)
        self.reserves = list(reserves)
        self.replaced: set[lib.engine.Unit] = set()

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
        fx = self.tactics["effect"]
        if (
            hit
            and attacker.data.get("ghoul")
            and target.up
            and fx not in target.fx
            and not self.save(
                target, "con" if fx == "poisoned" else "wis", self.tactics["poison_dc"]
            )
        ):
            # frightened: haunts gives the save each turn
            target.fx.add(fx)
            target.data = dict(target.data, fear_dc=self.tactics["poison_dc"])
            self.log(f"   {target.name} is {fx}")
        return hit

    def turn(self, actor: lib.engine.Unit) -> None:
        super().turn(actor)
        if (
            "poisoned" in actor.fx
            and actor.up
            and self.save(actor, "con", self.tactics["poison_dc"])
        ):
            actor.fx.discard("poisoned")
            self.log(f"  {actor.name} shakes off the poison")

    def spawn(self, after: lib.engine.Unit) -> None:
        ghoul = self.reserves.pop(0)
        free = [cell for cell in self.tactics["entry"] if cell not in self.taken(ghoul)]
        cells = free or sorted(self.grid.cells - self.taken(ghoul), key=lambda cell: -cell[0])
        ghoul.pos = tuple(cells[0])
        self.log(f"   {ghoul.name} comes in")
        self.join(ghoul, after)

    def check(self) -> None:
        super().check()
        if self.result == "loss" or not self.reserves:
            return
        down = [
            unit
            for unit in self.units
            if unit.data.get("ghoul") and not unit.up and unit not in self.replaced
        ]
        if self.tactics["waves"] == "trickle":
            for ghoul in down:
                if self.reserves:
                    self.replaced.add(ghoul)
                    self.spawn(ghoul)
        elif not any(unit.up for unit in self.units if unit.data.get("ghoul")):
            for ghoul in down[: self.tactics["at_once"]]:
                if self.reserves:
                    self.replaced.add(ghoul)
                    self.spawn(ghoul)
        if self.result == "win" and any(unit.up for unit in self.units if unit.side == "foes"):
            self.result = None


def units(
    cfg: lib.settings.JsonObject,
) -> tuple[list[lib.engine.Unit], lib.grid.Grid, list[lib.engine.Unit]]:
    """The fight's combatants, room and reserves, from its settings (cfg): the party, the first
    ghouls in the Family Room, and the rest waiting to come in."""
    pcs = lib.engine.party_units(cfg["level"], cfg["party"])
    gs = []
    for index in range(cfg["count"]):
        ghoul = lib.engine.monster(
            "ghoul_poison", brain=lib.engine.brute, name=f"Ghoul {index + 1}"
        )
        ghoul.data["ghoul"] = True
        gs.append(ghoul)
    for unit, at in zip(pcs, cfg["party_at"]):
        unit.pos = tuple(at)
    for unit, at in zip(gs[: cfg["at_once"]], cfg["ghouls_at"]):
        unit.pos = tuple(at)
    return pcs + gs[:cfg["at_once"]], lib.grid.Grid(lib.house.room("22")), gs[cfg["at_once"]:]


def setup(
    over: lib.settings.JsonObject | None = None,
) -> tuple[lib.settings.JsonObject, lib.settings.JsonObject]:
    cfg = {**SCENE, **(over or {})}
    return cfg, {
        **cfg.get("tactics", {}),
        "waves": cfg["waves"],
        "at_once": cfg["at_once"],
        "poison_dc": cfg["poison_dc"],
        "effect": cfg["effect"],
        "entry": [tuple(cell) for cell in cfg["ghouls_at"]],
    }


# engine.batch makes units() -> (units, grid); the reserves ride along on the Fight class
@dataclasses.dataclass(eq=False)
class _Batch:
    cfg: lib.settings.JsonObject
    res: collections.abc.Sequence[lib.engine.Unit] = ()  # the reserves units() made last

    def __call__(self) -> tuple[list[lib.engine.Unit], lib.grid.Grid]:
        us, room, res = units(self.cfg)
        self.res = res
        return us, room


def batch(
    over: lib.settings.JsonObject | None = None, runs: int = 2000, seed: int = 1
) -> lib.settings.JsonObject:
    """Counts over runs fights, with the settings changed by over; each fight gets the batch's
    reserves."""
    cfg, tactics = setup(over)
    mk = _Batch(cfg)

    def fight(
        us: list[lib.engine.Unit],
        room: lib.grid.Grid,
        tac: lib.settings.JsonObject | None,
        rng: random.Random | None = None,
    ) -> GhoulFight:
        return GhoulFight(us, room, tac, rng=rng, reserves=mk.res)
    return lib.engine.batch(mk, tactics, runs, seed, fight=fight)


def one_fight(
    over: lib.settings.JsonObject | None = None, seed: int = 1
) -> lib.settings.JsonObject:
    cfg, tactics = setup(over)
    us, room, res = units(cfg)
    fight = GhoulFight(us, room, tactics, seed=seed, log=True, reserves=res).run()
    return {
        "result": fight.result,
        "rounds": fight.round,
        "log": ["In the Family Room"] + fight.lines,
    }


def main() -> None:
    """The command line (see the top of this file)."""
    lib.command_line.run(one_fight, batch)


if __name__ == "__main__":
    main()

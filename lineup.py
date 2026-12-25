"""Run Echo House fights in any order, back to back or with rests between, and carry the party's
state through.
    python3 lineup.py "gallery, gremlins, short rest, ghouls" [--runs 2000] [--level 2] [--log
    --seed 7]
Names between commas, in the order they happen. Two fights with nothing between them run back to
back.
Fights:  gallery, gremlins, gremlins stronger, ghouls, scullery, spirits, iago, banshee stairs,
         breakfast (Mara's echo, Room 15), tower (Mara's body, Room 26), golem (the first smash;
         level 2, last only), peryton foyer (it flees at half HP, a win), peryton tower (the tower
         shaft, Room 5a, the peryton at full HP)
Rests (Estate Metaphysics, Rest and safe places):
  short rest   about an hour: each character spends Hit Dice while they're hurt; Thun's ki comes
               back
  long rest    8 hours in the house: slots, ki, Lay on Hands, Bardic Inspiration, sorcery points,
               Hit Dice and drained maximum HP come back, but no hit points
  parlor       24 hours in the Parlor (a Safe Place): a long rest and full hit points
Between fights (my choice, marked * in the report): the dead stay dead; anyone at 0 HP is stable,
and Blaze gives them 1 point of Lay on Hands while he has points, so they can fight; anyone still at
0 sits out the next fight. Potions (one each to start) don't come back. A run stops at the first
fight the party loses. A fight's own settings can follow its name in braces, e.g. "ghouls {"effect":
"frightened"}"."""

import collections.abc
import dataclasses
import json
import os
import random
import re
import sys
import types
import typing
import pathlib

import banshee.api
import banshee.banshee
import gallery.api
import gallery.gallery
import ghouls.api
import ghouls.ghouls
import golem.golem_sim.fight
import gremlins.api
import gremlins.gremlins
import iago.api
import iago.iago
import lib.engine
import lib.grid
import lib.haunts
import lib.settings
import mara.api
import mara.armor
import mara.mara
import party.build_parties
import party.load
import peryton.peryton
import scullery.api
import scullery.scullery
import spirits.api
import spirits.spirits

HERE = os.path.dirname(os.path.abspath(__file__))

RESTS = ("short rest", "long rest", "parlor")

# one step of a lineup: ("fight" or "rest", its name, the fight's own settings)
type Step = tuple[str, str, lib.settings.JsonObject]
# one fight's counts across a lineup's runs (new_totals)
type Totals = dict[str, int]


@dataclasses.dataclass(frozen=True)
class LineupFight:
    """One fight lineup.py can run.

    module: the fight's sim (its setup and units), or None for the golem, which runs on its own
        engine (run_golem).
    settings: the fight's own settings, under any given in a lineup.
    title: what the report and the log call it.
    fight_class: the class it runs on, for a fight on lib/engine.py; None for the peryton and the
        golem.
    api: its folder's api.py, whose simulate runs this fight; None where it runs another (the
        tower: mara/api.py runs the breakfast fight) or the fight is on its own engine.
    """

    module: types.ModuleType | None
    settings: lib.settings.JsonObject
    title: str
    fight_class: type[lib.engine.Fight] | None
    api: types.ModuleType | None

    @property
    def own_engine(self) -> bool:
        """Whether it runs on its own engine (the peryton and the golem), not lib/engine.py."""
        return self.fight_class is None


FIGHTS: dict[str, LineupFight] = {
    "gallery": LineupFight(
        gallery.gallery,
        {},
        "Gallery: the warden and 3 death's heads, G'Norma at the harp, party surprised",
        gallery.gallery.GalleryFight,
        gallery.api,
    ),
    "gremlins": LineupFight(
        gremlins.gremlins,
        {"returns": 0},
        "Wine Cellar: 3 gremlins",
        gremlins.gremlins.CellarFight,
        gremlins.api,
    ),
    "gremlins stronger": LineupFight(
        gremlins.gremlins,
        {"returns": 1},
        "Wine Cellar: 3 gremlins, back stronger once",
        gremlins.gremlins.CellarFight,
        gremlins.api,
    ),
    "ghouls": LineupFight(
        ghouls.ghouls,
        {},
        "Family Room: 4 ghouls, two at a time",
        ghouls.ghouls.GhoulFight,
        ghouls.api,
    ),
    "scullery": LineupFight(
        scullery.scullery,
        {},
        "Kitchen: Mother Scullery",
        scullery.scullery.KitchenFight,
        scullery.api,
    ),
    "spirits": LineupFight(
        spirits.spirits,
        {},
        (
            "Children's Bedroom: 2 hidden carrionettes and 2 hidden scarecrows (75% HP), one pair"
            " at each end, party surprised"
        ),
        spirits.spirits.BedroomFight,
        spirits.api,
    ),
    "iago": LineupFight(iago.iago, {}, "The grounds: Iago", lib.haunts.HauntFight, iago.api),
    "banshee stairs": LineupFight(
        banshee.banshee,
        {},  # the tuned stairs fight (Dec 22) is banshee.SCENE's defaults
        (
            "Face-stairs: the banshee (Dec 22 version; G'Norma's belladonna drops her once someone"
            " drops)"
        ),
        banshee.banshee.Hooked,
        banshee.api,
    ),
    "breakfast": LineupFight(
        mara.mara,
        {},
        "Master's Library: Mara's echo and her guards",
        lib.engine.Fight,
        mara.api,
    ),
    "tower": LineupFight(mara.armor, {}, "Tower Chamber: Mara's body", mara.armor.TowerFight, None),
    "golem": LineupFight(None, {}, "Amethyst Cavity: the golem's first smash", None, None),
    # the brass peryton, on its own engine (peryton/): Joseph, Dec 23: a Foyer fight and a tower
    # fight, none in the Gallery
    "peryton foyer": LineupFight(
        peryton.peryton,
        {"tower": False},
        "Foyer: the brass peryton (it flees at half HP)",
        None,
        None,
    ),
    "peryton tower": LineupFight(
        peryton.peryton,
        {"start": "tower"},
        "Tower shaft: the brass peryton at full HP",
        None,
        None,
    ),
}
# not on lib/engine.py
OWN_ENGINE = {name for name, entry in FIGHTS.items() if entry.own_engine}


def parse(text: str) -> list[Step]:
    """The steps in a lineup's text: each fight or rest by name, in order, with any settings given
    in braces. An unknown name stops with a list of the names."""
    steps: list[Step] = []
    for part in re.split(r",(?![^{]*})", text):
        part = part.strip()
        if not part: continue  # noqa: E701  # pylint: disable=multiple-statements
        match = re.match(r"([^{]+?)\s*(\{.*\})?$", part)
        assert match is not None, f"a step needs a name before its settings: {part!r}"
        name, over = (
            match.group(1).strip().lower(),
            json.loads(match.group(2)) if match.group(2) else {},
        )
        if name in RESTS:
            steps.append(("rest", name, {}))
        elif name in FIGHTS:
            steps.append(("fight", name, over))
        else:
            raise SystemExit(
                f"Unknown fight or rest: {name!r}. Fights: {', '.join(FIGHTS)}. Rests:"
                f" {', '.join(RESTS)}."
            )
    return steps


class PcState(typing.TypedDict):
    """One character between fights: hit points now, at most (top) and for now (max, which a
    drain lowers), resources now and at the start, whether they're dead, and Hit Dice left."""
    hp: int
    top: int
    max: int
    res: dict[str, int]
    start: dict[str, int]
    dead: bool
    hd: int


class Snapshot(typing.TypedDict):
    """One character's hit points, resources and death going into a fight."""
    hp: int
    res: dict[str, int]
    dead: bool


@dataclasses.dataclass(eq=False)
class PerytonCharacter:
    """A character after a peryton fight, as Party.take reads it."""
    name: str
    pc: bool
    hp: int
    max: int
    dead: bool
    data: lib.settings.JsonObject
    res: dict[str, int]


@dataclasses.dataclass(eq=False)
class Party:
    """The party between fights."""
    level: int
    dice: dict[str, tuple[int, int]] = dataclasses.field(init=False)
    pcs: dict[str, PcState] = dataclasses.field(init=False)

    def __post_init__(self) -> None:
        self.dice = party.load.hit_dice()
        self.pcs = {
            unit.name: {
                "hp": unit.hp,
                "top": unit.max,
                "max": unit.max,
                "res": dict(unit.res),
                "start": dict(unit.res),
                "dead": False,
                "hd": self.level,
            }
            for unit in lib.engine.party_units(self.level, party.load.PARTY)
        }

    def ready(self) -> list[str]:
        return [
            name
            for name in party.load.PARTY
            if not self.pcs[name]["dead"] and self.pcs[name]["hp"] > 0
        ]

    def patch(self, units: collections.abc.Iterable[lib.engine.Unit]) -> None:
        for unit in units:
            if unit.pc and unit.name in self.pcs:
                pc = self.pcs[unit.name]
                unit.hp, unit.max = pc["hp"], pc["max"]
                unit.res.update(pc["res"])
                unit.start = dict(unit.res)

    def take(self, units: collections.abc.Iterable[lib.engine.Unit | PerytonCharacter]) -> None:
        for unit in units:
            if unit.name in self.pcs and (unit.pc or unit.data.get("swapped")):
                pc = self.pcs[unit.name]
                pc["dead"] = pc["dead"] or unit.dead
                pc["hp"] = max(0, unit.hp)
                pc["max"] = unit.max
                pc["res"] = {key: unit.res[key] for key in pc["res"]}

    def patch_up(self) -> None:
        """*Between fights: Lay on Hands brings the fallen to 1 while Blaze is up with points."""
        blaze = self.pcs["Blaze"]
        for name in party.load.PARTY:
            pc = self.pcs[name]
            if (
                not pc["dead"]
                and pc["hp"] == 0
                and blaze["res"]["loh"]
                and not blaze["dead"]
                and blaze["hp"] > 0
            ):
                blaze["res"]["loh"] -= 1
                pc["hp"] = 1

    def rest(self, kind: str, rng: random.Random) -> None:
        """A short rest, long rest or parlor rest for everyone alive (see the top of this file)."""
        for name in party.load.PARTY:
            pc = self.pcs[name]
            if pc["dead"]: continue  # noqa: E701  # pylint: disable=multiple-statements
            if kind == "short rest":
                die, con = self.dice[name]
                while pc["hd"] and pc["hp"] < pc["max"] - die // 2:
                    pc["hd"] -= 1
                    pc["hp"] = min(pc["max"], pc["hp"] + max(1, rng.randint(1, die) + con))
                pc["res"]["ki"] = pc["start"]["ki"]
            else:
                potions = pc["res"]["potion"]
                pc["res"] = dict(pc["start"])
                pc["res"]["potion"] = potions
                pc["hd"] = self.level
                pc["max"] = pc["top"]
                if kind == "parlor":
                    pc["hp"] = pc["max"]


def make_fight(
    name: str,
    over: lib.settings.JsonObject,
    party_state: Party,
    rng: random.Random,
    log: bool = False,
) -> "lib.engine.Fight | PerytonFight":
    """One fight set up with what the party has, not yet run (not the golem, which runs on its own
    engine)."""
    entry = FIGHTS[name]
    module, base = entry.module, entry.settings
    assert module is not None, "the golem runs on its own engine"
    if entry.fight_class is None:
        return PerytonFight(module, {**base, **over}, party_state, rng, log)
    tactics, units, grid, reserves = set_up_fight(name, module, base, over, party_state)
    party_state.patch(units)
    if name == "ghouls":
        assert reserves is not None, "the ghouls come with reserves"
        return typing.cast(
            lib.engine.Fight,
            ghouls.ghouls.GhoulFight(units, grid, tactics, rng=rng, reserves=reserves, log=log),
        )
    return entry.fight_class(units, grid, tactics, rng=rng, log=log)


def set_up_fight(
    name: str,
    module: types.ModuleType,
    base: lib.settings.JsonObject,
    over: lib.settings.JsonObject,
    party_state: Party,
) -> tuple[lib.engine.Tactics, list[lib.engine.Unit], lib.grid.Grid, list[lib.engine.Unit] | None]:
    """The fight module's tactics and units for the characters ready to fight: (tactics, units,
    grid, reserves); reserves is None but for the ghouls."""
    who = party_state.ready()
    # a fight on the settings: the party is given when it's run, not in its settings
    if getattr(module, "FIGHT", None):
        cfg, tactics = module.setup({**base, **over})
        made = module.units(cfg, lib.engine.party_units(party_state.level, who))
    else:
        cfg, tactics = module.setup(
            {
                **base,
                "party": who,
                "level": party_state.level,
                **(
                    {
                        "file": [
                            pc_name
                            for pc_name in module.SCENE.get("file", party.load.PARTY)
                            if pc_name in who
                        ]
                    }
                    if "file" in getattr(module, "SCENE", {})
                    else {}
                ),
                **over,
            }
        )
        made = module.units(cfg)
    if name == "ghouls":
        units, grid, reserves = made
    else:
        units, grid = made
        reserves = None
    return tactics, units, grid, reserves


def run_fight(
    name: str,
    over: lib.settings.JsonObject,
    party_state: Party,
    rng: random.Random,
    log: bool = False,
) -> "tuple[str | None, lib.engine.Fight | PerytonFight | None, dict[str, int]]":
    """One fight with what the party has; returns (result, the fight or None, extra counts)."""
    if not party_state.ready():
        return "loss", None, {}
    if name == "golem":
        return run_golem(party_state, rng)
    fight = make_fight(name, over, party_state, rng, log).run()
    party_state.take(fight.units)
    extra = {"swaps": getattr(fight, "swaps", 0)}
    return fight.result, fight, extra


# Accepted until Joseph's refactor (PR #14): a record of one peryton fight's result
# pylint: disable-next=too-few-public-methods,too-many-instance-attributes
class PerytonFight:
    """A peryton fight (peryton/peryton.py, its own engine) in the shape run_fight needs: run(),
    result, round, lines, and units for Party.take. Its characters start with what the party has, so
    a lineup's HP and slots carry over (for a fresh party that means Nokka has her slots; peryton.py
    on its own spends them on Detect Magic first).
    """

    def __init__(
        self,
        module: types.ModuleType,
        tactics: lib.settings.JsonObject,
        party_state: Party,
        rng: random.Random,
        log: bool = False,
    ) -> None:
        self.module, self.rng, self.party = module, rng, party_state
        # set by run()
        self.result: str | None = None
        self.round = 0
        self.lines: list[str] = []
        self.units: list[PerytonCharacter] = []
        self.fight = module.Fight({"tactics": {**tactics, "party": party_state.ready()}}, log=log)
        for character in self.fight.pcs:
            pc = party_state.pcs[character.name]
            character.hp, character.max = pc["hp"], pc["max"]
            character.res.update({key: pc["res"][key] for key in character.res})
            character.start = dict(character.res)

    def run(self) -> typing.Self:
        """Runs the peryton fight on the lineup's dice and gathers its result, rounds, log and the
        characters' state for Party.take; returns itself."""
        token = self.module.RNG.set(self.rng)
        try:
            self.fight.run()
        finally:
            self.module.RNG.reset(token)
        self.result = {"escaped": "fled"}.get(self.fight.result, self.fight.result)
        self.round, self.lines = self.fight.round, self.fight.lines
        self.units = [
            PerytonCharacter(
                name=character.name,
                pc=True,
                hp=character.hp,
                max=character.max,
                dead=character.dead,
                data={},
                res={**self.party.pcs[character.name]["res"], **character.res},
            )
            for character in self.fight.pcs
        ]
        return self


def run_golem(party_state: Party, rng: random.Random) -> tuple[str, None, dict[str, int]]:
    """The golem's first smash on its own engine (golem/), started with what the party has (level 2
    only)."""
    if party_state.level != 2:
        raise SystemExit("The golem sim only has the level-2 party.")
    scen = json.loads(
        pathlib.Path(HERE, "golem", "scenarios", "first_smash_thun_duck9.json").read_text(
            encoding="utf-8"
        )
    )
    who = party_state.ready()
    start = {
        name: {
            "hp": party_state.pcs[name]["hp"],
            "slots": {"1": party_state.pcs[name]["res"]["slots"]},
            "lay_on_hands": party_state.pcs[name]["res"]["loh"],
            "potions": party_state.pcs[name]["res"]["potion"],
            "sorcery_points": party_state.pcs[name]["res"]["sp"],
            "bardic_inspiration": party_state.pcs[name]["res"]["bi"],
            "ki": party_state.pcs[name]["res"]["ki"],
        }
        for name in who
    }
    result = golem.golem_sim.fight.campaign(
        party.build_parties.party(2, {}),
        {**scen, "party": [member for member in scen["party"] if member in start], "start": start},
        rng.randint(0, 10**9),
    )[0]
    for name in result.get("dead", []):
        party_state.pcs[name]["dead"] = True
    outcome: str = result["outcome"]
    out = {"wipe": "loss"}.get(outcome, outcome)  # win, retreat, timeout
    return out, None, {}


def runs(
    text: str, count: int = 2000, level: int = 2, seed: int = 1
) -> tuple[list[Step], dict[int, Totals], int]:
    """Runs the lineup in text count times on fresh parties: the steps, each fight's counts across
    the runs, and how many runs got through it all."""
    steps = parse(text)
    rng = random.Random(seed)
    fights = [(index, step) for index, step in enumerate(steps) if step[0] == "fight"]
    tally = {index: new_totals() for index, _ in fights}
    finished = 0
    for _ in range(count):
        finished += run_once(steps, tally, Party(level), rng)
    return steps, tally, finished


def new_totals() -> Totals:
    """One fight's counts across the runs, all at 0."""
    return {
        "reached": 0,
        "win": 0,
        "fled": 0,
        "loss": 0,
        "retreat": 0,
        "timeout": 0,
        "other": 0,
        "deaths": 0,
        "rounds": 0,
        "wins_r": 0,
        "hp": 0,
        "slots": 0,
        "loh": 0,
        "potions": 0,
        "swaps": 0,
        "sat_out": 0,
    }


def run_once(
    steps: list[Step], tally: dict[int, Totals], party_state: Party, rng: random.Random
) -> bool:
    """One run of the lineup's steps with a fresh party, counted in tally; True if the party got
    through it all (every fight won or fled from)."""
    for index, (kind, name, over) in enumerate(steps):
        if kind == "rest":
            party_state.rest(name, rng)
            continue
        result = fight_and_count(tally[index], name, over, party_state, rng)
        if result not in ("win", "fled"):
            return False
        party_state.patch_up()
    return True


def fight_and_count(
    totals: Totals, name: str, over: lib.settings.JsonObject, party_state: Party, rng: random.Random
) -> str | None:
    """Runs one fight of a lineup and adds it to its totals: reached, the result, rounds to win,
    who sat it out, soul swaps and what it cost the party. Returns the result."""
    totals["reached"] += 1
    before: dict[str, Snapshot] = {
        pc_name: {"hp": pc["hp"], "res": dict(pc["res"]), "dead": pc["dead"]}
        for pc_name, pc in party_state.pcs.items()
    }
    totals["sat_out"] += sum(
        1 for pc_name, pc in party_state.pcs.items() if not pc["dead"] and pc["hp"] == 0
    )
    result, fight, extra = run_fight(name, over, party_state, rng)
    key = result if result in ("win", "fled", "loss", "retreat", "timeout") else "other"
    totals[key] += 1
    if fight and result in ("win", "fled"):
        totals["rounds"] += fight.round
        totals["wins_r"] += 1
    totals["swaps"] += extra.get("swaps", 0)
    count_costs(totals, before, party_state)
    return result


def count_costs(totals: Totals, before: dict[str, Snapshot], party_state: Party) -> None:
    """Adds what a fight cost the party (deaths, HP, slots, Lay on Hands, potions) to its totals;
    before is each character's state going in."""
    for pc_name, pc in party_state.pcs.items():
        earlier = before[pc_name]
        totals["deaths"] += pc["dead"] and not earlier["dead"]
        totals["hp"] += max(0, earlier["hp"] - pc["hp"])
        for resource, key2 in (("slots", "slots"), ("loh", "loh"), ("potion", "potions")):
            totals[key2] += earlier["res"][resource] - pc["res"][resource]


def report(text: str, count: int = 2000, level: int = 2, seed: int = 1) -> str:
    """The counts from runs() written out, one line per fight or rest."""
    steps, tally, finished = runs(text, count, level, seed)
    lines = [f"{count} runs of: {text} (level {level})"]
    for index, (kind, name, over) in enumerate(steps):
        if kind == "rest":
            lines.append(f"  -- {name}")
            continue
        totals = tally[index]
        reached = totals["reached"] or 1
        lines.append(
            f"  {FIGHTS[name].title}{' ' + json.dumps(over) if over else ''}: reached"
            f" {100 * totals['reached'] / count:.0f}% of runs;"
            f" of those, won {100 * totals['win'] / reached:.0f}%"
            + (f", fled {100 * totals['fled'] / reached:.0f}%" if totals["fled"] else "")
            + f", lost {100 * (totals['loss'] + totals['other']) / reached:.0f}%"
            + (f", retreated {100 * totals['retreat'] / reached:.0f}%" if totals["retreat"] else "")
            + (
                f", still going after 20 rounds {100 * totals['timeout'] / reached:.0f}%"
                if totals["timeout"]
                else ""
            )
            + f"; {totals['deaths'] / reached:.2f} deaths, "
            + (
                f"{totals['rounds'] / totals['wins_r']:.1f} rounds to win, "
                if totals["wins_r"]
                else ""
            )
            + f"HP lost {totals['hp'] / reached:.0f}, slots {totals['slots'] / reached:.1f}, "
            f"Lay on Hands {totals['loh'] / reached:.1f}, potions {totals['potions'] / reached:.2f}"
            + (f", sat out {totals['sat_out'] / reached:.2f}" if totals["sat_out"] else "")
            + (f", soul swaps {totals['swaps'] / reached:.2f}" if totals["swaps"] else "")
        )
    lines.append(f"  the party got through it all in {100 * finished / count:.0f}% of runs")
    return "\n".join(lines)


def one_log(text: str, level: int = 2, seed: int = 1) -> str:
    """One run of the lineup in text, blow by blow, with the party's HP before each fight and after
    each rest; it stops at the first fight that isn't won or fled from."""
    party_state = Party(level)
    rng = random.Random(seed)
    out = []
    for kind, name, over in parse(text):
        if kind == "rest":
            party_state.rest(name, rng)
            out.append(
                f"=== {name}: "
                + ", ".join(
                    f"{pc_name} {pc['hp']}/{pc['max']}"
                    for pc_name, pc in party_state.pcs.items()
                    if not pc["dead"]
                )
            )
            continue
        out.append(
            f"=== {FIGHTS[name].title}: "
            + ", ".join(
                f"{pc_name} {pc['hp']}/{pc['max']}"
                for pc_name, pc in party_state.pcs.items()
                if not pc["dead"]
            )
        )
        result, fight, _ = run_fight(name, over, party_state, rng, log=True)
        if fight:
            out += fight.lines
        else:
            out.append(f"== {result}")
        if result not in ("win", "fled"): break  # noqa: E701  # pylint: disable=multiple-statements
        party_state.patch_up()
    return "\n".join(out)


def main() -> None:
    """The command line (see the top of this file)."""
    args = sys.argv[1:]
    if not args or args[0].startswith("-"):
        print(__doc__)
        raise SystemExit
    text = args.pop(0)

    def opt(flag: str, default: int) -> int:
        return int(args[args.index(flag) + 1]) if flag in args else default
    if "--log" in args:
        print(one_log(text, opt("--level", 2), opt("--seed", 1)))
    else:
        print(report(text, opt("--runs", 2000), opt("--level", 2), opt("--seed", 1)))


if __name__ == "__main__":
    main()

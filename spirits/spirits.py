"""The angry spirits that wake when the nursery ward breaks, in the Children's Bedroom (Room 23) vs
the party. Joseph, 2026-12-22: two carrionettes and a scarecrow (later two scarecrows). Runs on
../lib/engine.py through ../lib/haunts.py. Its settings: ../lib/configs/fights/spirits.defaults.json
(the room, where the party starts, and its two groups, one pincer each: every monster, where it
starts and who it goes for), inheriting fight.defaults.json and checked against spirits.schema.json.
The monsters' own settings, their stat blocks among them, are in
../lib/configs/monsters/carrionette.* and scarecrow.*. The party and its level aren't in its
settings (Joseph, Dec 23): they're given when it's run. On the command line they default to Joseph's
party (party/load.py PARTY) at level 2. From the repo's top folder:
    python3 -m spirits.spirits --log --seed 7             one fight, blow by blow
    python3 -m spirits.spirits --fights 2000 --level 3    counts over many fights, the party at
                                                          level 3
    python3 -m spirits.spirits --party Thun,Nokka,Iver    another party, in marching order
    python3 -m spirits.spirits --party "Echo House"       a party by its name in party/parties.json
    python3 -m spirits.spirits '{"team_up": false}'       any of the fight's settings changed
                                                          (checked like the rest): here a
                                                          scarecrow's fright doesn't send its
                                                          carrionette after the same character
Each monster in a group is its kind and what this fight changes: {"inherits": "monsters/scarecrow",
"name": "Goliath", "ac": 13, "hp": 48}; its glare, claw_target, needle_dc and the rest are in its
schema. A monster built on a scarecrow or a carrionette (say, a teddy bear that inherits the
scarecrow) plays like one."""

import json
import random
import re
import sys
import typing

import lib.engine
import lib.grid
import lib.haunts
import lib.house
import lib.settings
import party.load  # the parties in parties.json; Joseph's is the default


class SpiritFight(lib.haunts.HauntFight):
    """Cursed (the needle; Joseph, Dec 22): -1d4 on attack rolls and saving throws, and speed -10
    ft. Scared (the scarecrow): disadvantage on attack rolls until the end of the scarecrow's next
    turn. A swapped character fights for the spirits with their own weapon and no class features
    until they drop; the party then has them back once someone pricks them with the needle (after
    the fight).
    """

    # Accepted until Joseph's refactor (PR #14): the fight takes its units, grid and settings one by
    # one
    # pylint: disable-next=too-many-arguments,too-many-positional-arguments
    def __init__(
        self,
        units: list[lib.engine.Unit],
        grid: lib.grid.Grid,
        tactics: lib.settings.JsonObject | None = None,
        seed: int = 1,
        log: bool = False,
        rng: random.Random | None = None,
    ) -> None:
        super().__init__(units, grid, tactics, seed, log, rng)
        self.swaps = 0  # soul swaps this fight (lineup.py counts them)

    def attack(
        self,
        attacker: lib.engine.Unit,
        target: lib.engine.Unit,
        weapon: lib.engine.Weapon,
        adv: int = 0,
        extra: str | None = None,
    ) -> bool:
        if attacker.data.get("scared_until") is not None:
            adv -= 1
        if "cursed" in attacker.fx:
            weapon = dict(weapon, hit=weapon["hit"] - self.roll("1d4"))
        if "paralyzed" in target.fx: adv += 1  # noqa: E701  # pylint: disable=multiple-statements
        hit = super().attack(attacker, target, weapon, adv, extra)
        # a hit within 5 ft is a critical
        if (
            hit
            and "paralyzed" in target.fx
            and weapon.get("melee")
            and self.dist(attacker, target) <= 1
            and target.up
        ):
            dice = "+".join(re.findall(r"\d*d\d+", weapon["dmg"]))
            if dice:
                self.hurt(
                    target,
                    self.roll(dice),
                    f"{attacker.name}'s critical on the paralyzed {target.name}",
                    magic=weapon.get("magic", False),
                )
        if hit and target.up and target.pc:
            if (
                attacker.data.get("needle")
                and "cursed" not in target.fx
                and not self.save(target, "cha", attacker.data["needle_dc"])
            ):
                target.fx.add("cursed")
                self.log(f"   {target.name} is cursed by the needle")
                # speed -10 ft
                target.data = dict(target.data, speed_sq=max(1, target.data.get("speed_sq", 6) - 2))
            if (
                attacker.data.get("scarecrow")
                and not self.save(target, "wis", attacker.data["claw_dc"])
            ):
                self.scare(target, attacker, "the scarecrow's claws")
        return hit

    def save(self, target: lib.engine.Unit, ab: str, dc: int, adv: int = 0) -> bool:
        """Cursed (Joseph, Dec 22): -1d4 on ability rolls, so on saving throws here (the sim rolls
        no ability checks)."""
        if "cursed" in target.fx:
            return self.d20(adv) + target.saves.get(ab, 0) - self.roll("1d4") >= dc
        return super().save(target, ab, dc, adv)

    def scare(
        self, target: lib.engine.Unit, src: lib.engine.Unit, why: str, paralyze: bool = False
    ) -> None:
        """src frightens target, and paralyzes them too if paralyze is set."""
        target.data = dict(target.data, scared_until=src.name, scared_on=self.round)
        self.log(f"   {target.name} is frightened ({why})")
        if paralyze:
            target.fx.add("paralyzed")
            self.log(f"   {target.name} is paralyzed")
        # Joseph, Dec 22: the carrionette on its team goes for whoever it scared
        if self.tactics["team_up"] and src.data.get("scarecrow"):
            mate = next(
                (
                    unit
                    for unit in self.units
                    if unit.data.get("needle")
                    and src.data["team"]
                    and unit.data["team"] == src.data["team"]
                ),
                None,
            )
            if mate and mate.up:
                mate.data = dict(mate.data, mark=target.name)

    def turn(self, actor: lib.engine.Unit) -> None:
        if "paralyzed" in actor.fx:
            self.log(f"  {actor.name} is paralyzed")
            actor.turns += 1
            return
        super().turn(actor)
        if actor.data.get("scarecrow"):  # its fear (and paralysis) ends at the end of its next turn
            # (fixed Dec 22: a fright it set this turn used to end right here)
            for unit in self.units:
                if (
                    unit.data.get("scared_until") == actor.name
                    and unit.data.get("scared_on", self.round) < self.round
                ):
                    unit.data = dict(unit.data, scared_until=None)
                    unit.fx.discard("paralyzed")


def fall_back(fight: lib.engine.Fight, me: lib.engine.Unit) -> None:
    """With the movement it has left, it gets back behind the scarecrows: a free square no character
    can reach next to, as close to a scarecrow as it can, and as far from the characters as it can.
    Leaving a character's reach draws an opportunity attack."""
    pcs = [pc for pc in fight.foes_of(me) if pc.up and fight.able(pc)]
    crows = [
        crow
        for crow in fight.units
        if crow.data.get("scarecrow") and crow.up and crow.side == me.side
    ]
    if not pcs: return  # noqa: E701  # pylint: disable=multiple-statements
    prev = fight.grid.paths(me.pos, fight.walls(me))
    taken = fight.taken(me)

    def near(cell: lib.grid.Square) -> int:
        return min(fight.grid.dist(cell, pc.pos) for pc in pcs)
    cells = (
        [me.pos]
        + [
            cell
            for cell in prev
            if cell not in taken and len(fight.grid.route(prev, cell)) - 1 <= me.move
        ]
    )
    best = min(
        cells,
        key=lambda cell: (
            near(cell) < 2,
            min((fight.grid.dist(cell, crow.pos) for crow in crows), default=0),
            -near(cell),
        ),
    )
    if best == me.pos: return  # noqa: E701  # pylint: disable=multiple-statements
    if me.data["nimble_escape"]:  # a bonus-action Disengage: no opportunity attacks on the way out
        held = [(pc, pc.reacted) for pc in pcs]
        for pc, _ in held:
            pc.reacted = True
        fight.walk(me, fight.grid.route(prev, best))
        for pc, reacted in held:
            pc.reacted = reacted
    else:
        fight.walk(me, fight.grid.route(prev, best))


def goes_for(fight: lib.engine.Fight, me: lib.engine.Unit) -> lib.engine.Unit | None:
    """The character this monster goes for (Joseph, Dec 23: the pincer, one team on the first
    character and one on the last): its goes_for, "first" or "last", as a place in the marching
    order among those still standing. "": none.
    """
    pcs = sorted(
        (unit for unit in fight.units if unit.pc and unit.up and "order" in unit.data),
        key=lambda unit: unit.data["order"],
    )
    if not pcs or not me.data["goes_for"]:
        return None
    return pcs[0] if me.data["goes_for"] == "first" else pcs[-1]


def reach_this_turn(fight: lib.engine.Fight, me: lib.engine.Unit, target: lib.engine.Unit) -> bool:
    if fight.within(me, target, 1): return True  # noqa: E701  # pylint: disable=multiple-statements
    prev = fight.grid.paths(me.pos, fight.walls(me))
    taken = fight.taken(me)
    return any(
        cell not in taken
        and fight.grid.dist(cell, target.pos) <= 1
        and fight.grid.sees(cell, target.pos)
        and len(fight.grid.route(prev, cell)) - 1 <= me.move
        for cell in prev
    )


def carrionette(fight: lib.engine.Fight, me: lib.engine.Unit) -> None:
    """Joseph, Dec 22: scary little debuffers that never front-line and never Soul Swap (that's a
    plot point). Each turn it picks a character who isn't cursed yet (its goes_for first: the first
    or the last character in the marching order, as its team's end of the pincer; then
    for the nearest one a fellow carrionette isn't after; everyone cursed: the nearest), runs in and
    needles them if it can reach them this turn, then falls back behind the scarecrows. If it can't
    reach anyone this turn, it stays back.
    """
    assert isinstance(fight, SpiritFight)
    if me.data["soul_swap"]:  # the printed Soul Swap, off by default
        cursed = [
            foe
            for foe in fight.foes_of(me)
            if foe.pc and "cursed" in foe.fx and fight.dist(me, foe) <= 3 and fight.sees(me, foe)
        ]
        if cursed:
            victim = cursed[0]
            if not fight.save(victim, "cha", 12):
                fight.log(
                    f"   SOUL SWAP: {me.name} takes {victim.name}'s body; {victim.name} lies"
                    " unconscious in the doll"
                )
                me.gone = True
                victim.side = "foes"
                victim.fx.discard("cursed")
                victim.brain = possessed
                # the body's own weapon, no magic of its own beyond the weapon's
                melee = victim.data["melee"]
                victim.data = dict(
                    victim.data,
                    swapped=True,
                    weapon={
                        "name": melee["name"],
                        "hit": melee["hit"],
                        "dmg": melee["dmg"],
                        "melee": True,
                        "reach": melee.get("reach", 5),
                        "magic": bool(melee.get("magic") or "+1" in melee["name"]),
                    },
                )
                fight.swaps += 1
            else:
                fight.log(f"   {victim.name} resists the Soul Swap")
            return
    pcs = [foe for foe in fight.foes_of(me) if foe.pc and foe.up]
    if not pcs: return  # noqa: E701  # pylint: disable=multiple-statements
    calm = [pc for pc in pcs if "cursed" not in pc.fx] or pcs
    mates = [
        mate
        for mate in fight.units
        if mate is not me
        and mate.data.get("needle")
        and mate.up
        and not getattr(mate, "gone", False)
    ]
    claimed = {mate.data.get("claim") for mate in mates}
    mine = [pc for pc in calm if pc is goes_for(fight, me)]
    free = (
        [pc for pc in calm if pc.name not in claimed and pc not in mine]
        or [pc for pc in calm if pc.name not in claimed]
        or calm
    )
    mark = [pc for pc in pcs if pc.name == me.data.get("mark") and "cursed" not in pc.fx]
    order = mark + mine + sorted(free, key=lambda pc: fight.dist(me, pc))
    target = next((pc for pc in order if reach_this_turn(fight, me, pc)), None)
    if target and me.data["hidden"]:
        me.data = dict(me.data, hidden=False)
        fight.log(f"   {me.name} was no toy")
    if target:
        me.data["claim"] = target.name
        me.target = target
        if fight.approach(me, target, 1):
            fight.attack(me, target, me.data["weapon"])
    if me.up: fall_back(fight, me)  # noqa: E701  # pylint: disable=multiple-statements


def possessed(fight: lib.engine.Fight, me: lib.engine.Unit) -> None:
    """The carrionette in a character's body: the body's own weapon, no class features or spells."""
    weapon = me.data["weapon"]
    foes = fight.foes_of(me)
    if not foes: return  # noqa: E701  # pylint: disable=multiple-statements
    target = min(foes, key=lambda foe: (fight.dist(me, foe), foe.hp))
    if fight.approach(me, target, 1):
        fight.attack(me, target, weapon)


def glare_at(fight: SpiritFight, me: lib.engine.Unit) -> bool:
    """Its Terrifying Glare at the nearest character it can see within 30 ft who isn't already
    frightened of it: DC 11 Wis or frightened, and paralyzed if its glare_paralyzes, until the end
    of its next turn. False if there's no one.
    """
    seen = [
        foe
        for foe in fight.foes_of(me)
        if foe.pc
        and fight.sees(me, foe)
        and fight.dist(me, foe) <= 6
        and foe.data.get("scared_until") is None
    ]
    if not seen: return False  # noqa: E701  # pylint: disable=multiple-statements
    target = min(seen, key=lambda foe: fight.dist(me, foe))
    if not fight.save(target, "wis", 11):
        fight.scare(target, me, "Terrifying Glare", paralyze=me.data["glare_paralyzes"])
    else:
        fight.log(f"   {target.name} meets the scarecrow's glare")
    return True


def scarecrow(fight: lib.engine.Fight, me: lib.engine.Unit) -> None:
    """Its glare setting says when it glares instead of clawing (Joseph, Dec 22: "first turn and out
    of reach": if it acts before every character, and whenever it can't reach anyone). Otherwise two
    claws at its target: claw_target says who ("last target, then lowest AC in reach" is how every
    monster picks; or the nearest it hasn't frightened yet).
    """
    assert isinstance(fight, SpiritFight)
    glare = me.data["glare"]
    first = (
        glare in ("first turn and out of reach", "first turn only")
        and fight.round == 1
        and all(unit.turns == 0 for unit in fight.units if unit.pc)
    )
    # False Appearance ends
    if me.data["hidden"]:
        me.data = dict(me.data, hidden=False)
        fight.log(f"   {me.name} was no scarecrow")
    if (glare == "every turn" or first) and glare_at(fight, me):
        return
    # its end of the pincer first (Joseph, Dec 23)
    me.target = goes_for(fight, me) or lib.engine.pick_target(fight, me)
    if me.data["claw_target"] == "nearest not yet frightened" and not goes_for(fight, me):
        calm = [foe for foe in fight.foes_of(me) if foe.up and foe.data.get("scared_until") is None]
        if calm:
            me.target = min(calm, key=lambda foe: fight.dist(me, foe))
    if not me.target: return  # noqa: E701  # pylint: disable=multiple-statements
    if fight.approach(me, me.target, 1):
        fight.attack(me, me.target, me.data["weapon"])
        fight.attack(me, me.target, me.data["weapon"])
        return
    if glare in ("first turn and out of reach", "out of reach only", "every turn"):
        glare_at(fight, me)


class BedroomGrid(lib.grid.Grid):
    """The bedroom: a Grid that also carries the toys still waking up (late), so they reach the
    fight through engine.batch, which hands a fight only its units and grid."""
    late: list[lib.engine.Unit]


def units(
    cfg: lib.settings.JsonObject, pcs: list[lib.engine.Unit]
) -> tuple[list[lib.engine.Unit], BedroomGrid]:
    """The fight's combatants and room, from its settings (cfg:
    settings.fight("spirits").as_dict()). pcs: the party's units, in marching order, given when the
    fight is run. Each monster comes from its own settings with this fight's changes; the
    carrionettes' needle and the scarecrows' resistances and fire weakness are rules, so they're
    here.
    """
    foes, late, placed = gather_monsters(cfg)
    room = BedroomGrid(lib.house.room(cfg["room"]))
    room.late = late
    pf = cfg["party_formation"]  # any party size (Joseph, Dec 23)
    squares = lib.grid.formation(room, pf["front"], pf["width"], pf["row"], pf["back"], len(pcs))
    # marching order
    for index, (unit, at) in enumerate(zip(pcs, squares)):
        unit.pos = at
        unit.data = dict(unit.data, order=index + 1)
    taken = list(squares)
    for unit, pos in placed:
        unit.pos = lib.grid.nearest_open(room, monster_square(pos, pf, len(pcs)), taken)
        taken.append(unit.pos)
    if cfg["start_cursed"]:
        for unit in pcs:
            unit.fx.add("cursed")
            unit.data = dict(unit.data, speed_sq=max(1, unit.data.get("speed_sq", 6) - 2))
    return pcs + foes, room


def gather_monsters(
    cfg: lib.settings.JsonObject,
) -> tuple[
    list[lib.engine.Unit],
    list[lib.engine.Unit],
    list[tuple[lib.engine.Unit, lib.settings.JsonObject]],
]:
    """The monsters of each group in cfg: (those awake, those still waking up, and each with where
    it starts)."""
    foes: list[lib.engine.Unit] = []
    late: list[lib.engine.Unit] = []  # toys still waking up; they join on their round
    placed: list[tuple[lib.engine.Unit, lib.settings.JsonObject]] = []
    for group in cfg["groups"]:  # each group fights together (in the bedroom, one pincer)
        for entry in group["monsters"]:
            unit = spirit_monster(entry["monster"])
            unit.data.update(team=group["name"], goes_for=entry["goes_for"])
            placed.append((unit, entry["position"]))
            if entry["wakes"] > 1:
                unit.data.update(wakes=entry["wakes"])
                late.append(unit)
            else:
                foes.append(unit)
    return foes, late, placed


def spirit_monster(name: lib.settings.JsonObject) -> lib.engine.Unit:
    """The monster called name, from its settings, with its brain and its rules: a carrionette's
    needle, a scarecrow's resistances and fire weakness."""
    st, kinds = lib.settings.monster_of(name)
    monster = st.as_dict()
    if "monsters/carrionette" in kinds:  # a carrionette, or a monster built on one
        unit = lib.engine.monster(monster, brain=carrionette)
        action = unit.data["actions"][0]
        unit.data["weapon"] = dict(unit.data["weapon"], dmg=f"{action['damage']}+{action['extra']}")
        unit.data.update(needle=True, resist_words=("Vicious Mockery",))  # resists psychic
    elif "monsters/scarecrow" in kinds:
        unit = lib.engine.monster(monster, brain=scarecrow)
        unit.data.update(
            scarecrow=True,
            resist_nonmagical=True,
            vulnerable_words=("Fire Bolt", "Produce Flame"),
        )
    else:
        raise ValueError(f"the bedroom fight has no brain for {monster['name']!r} ({kinds[0]})")
    return unit


def monster_square(
    pos: lib.settings.JsonObject, pf: lib.settings.JsonObject, party_size: int
) -> lib.grid.Square:
    """Where a monster wants to start: a square in the room, or offset from the start of the row of
    the first or last character (pf: the party's formation)."""
    dx, dy, _ = pos["offset"]  # z: the room's own level for now (issue #10)
    if pos["from"] == "room":
        return (dx, dy)
    row = 0 if pos["from"] == "first" else (party_size - 1) // pf["width"]
    return (
        pf["front"][0] + row * pf["back"][0] + dx,
        pf["front"][1] + row * pf["back"][1] + dy,
    )


class BedroomFight(SpiritFight):
    """The spirits' fight: initiative gives anything still sitting still advantage (False Object)
    and, under the 2024 surprise rule, surprised characters disadvantage."""
    grid: BedroomGrid  # units() makes it

    def run(self) -> typing.Self:
        # False Object: a carrionette still sitting still has advantage on initiative
        roll = self.d20
        sur = self.tactics["surprise"]

        # 2024 rules: surprised means disadvantage on initiative
        def adv(unit: lib.engine.Unit) -> int:
            return 1 if unit.data.get("hidden") else (-1 if sur == "2024" and unit.pc else 0)
        order = {id(unit): -(roll(adv(unit)) + unit.init + unit.init / 100) for unit in self.units}
        self.units.sort(key=lambda unit: order[id(unit)])
        return super().run_sorted()

    # 2014 rules: a surprised character can't move, act or react on its first turn
    def turn(self, actor: lib.engine.Unit) -> None:
        if self.tactics["surprise"] == "2014" and self.round == 1 and actor.pc:
            actor.reacted = True
            self.log(f"   {actor.name} is surprised")
            return None
        if self.round == 2 and actor.pc and self.tactics["surprise"] == "2014":
            actor.reacted = False
        return super().turn(actor)

    # False Object: the party takes a carrionette for a toy until it moves
    def foes_of(self, who: lib.engine.Unit) -> list[lib.engine.Unit]:
        foes = super().foes_of(who)
        return [foe for foe in foes if not foe.data.get("hidden")] if who.pc else foes

    def lair(self) -> None:
        for unit in list(getattr(self.grid, "late", [])):
            if self.round >= unit.data["wakes"]:
                self.grid.late.remove(unit)
                self.log(f"   {unit.name} wakes up")
                self.join(unit, self.order[-1])
        super().lair()

    def hurt(self, target: lib.engine.Unit, amount: int, src: str, magic: bool = False) -> None:
        # the scarecrow burns
        if target.up and any(word in src for word in target.data.get("vulnerable_words", ())):
            amount *= 2
        super().hurt(target, amount, src, magic)


# its settings: ../lib/configs/fights/spirits.*. lineup.py gives it the party when it runs it
FIGHT = "spirits"


def setup(
    changes: lib.settings.JsonObject | None = None,
) -> tuple[lib.settings.JsonObject, lib.settings.JsonObject]:
    """The fight's settings with changes (a plain dict) on top, checked, and the tactics the fight
    plays by."""
    cfg = lib.settings.fight(FIGHT, changes).as_dict()
    return cfg, {"surprise": cfg["surprise"], "team_up": cfg["team_up"]}


def batch(
    party_names: list[str],
    level: int,
    over: lib.settings.JsonObject | None = None,
    runs: int = 2000,
    seed: int = 1,
) -> lib.settings.JsonObject:
    """Counts over runs fights. party: the characters' names (party/), in marching order, at level
    (Joseph, Dec 23: the party and its level are given when the fight is run, not kept in its
    settings)."""
    cfg, tactics = setup(over)
    return lib.engine.batch(
        lambda: units(cfg, lib.engine.party_units(level, party_names)),
        tactics,
        runs,
        seed,
        fight=BedroomFight,
    )


def one_fight(
    pcs: list[lib.engine.Unit], over: lib.settings.JsonObject | None = None, seed: int = 1
) -> lib.settings.JsonObject:
    """One fight with its log. pcs: the party's units, in marching order (engine.party_units(level,
    names), or test characters)."""
    cfg, tactics = setup(over)
    fight = BedroomFight(*units(cfg, pcs), tactics, seed=seed, log=True).run()
    return {
        "result": fight.result,
        "rounds": fight.round,
        "log": ["In the Children's Bedroom"] + fight.lines,
    }


def main() -> None:
    """The command line (see the top of this file)."""
    args = sys.argv[1:]
    over = json.loads(args.pop(0)) if args and args[0].startswith("{") else {}

    def opt(flag: str, default: int) -> int:

        return int(args[args.index(flag) + 1]) if flag in args else default
    # a party in parties.json, or names with commas
    who = args[args.index("--party") + 1] if "--party" in args else None
    names = (
        party.load.PARTY
        if who is None
        else who.split(",") if "," in who else party.load.members(who)
    )
    if "--log" in args:
        print(
            "\n".join(
                one_fight(
                    lib.engine.party_units(opt("--level", 2), names), over, opt("--seed", 1)
                )["log"]
            )
        )
    else:
        print(
            json.dumps(
                batch(names, opt("--level", 2), over, opt("--fights", 2000), opt("--seed", 1)),
                indent=1,
            )
        )


if __name__ == "__main__":
    main()

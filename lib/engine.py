"""A general fight: any combatants on two sides, each played by a brain. Plain Python 3, stdlib
only. PCs come from party/parties (party.load), monsters from their settings in lib/configs/monsters
(statblock.find). A sim picks the combatants, the brains and the tactics; the engine does
initiative, attacks, saves, damage, death saves, healing and the counts.

    fight = Fight([pc("Thun", sheet), ..., monster("lady_mara_silva", brain=fighter)],
    grid.Grid(room), tactics, seed=1, log=True).run()
    batch(make_units, tactics, runs=2000) -> counts

Positions are squares of one room (lib/grid.py; each unit's .pos). Everyone moves 30 ft (6 squares,
half to stand up); leaving an enemy's reach draws an opportunity attack; spells and shots need a
clear line (furniture blocks it); a ranged attack while an enemy stands next to you has
disadvantage. No Dash, no Disengage, no flanking.
"""

# Accepted until Joseph's refactor (PR #14): the engine and the characters' tactics in one file
# pylint: disable=too-many-lines

import collections.abc
import dataclasses
import os
import random
import re
import typing

import lib.dice
import lib.events
import lib.hits
import lib.grid
import lib.settings
import lib.statblock
import party.load

HERE = os.path.dirname(os.path.abspath(__file__))

MELEE_CLASSES = ("monk", "paladin", "fighter", "barbarian", "rogue", "ranger")
# classes whose spellcasting is their main way of fighting (a monster's goes_for "casters")
CASTER_CLASSES = ("artificer", "bard", "cleric", "druid", "sorcerer", "warlock", "wizard")
RES = (
    "slots",
    "ki",
    "loh",
    "bi",
    "free_smite",
    "javelins",
    "sp",
    "potion",
    "sup",
    "second_wind",
    "action_surge",
)
TACTICS: "Tactics" = {
    "potions_each": 1,
    "heal_at": 0.4,
    "max_rounds": 20,
    "withdraw_at": None,
    # how the players actually fight (party-tactics; Joseph, 2026-12-13)
    "booming_blade": True,
    "blaze_javelins": True,
    "gnorma_table": True,
    "faerie_fire": True,
    "bane": False,
}


# A unit's brain plays its turns: brain(fight, unit). What it returns is ignored.
type Brain = collections.abc.Callable[[Fight, Unit], object]
# A weapon as the engine uses it (make_weapon): name, hit, dmg, melee, reach, magic.
type Weapon = lib.settings.JsonObject
# A fight's tactics: TACTICS with the sim's own on top.
type Tactics = lib.settings.JsonObject


# Anything with a square on the grid: a unit, or a Spot to walk to.
type Placed = Unit | Spot


@dataclasses.dataclass
class Spot:
    """A square to walk to, as a goal for Fight.approach."""
    pos: lib.grid.Square


# Accepted until Joseph's refactor (PR #14): a record of one combatant
@dataclasses.dataclass(eq=False, repr=False)
# pylint: disable-next=too-few-public-methods,too-many-instance-attributes
class Unit(lib.events.Publisher, lib.events.Subscriber):
    """One combatant: a character, monster or captive, with its hit points, resources, effects and
    position. Its square (pos) is set when it's placed in a fight. It publishes "moved" whenever
    its square changes, however that happens (a step, a shove, a fall)."""
    name: str
    side: str
    hp: int
    ac: int
    init: int
    saves: dict[str, int]
    data: lib.settings.JsonObject
    brain: Brain
    res: dict[str, int]
    killable: bool = True
    max: int = dataclasses.field(init=False)
    start: dict[str, int] = dataclasses.field(init=False)
    # laughing, prone, hasted, faerie_fire, bane, mocked, bb_mark (Booming Blade), inspired
    fx: set[str] = dataclasses.field(init=False, default_factory=set)
    conc: tuple[str, "Unit"] | None = dataclasses.field(init=False, default=None)
    ds: list[int] = dataclasses.field(init=False, default_factory=lambda: [0, 0])
    dead: bool = dataclasses.field(init=False, default=False)
    gone: bool = dataclasses.field(init=False, default=False)
    pos: lib.grid.Square = dataclasses.field(init=False)
    move: int = dataclasses.field(init=False, default=0)
    target: "Unit | None" = dataclasses.field(init=False, default=None)
    turns: int = dataclasses.field(init=False, default=0)
    reacted: bool = dataclasses.field(init=False, default=False)
    # the save DC of the Hideous Laughter on it, set when it's cast
    laughed_dc: int = dataclasses.field(init=False)

    def __post_init__(self) -> None:
        self.max = self.hp
        self.res = {key: self.res.get(key, 0) for key in RES}
        self.start = dict(self.res)

    def __setattr__(self, name: str, value: object) -> None:
        """Publishes "moved" (from, to) when pos changes after the unit was first placed."""
        if name != "pos":
            super().__setattr__(name, value)
            return
        # pos has no default: until the unit is first placed, there's none to read
        before = getattr(self, "pos", None)
        super().__setattr__(name, value)
        if before is not None and value != before:
            self.publish("moved", {"from": before, "to": value})

    @property
    def up(self) -> bool:
        return self.hp > 0 and not self.dead and not self.gone

    @property
    def pc(self) -> bool:
        return self.side == "party"

    @property
    def melee_class(self) -> bool:
        return self.data.get("class") in MELEE_CLASSES


def make_weapon(sheet_weapon: lib.settings.JsonObject, melee: bool) -> Weapon:
    """A character sheet's weapon as the engine's weapon."""
    return {
        "name": sheet_weapon["name"],
        "hit": sheet_weapon["hit"],
        "dmg": sheet_weapon["dmg"],
        "type": sheet_weapon["type"],
        "melee": melee,
        "reach": sheet_weapon.get("reach", 5),
        "magic": bool(
            sheet_weapon.get("magic")
            or sheet_weapon.get("magic_weapon")
            or "+1" in sheet_weapon["name"]
        ),
    }


def pc(name: str, sheet: lib.settings.JsonObject, potions: int = 1) -> Unit:
    """A character from party/parties/party_lN.json."""
    res = {
        "slots": sheet.get("slots", 0),
        "ki": sheet.get("ki", 0),
        "loh": sheet.get("lay_on_hands", 0),
        "bi": sheet.get("bardic_inspiration", 0),
        "free_smite": sheet.get("free_smite", 0),
        "javelins": sheet["ranged"].get("ammo", 0),
        "sp": sheet.get("sorcery_points", 0),
        "potion": potions,
    }
    saves = {
        **{ability: lib.statblock.mod(score) for ability, score in sheet["abilities"].items()},
        **sheet["saves"],
    }
    return Unit(name, "party", sheet["hp"], sheet["ac"], sheet["init"], saves, sheet, pc_brain, res)


def party_units(
    level: int,
    names: collections.abc.Iterable[str],
    overrides: dict[str, lib.settings.JsonObject] | None = None,
    potions: int = 1,
) -> list[Unit]:
    sheets = party.load.load_party(level)
    return [
        pc(name, {**sheets[name], **(overrides or {}).get(name, {})}, potions) for name in names
    ]


def place_party(
    grid: lib.grid.Grid, party_formation: lib.settings.JsonObject, pcs: list[Unit]
) -> list[lib.grid.Square]:
    """Stands pcs, in marching order, on their squares in a fight's party_formation (any party
    size: grid.party_squares), and notes each one's place in the order ("order", 1 at the front,
    for goes_for). -> their squares."""
    squares = lib.grid.party_squares(grid, party_formation, len(pcs))
    for index, (unit, at) in enumerate(zip(pcs, squares)):
        unit.pos = at
        unit.data = dict(unit.data, order=index + 1)
    return squares


def place_monsters(
    ground: lib.grid.Grid,
    fight_settings: lib.settings.JsonObject,
    party_size: int,
    taken: list[lib.grid.Square],
    make: collections.abc.Callable[[lib.settings.JsonObject], Unit],
) -> list[Unit]:
    """Every monster in a fight's groups, made from its entry by make(entry) and stood on the open
    square nearest the entry's position (from the room, or from the party's first or last row).
    taken: the squares already taken; each monster's is added to it."""
    foes = []
    for group in fight_settings["groups"]:
        for entry in group["monsters"]:
            unit = make(entry)
            want = lib.grid.start_square(
                entry["position"], fight_settings["party_formation"], party_size
            )
            unit.pos = lib.grid.nearest_open(ground, want, taken)
            taken.append(unit.pos)
            foes.append(unit)
    return foes


def monster(
    key: str | lib.settings.JsonObject,
    side: str = "foes",
    brain: Brain | None = None,
    killable: bool = True,
    name: str | None = None,
) -> Unit:
    """A monster by its key (its settings: statblock.find), or its stat
    block itself as a dict (a monster's settings with a fight's changes, as settings.monster(key,
    changes).as_dict() gives). Its first attack with to_hit is its weapon."""
    block = lib.statblock.find(key) if isinstance(key, str) else key
    saves = {ability: lib.statblock.mod(score) for ability, score in block["abilities"].items()}
    for ab, bonus in re.findall(r"(\w+) ([+-]\d+)", block.get("saves", "")):
        saves[ab.lower()] = int(bonus)
    weapon_action = next(action for action in block["actions"] if lib.statblock.is_attack(action))
    data = dict(
        block,
        weapon={
            "name": weapon_action["name"],
            "hit": weapon_action["to_hit"],
            "dmg": weapon_action["damage"],
            "type": weapon_action["type"],
            "melee": bool(weapon_action.get("reach")),
            "magic": bool(weapon_action.get("magic")),
            "reach": weapon_action.get("reach") or 5,
        },
    )
    # its fastest way of moving, in squares (it used to be 6, 30 ft, for every monster)
    sp = block.get("speed")
    feet = [
        int(value)
        for value in (sp.values() if isinstance(sp, dict) else re.findall(r"\d+", str(sp or "")))
        if str(value).isdigit()
    ]
    if feet and max(feet) > 0 and "speed_sq" not in data:
        data["speed_sq"] = max(feet) // 5
    names = " ".join(
        action["name"] for action in block.get("actions", []) + block.get("bonus_actions", [])
    )
    res = {
        "sup": block.get("superiority_dice", 0),
        "second_wind": int("Second Wind" in names),
        "action_surge": int("Action Surge" in names),
    }
    return Unit(
        name or block["name"],
        side,
        block["hp"],
        block["ac"],
        block.get("init", saves["dex"]),
        saves,
        data,
        brain or brute,
        res,
        killable,
    )


# Accepted until Joseph's refactor (PR #14): the fight's whole state and every action in it
# pylint: disable-next=too-many-instance-attributes,too-many-public-methods
class Fight(lib.events.Subscriber):
    """One fight on a grid: initiative, movement, attacks, saves, damage, death saves and healing,
    with each unit played by its brain (see the top of this file). It files its own rules on its
    units as subscriptions (file_rules), with itself as their subscriber."""
    # Accepted until Joseph's refactor (PR #14): the fight takes its units, grid and settings one by
    # one
    # pylint: disable-next=too-many-arguments,too-many-positional-arguments
    def __init__(
        self,
        units: list[Unit],
        grid: lib.grid.Grid,
        tactics: Tactics | None = None,
        seed: int = 1,
        log: bool = False,
        rng: random.Random | None = None,
    ) -> None:
        """units need a .pos: a square of grid (lib/grid.py)."""
        self.units, self.grid = units, grid
        self.tactics: Tactics = {**TACTICS, **(tactics or {})}
        self.rng = rng or random.Random(seed)
        self.logon = log
        self.lines: list[str] = []
        self.round = 0
        self.result: str | None = None
        # someone the party came to free
        self.captive = next((unit for unit in units if unit.side == "captive"), None)
        self.out = self.leaving = False
        for unit in units:
            self.file_rules(unit)

    def file_rules(self, unit: Unit) -> None:
        """Files this fight's own rules on unit as subscriptions, with the fight as their
        subscriber, so a later fight's units (lineup.py carries the party on) drop the old ones
        (see current). A fight with rules of its own adds them. Every fight's: damage to a
        character or captive who's down is a failed death save (damaged_while_down)."""
        if unit.pc or unit.side == "captive":
            unit.subscribe(lib.events.Subscription(self, {"damage": damaged_while_down}))

    def current(self, subscriber: lib.events.Subscriber, data: lib.events.Data) -> bool:
        """Whether a rule filed by subscriber is this message's fight's: an earlier fight's rule
        stops listening (lineup.py carries the party from fight to fight)."""
        return subscriber is data["fight"] is self

    # ---------- dice ----------
    def roll(self, expr: str, crit: bool = False) -> int:
        """Rolls a dice expression ("2d6+3"); a crit doubles the dice, not the modifier."""
        return lib.dice.roll(self.rng, expr, crit)

    def d20(self, adv: int = 0) -> int:
        return lib.dice.d20(self.rng, adv)

    def log(self, *a: object) -> None:
        if self.logon:
            self.lines.append(" ".join(str(part) for part in a))

    # ---------- who's who, and where ----------
    # a captive is nobody's target but his keepers', and only theirs to stop
    def foes_of(self, who: Unit) -> list[Unit]:
        if who.side == "captive":
            return [unit for unit in self.units if unit.side == "foes" and unit.up]
        return [unit for unit in self.units if unit.side not in (who.side, "captive") and unit.up]

    def loose(self) -> Unit | None:
        prisoner = self.captive
        return prisoner if prisoner and prisoner.data["freed"] and prisoner.up else None

    def friends_of(self, unit: Unit) -> list[Unit]:
        return [other for other in self.units if other.side == unit.side and other.up]

    def targets_of(self, who: Unit) -> list[Unit]:
        """Whoever who can attack: its foes still standing, and, if its attacks_downed setting is
        on (issue #43), characters on the other side at 0 HP who are still alive."""
        downed = [
            unit
            for unit in self.units
            if not unit.up and unit.side not in (who.side, "captive") and attackable(who, unit)
        ]
        return self.foes_of(who) + downed

    def downed(self, unit: Unit) -> list[Unit]:
        return [
            other
            for other in self.units
            if other.side == unit.side and not other.up and not other.dead and not other.gone
        ]

    def able(self, unit: Unit) -> bool:
        return unit.up and not unit.fx & {"laughing", "lethargic"}  # can take reactions

    def ready_to_react(self, unit: Unit) -> bool:
        return self.able(unit) and not unit.reacted

    def dist(self, one: Placed, other: Placed) -> int:
        return self.grid.dist(one.pos, other.pos)

    def sees(self, one: Placed, other: Placed) -> bool:
        return self.grid.sees(one.pos, other.pos)

    def reach(self, unit: Unit) -> int:  # squares
        melee = melee_weapon(unit)
        return melee["reach"] // 5 if melee else 0

    def within(self, unit: Placed, target: Placed, sq: int) -> bool:
        return self.dist(unit, target) <= sq and self.sees(unit, target)

    def engaged(self, unit: Unit) -> bool:
        return any(self.able(foe) and self.within(foe, unit, 1) for foe in self.foes_of(unit))

    # squares you can't stop in; a unit with "shares_squares" may stop in an enemy's square
    def taken(self, me: Unit) -> set[lib.grid.Square]:
        return {
            other.pos
            for other in self.units
            if other is not me
            and other.up
            and not (me.data.get("shares_squares") and other.side != me.side)
        }

    # you can pass allies and the fallen, not enemies (unless you have "shares_squares")
    def walls(self, me: Unit) -> set[lib.grid.Square]:
        return set() if me.data.get("shares_squares") else {foe.pos for foe in self.foes_of(me)}

    def approach(self, mover: Unit, goal: Placed, sq: int = 1) -> bool:
        """mover walks toward goal (a unit) until it's within sq squares with a clear line, as far
        as its movement goes. Leaving an enemy's reach draws an opportunity attack. True if mover
        ends within sq of goal."""
        if self.within(mover, goal, sq):
            return True
        prev = self.grid.paths(mover.pos, self.walls(mover))
        taken = self.taken(mover)
        ends = [
            square
            for square in prev
            if square not in taken
            and self.grid.dist(square, goal.pos) <= sq
            and self.grid.sees(square, goal.pos)
        ]
        if not ends: return False  # noqa: E701  # pylint: disable=multiple-statements
        return self.walk(
            mover,
            self.grid.route(prev, min(ends, key=lambda square: len(self.grid.route(prev, square)))),
            goal,
            sq,
        )

    def walk(
        self, mover: Unit, route: list[lib.grid.Square], goal: Placed | None = None, sq: int = 1
    ) -> bool:
        """mover moves along route, one square at a time, until out of movement or within sq
        squares of goal; leaving an enemy's reach draws its opportunity attack. True if mover ends
        within sq squares of goal."""
        moved = False
        for square in route[1:]:
            if mover.move <= 0 or not mover.up:
                break
            if square in self.taken(mover) and mover.move == 1:
                break  # can't stop in a friend's square
            before = mover.pos
            for foe in self.foes_of(mover):  # opportunity attacks: leaving an enemy's reach
                foe_weapon = melee_weapon(foe)
                if foe_weapon and self.gets_opportunity_attack(foe, before, square):
                    foe.reacted = True
                    self.log(f"   {foe.name}: opportunity attack on {mover.name}")
                    if self.attack(foe, mover, foe_weapon) and foe.data.get("sentinel"):
                        mover.move = 0
                        self.log(f"   {mover.name} is stopped (Sentinel)")
            if mover.move <= 0 or not mover.up:
                break
            mover.pos = square
            mover.move -= 1
            moved = True
            if goal and self.within(mover, goal, sq):
                break
        if moved:
            self.log(f"   {mover.name} moves to {mover.pos}")
        if moved and "bb_mark" in mover.fx:
            mover.fx.discard("bb_mark")
            self.log(f"   {mover.name} moves: Booming Blade")
            self.hurt(mover, self.roll("1d8"), "Booming Blade", True, "thunder")
        return goal is not None and self.within(mover, goal, sq)

    def gets_opportunity_attack(
        self, foe: Unit, before: lib.grid.Square, square: lib.grid.Square
    ) -> bool:
        """True if foe can make an opportunity attack on someone stepping from before to square: it
        has its reaction (and isn't saving it), and the step leaves its reach, from a square it
        sees."""
        return (
            self.ready_to_react(foe)
            and not foe.data.get("saves_reaction")
            and self.grid.dist(before, foe.pos)
            <= self.reach(foe)
            < self.grid.dist(square, foe.pos)
            and self.grid.sees(before, foe.pos)
        )

    def step_to_see(self, mover: Unit, foes: list[Unit]) -> bool:
        """mover walks to the nearest square that has a clear line to one of foes. True if it can
        see one after."""
        if any(self.sees(mover, foe) for foe in foes):
            return True
        prev = self.grid.paths(mover.pos, self.walls(mover))
        taken = self.taken(mover)
        ends = [
            square
            for square in prev
            if square not in taken and any(self.grid.sees(square, foe.pos) for foe in foes)
        ]
        if not ends: return False  # noqa: E701  # pylint: disable=multiple-statements
        nearest_end = min(ends, key=lambda square: len(self.grid.route(prev, square)))
        self.walk(mover, self.grid.route(prev, nearest_end))
        return any(self.sees(mover, foe) for foe in foes)

    # ---------- attacks, saves, damage ----------
    def attack(
        self, attacker: Unit, target: Unit, weapon: Weapon, adv: int = 0, extra: str | None = None
    ) -> bool:
        """One attack roll (the attacker must already be within reach, or see the target for a
        ranged attack). True on a hit. extra: bonus damage dice of the weapon's type on a hit (a
        superiority die). The damage is dealt by deal()."""
        if not attacker.up or not attackable(attacker, target):
            return False
        adv = self.attack_advantage(attacker, target, weapon["melee"], adv)
        die_roll = self.d20((adv > 0) - (adv < 0))
        crit = die_roll == 20
        tot = die_roll + weapon["hit"] - (self.roll("1d4") if "bane" in attacker.fx else 0)
        if not crit and tot < target.ac and "inspired" in attacker.fx and tot + 6 >= target.ac:
            attacker.fx.discard("inspired")
            tot += self.roll("1d6")
        hit = die_roll != 1 and (crit or tot >= target.ac + (2 if "hasted" in target.fx else 0))
        if not hit:
            self.log(f"   {attacker.name}'s {weapon['name']} misses {target.name}")
            self.try_riposte(attacker, target, weapon["melee"])
        else:
            # the superiority die is the weapon's own type, so the hit is one part
            damage = self.roll(weapon["dmg"], crit) + (self.roll(extra, crit) if extra else 0)
            damage = self.intercept(attacker, target, damage)
            self.deal(
                target,
                [(weapon["type"], damage)],
                f"{attacker.name}'s {weapon['name']}",
                magic=weapon["magic"],
                attacker=attacker,
                weapon=weapon,
                crit=crit,
            )
        self.sentinel_strikes(attacker, target)
        return hit

    def attack_advantage(self, attacker: Unit, target: Unit, melee: bool, adv: int) -> int:
        """adv after what's going on: a ranged attack while engaged, a laughing or prone target
        (advantage up close, disadvantage from afar), a prone attacker, Faerie Fire on the target,
        and Vicious Mockery (used up by this attack). Above 0 is advantage, below 0 disadvantage."""
        if not melee and self.engaged(attacker):
            adv -= 1
        if target.fx & {"laughing", "prone"}:
            adv += 1 if self.dist(attacker, target) <= 1 else -1
        if "prone" in attacker.fx:
            adv -= 1
        if "faerie_fire" in target.fx:
            adv += 1
        if "mocked" in attacker.fx:
            attacker.fx.discard("mocked")
            adv -= 1
        return adv

    def try_riposte(self, attacker: Unit, target: Unit, melee: bool) -> None:
        """After a missed melee attack, a target with Riposte, a superiority die and its reaction
        strikes back."""
        # Riposte
        if (
            melee
            and self.ready_to_react(target)
            and target.data.get("riposte")
            and target.res["sup"]
            and self.within(target, attacker, self.reach(target))
        ):
            target.reacted = True
            die = sup_die(target)
            target.res["sup"] -= 1
            self.log(f"   {target.name} ripostes")
            self.attack(target, attacker, target.data["weapon"], extra=die)

    def intercept(self, attacker: Unit, target: Unit, damage: int) -> int:
        """The damage left after a guard beside target (if any) uses Interception on it."""
        guard = next(
            (
                guard
                for guard in self.foes_of(attacker)
                if guard is not target
                and guard.data.get("interception")
                and self.able(guard)
                and not guard.reacted
                and self.within(guard, target, 1)
                and (guard.data.get("ward") in (None, target.name))
            ),
            None,
        )
        if guard:  # Interception (reaction): 1d10 + proficiency off the damage
            guard.reacted = True
            cut = self.roll(f"1d10+{guard.data.get('prof', 2)}")
            damage = max(0, damage - cut)
            self.log(f"   {guard.name} intercepts ({cut})")
        return damage

    def sentinel_strikes(self, attacker: Unit, target: Unit) -> None:
        """After attacker's attack on target, the first guard with Sentinel beside attacker (and its
        reaction to spend) attacks it."""
        # Sentinel: the attacker, beside the guard, attacked someone else
        for guard in self.foes_of(attacker):
            if (
                guard is not target
                and guard.data.get("sentinel")
                and self.ready_to_react(guard)
                and attacker.up
                and self.within(guard, attacker, 1)
            ):
                guard.reacted = True
                self.log(f"   {guard.name}: Sentinel")
                weapon = melee_weapon(guard)
                assert weapon is not None, f"{guard.name} has Sentinel but no melee weapon"
                self.attack(guard, attacker, weapon)
                break

    def save(self, target: Unit, ab: str, dc: int, adv: int = 0) -> bool:
        return self.d20(adv) + target.saves.get(ab, 0) >= dc

    def hurt(
        self,
        target: Unit,
        amount: int,
        src: str,
        magic: bool = False,
        damage_type: str = "untyped",
    ) -> None:
        """target takes amount damage of damage_type from src, through deal()."""
        self.deal(target, [(damage_type, amount)], src, magic)

    # Accepted until Joseph's refactor (PR #14): a hit's facts, each its own keyword
    # pylint: disable-next=too-many-arguments
    def deal(
        self,
        target: Unit,
        parts: list[tuple[str, int]],
        src: str,
        magic: bool = False,
        *,
        attacker: Unit | None = None,
        weapon: Weapon | None = None,
        crit: bool = False,
    ) -> int:
        """target takes a hit (parts: damage by type, one part per type) from src, part by part
        (lib.hits.deal: "hit", "damage", then take() takes it off target's HP). After the parts
        (after_hit): a character already down may die of massive damage (each part's "damage" was
        a failed death save: damaged_while_down); one who drops this hit may die of massive damage,
        and dropping is published as "dropped"; one still up makes its laughter and concentration
        saves on the total. -> the damage taken."""
        was_down = not target.up
        hp_before = target.hp
        taken = lib.hits.deal(
            target,
            parts,
            src,
            lambda amount: self.take(target, amount, src),
            fight=self,
            magic=magic,
            was_down=was_down,
            attacker=attacker,
            weapon=weapon,
            crit=crit,
        )
        self.after_hit(target, src, was_down, hp_before, taken)
        return taken

    def after_hit(self, target: Unit, src: str, was_down: bool, hp_before: int, taken: int) -> None:
        """What a hit of taken damage from src leaves target with, once all its parts are dealt:
        massive damage, dropping, or laughter and concentration saves."""
        dying = target.pc or target.side == "captive"
        if was_down:
            if dying and taken >= target.max and not target.dead:
                target.dead = True
                self.log(f"   {target.name} DIES (massive damage)")
            target.hp = 0
            return
        if target.hp > 0:
            self.laughter(target, taken)
            self.concentration_save(target, taken)
            return
        if dying and taken - hp_before >= target.max:
            target.dead = True
            self.log(f"   {target.name} DIES (massive damage)")
        target.hp = 0
        self.drop_conc(target)
        target.fx -= {"laughing", "hasted"}
        self.log(
            f"   {target.name}"
            + (
                " drops"
                if dying
                else " is beaten" if target.killable else " is overwhelmed by the pain"
            )
        )
        target.publish("dropped", {"fight": self, "source": src})

    def take(self, target: Unit, amount: int, src: str) -> int:
        """amount comes off target's HP -> what it took. A character or captive already down takes
        none: the hit is a failed death save (damaged_while_down)."""
        if not target.up and (target.pc or target.side == "captive"):
            return amount
        target.hp -= amount
        self.log(f"   {src} deals {amount} to {target.name} -> {max(target.hp, 0)}/{target.max}")
        return amount

    def laughter(self, target: Unit, amount: int) -> None:
        """A laughing target that took amount damage: a Wis save with advantage to snap out of
        it."""
        if (
            "laughing" in target.fx
            and amount > 0
            and target.up
            and self.save(target, "wis", target.laughed_dc, 1)
        ):
            self.end_laughter(target, "the pain snaps it out")

    def concentration_save(self, target: Unit, amount: int) -> None:
        """A concentrating target that took amount damage: a Con save (DC 10 or half the damage)
        or its spell ends."""
        if target.conc and target.up and not self.save(target, "con", max(10, amount // 2)):
            self.drop_conc(target)

    def death_save(self, actor: Unit) -> None:
        """A downed character's death save at the start of their turn: 10 or more succeeds, a
        natural 1 is two failures, a natural 20 gets them up at 1 HP; three failures and they die,
        three successes and they're stable."""
        die_roll = self.d20()
        if die_roll == 20:
            actor.hp = 1
            actor.ds = [0, 0]
            self.log(f"  {actor.name} rolls a 20 and gets up")
            return
        actor.ds[1] += 2 if die_roll == 1 else 1 if die_roll < 10 else 0
        actor.ds[0] += die_roll >= 10
        if actor.ds[1] >= 3:
            actor.dead = True
            self.log(f"  {actor.name} DIES")
        elif actor.ds[0] >= 3:
            actor.ds = [0, 0]
            actor.fx.add("stable")
            self.log(f"  {actor.name} is stable")

    def heal(self, target: Unit, amount: int, src: str) -> None:
        if target.dead: return  # noqa: E701  # pylint: disable=multiple-statements
        if target.hp == 0:
            target.ds = [0, 0]
            target.fx.discard("stable")
        # Joseph: any healing and he can walk and dash normally
        if target.side == "captive":
            target.fx.add("restored")
        target.hp = min(target.max, target.hp + amount)
        self.log(f"   {src} heals {target.name} {amount} -> {target.hp}/{target.max}")

    def drop_conc(self, caster: Unit) -> None:
        if not caster.conc: return  # noqa: E701  # pylint: disable=multiple-statements
        what, on = caster.conc
        caster.conc = None
        on.fx.discard(what)
        self.log(f"   {caster.name} loses {what}")
        if what == "hasted" and on.up:
            on.fx.add("lethargic")
            self.log(f"   {on.name} is lethargic until after her next turn")

    def end_laughter(self, target: Unit, why: str) -> None:
        target.fx.discard("laughing")
        self.log(f"   {why}")
        for caster in self.units:
            if caster.conc and caster.conc[1] is target and caster.conc[0] == "laughing":
                caster.conc = None

    def concentrate(self, caster: Unit, what: str, on: Unit) -> None:
        self.drop_conc(caster)
        caster.conc = (what, on)
        on.fx.add(what)

    # ---------- the loop ----------
    def turn(self, actor: Unit) -> None:
        """actor takes a turn: a death save if down; otherwise lethargy, laughter and standing up
        come first, then its brain acts."""
        if actor.dead or actor.gone: return  # noqa: E701  # pylint: disable=multiple-statements
        if not actor.up:
            # Joseph: Chamas makes death saves too
            if not (actor.pc or actor.side == "captive") or "stable" in actor.fx:
                return
            self.death_save(actor)
            return
        actor.turns += 1
        actor.reacted = False
        actor.move = actor.data.get("speed_sq", 6)
        if "lethargic" in actor.fx:
            actor.fx.discard("lethargic")
            self.log(f"  {actor.name} can't act (Haste's lethargy)")
            return
        if "laughing" in actor.fx:
            self.log(f"  {actor.name} lies on the floor, laughing")
            if self.save(actor, "wis", actor.laughed_dc):
                self.end_laughter(actor, f"{actor.name} stops laughing")
            return
        if "prone" in actor.fx:
            actor.fx.discard("prone")
            actor.move //= 2
            self.log(f"  {actor.name} stands up")
        if actor.name == "Thun":  # Booming Blade lasts until the start of his next turn
            for unit in self.units:
                unit.fx.discard("bb_mark")
        actor.brain(self, actor)

    def check(self) -> None:
        """Sets result once the fight is over: a win, a loss, an escape, or a withdrawal when enough
        of the party is down."""
        pcs = [unit for unit in self.units if unit.pc]
        # escaped: everyone still alive got out; anyone left lying in the room makes it a loss
        if not any(member.up for member in pcs):
            self.result = (
                "escaped"
                if any(member.gone for member in pcs) and not self.downed(pcs[0])
                else "loss"
            )
        # her guards give up
        elif any(unit.data.get("leader") and not unit.up for unit in self.units if not unit.pc):
            self.result = "win"
        elif not any(unit.up for unit in self.units if unit.side == "foes"):
            self.result = "win"
        elif (
            self.tactics["withdraw_at"]
            and sum(not member.up for member in pcs) >= self.tactics["withdraw_at"]
        ):
            self.result = "withdrew"

    def run(self) -> typing.Self:
        """Rolls initiative and plays rounds until there's a result or the round limit runs out (a
        timeout); returns the fight."""
        order = sorted(self.units, key=lambda unit: -(self.d20() + unit.init + unit.init / 100))
        while self.result is None and lib.dice.next_round(self):
            for unit in order:
                self.log(f" {unit.name}")
                self.turn(unit)
                unit.publish("turn_end", {})
                self.check()
                if self.result: break  # noqa: E701  # pylint: disable=multiple-statements
        self.log(f"== {self.result} after {self.round} rounds")
        return self


def damaged_while_down(
    _subscription: lib.events.Subscription,
    subscriber: lib.events.Subscriber,
    publisher: lib.events.Publisher,
    _resubscribed: list[lib.events.Subscription],
    data: lib.events.Data,
) -> tuple[bool, lib.events.Data]:
    """Every fight's rule on a character or captive: damage while they're down is a failed death
    save, and three failures kill them."""
    assert isinstance(subscriber, Fight) and isinstance(publisher, Unit)
    if not subscriber.current(subscriber, data):
        return False, {}
    if data["was_down"] and not publisher.dead:
        publisher.ds[1] += 1
        publisher.fx.discard("stable")
        subscriber.log(f"   {publisher.name} (down) hit by {data['source']}: a failed death save")
        if publisher.ds[1] >= 3:
            publisher.dead = True
            subscriber.log(f"   {publisher.name} DIES")
    return True, {}


# ---------- brains ----------
def captive(fight: Fight, me: Unit) -> None:
    """Chamas (Joseph, 2026-12-13): once freed he limps 3 squares a turn to his exit, or dashes 12
    once he's had any healing. Leaving his keepers' reach draws their opportunity attacks. Out of
    the room, he's gone until the echo restarts; then her guards block the doors."""
    if not me.data["freed"]: return  # noqa: E701  # pylint: disable=multiple-statements
    me.move = 12 if "restored" in me.fx else 3
    door = fight.grid.exits[me.data["exit"]]
    if me.pos != door:
        prev = fight.grid.paths(me.pos, fight.walls(me))
        if door not in prev:
            fight.log("   can't get past them")
            return
        fight.walk(me, fight.grid.route(prev, door))
    if me.pos == door and me.move > 0 and me.up:
        me.gone = True
        fight.out = True
        fight.log(f"  {me.name} gets out of the room and vanishes")
        fight.log(
            "  Lady Mara Silva: \"I'll have you back, traitor. Don't run far.\" Guards, the doors!"
        )


def melee_weapon(unit: Unit) -> Weapon | None:
    if unit.pc:
        return make_weapon(unit.data["melee"], True) if unit.data.get("melee") else None
    return unit.data["weapon"] if unit.data["weapon"]["melee"] else None


def brute(fight: Fight, me: Unit) -> None:
    """A monster with one weapon: walks up to its target and attacks."""
    me.target = pick_target(fight, me)
    if me.target and fight.approach(me, me.target, fight.reach(me)):
        fight.attack(me, me.target, me.data["weapon"])


def attackable(attacker: Unit, target: Unit) -> bool:
    """Whether attacker may attack target: anyone standing, and a character at 0 HP who is still
    alive only if the attacker's attacks_downed setting is on (issue #43; off by default)."""
    if target.up:
        return True
    downed = (target.pc or target.side == "captive") and not target.dead and not target.gone
    return downed and bool(attacker.data.get("attacks_downed"))


def pick_target(fight: Fight, me: Unit) -> Unit | None:
    """Whoever it can already reach (its last target first, then lowest AC: Joseph likes monsters to
    hit the melee screeners), else the nearest enemy, from those it may attack (fight.targets_of: a
    character at 0 HP only with its attacks_downed setting on)."""
    foes = fight.targets_of(me)
    if not foes: return None  # noqa: E701  # pylint: disable=multiple-statements
    close = [foe for foe in foes if fight.within(me, foe, fight.reach(me))]
    if me.target in close: return me.target  # noqa: E701  # pylint: disable=multiple-statements
    return (
        min(close, key=lambda foe: (foe.ac, foe.hp))
        if close
        else min(foes, key=lambda foe: (fight.dist(me, foe), foe.hp))
    )


def goes_for(fight: Fight, me: Unit) -> Unit | None:
    """The character this monster goes for, by its goes_for setting, among those it may attack:
    "first" or "last" in the marching order (Joseph, Dec 23: the bedroom's pincer), or "casters",
    the nearest spellcaster, keeping the one it's already beside (Joseph, Dec 25). "": none."""
    choice = me.data.get("goes_for", "")
    if choice == "casters":
        casters = [
            foe
            for foe in fight.targets_of(me)
            if foe.pc and foe.data.get("class") in CASTER_CLASSES
        ]
        beside = [caster for caster in casters if fight.within(me, caster, 1)]
        if me.target in beside:
            return me.target
        return min(
            beside or casters, key=lambda caster: (fight.dist(me, caster), caster.hp), default=None
        )
    pcs = sorted(
        (unit for unit in fight.targets_of(me) if unit.pc and "order" in unit.data),
        key=lambda unit: unit.data["order"],
    )
    if not pcs or choice not in ("first", "last"):
        return None
    return pcs[0] if choice == "first" else pcs[-1]


def sup_die(me: Unit) -> str:
    die: str = (
        me.data.get("superiority_die", "1d8")
        if me.res["sup"] > me.data.get("small_dice", 0)
        else me.data.get("small_die", "1d6")
    )
    return die


def fighter(fight: Fight, me: Unit) -> None:
    """A Battle Master: Second Wind when bloodied, Action Surge on her first turn, Extra Attack from
    level 5, and one more attack if hasted; she walks between swings if she has to. A superiority
    die on each hit: Trip Attack (Str save or prone) if she knows it and the target is standing,
    else plain damage. With riposte she keeps a die back for Riposte (in Fight.attack)."""
    if fight.tactics.get("wait_behind_screen") and not any(
        fight.sees(me, foe) for foe in fight.foes_of(me)
    ):
        fight.log("   waits behind the screen")
        return
    actions = second_wind_and_surge(fight, me)
    swings = actions * (2 if me.data.get("fighter_level", 1) >= 5 else 1) + ("hasted" in me.fx)
    cs_used = skip = False
    for done in range(swings):
        if skip:
            skip = False
            continue
        # Joseph: keeping Chamas in comes first
        me.target = target = fight.loose() or pick_target(fight, me)
        if not target or not fight.approach(me, target, fight.reach(me)):
            return
        die = sup_die(me) if has_spare_die(me) else None
        if fight.attack(me, target, me.data["weapon"], extra=die) and die:
            me.res["sup"] -= 1
            try_trip_attack(fight, me, target)
        if not cs_used and swings - done > 1 and try_commanders_strike(fight, me, target):
            cs_used = True
            skip = True


def second_wind_and_surge(fight: Fight, me: Unit) -> int:
    """Second Wind when bloodied, then Action Surge while she has it. Returns how many actions she
    has this turn (1, or 2 with Action Surge)."""
    if me.res["second_wind"] and me.hp <= me.max // 2:
        me.res["second_wind"] -= 1
        fight.heal(me, fight.roll(f"1d10+{me.data.get('fighter_level', 1)}"), "Second Wind")
    actions = 1
    if me.res["action_surge"]:
        me.res["action_surge"] -= 1
        actions = 2
        fight.log("   Action Surge")
    return actions


def has_spare_die(me: Unit) -> bool:
    # with riposte she keeps a die back for Riposte
    return me.res["sup"] > (1 if me.data.get("riposte") else 0)


def try_trip_attack(fight: Fight, me: Unit, target: Unit) -> None:
    if (
        me.data.get("trip")
        and target.up
        and "prone" not in target.fx
        and not fight.save(target, "str", me.data["maneuver_dc"])
    ):
        target.fx.add("prone")
        fight.log(f"   Trip Attack: {target.name} falls prone")


def try_commanders_strike(fight: Fight, me: Unit, target: Unit) -> bool:
    """With the commanders_strike tactic, a prone target and a spare die, she has a guard who can
    reach the target swing at it. True if a guard did."""
    if not (
        fight.tactics.get("commanders_strike")
        and target.up
        and "prone" in target.fx
        and has_spare_die(me)
    ):
        return False
    guard = next(
        (
            helper
            for helper in sorted(
                fight.friends_of(me),
                key=lambda friend: bool(friend.data.get("saves_reaction")),
            )
            if helper is not me
            and fight.able(helper)
            and not helper.reacted
            and melee_weapon(helper)
            and fight.within(helper, target, fight.reach(helper))
        ),
        None,
    )
    if not guard:
        return False
    # Commander's Strike: she gives up her next attack and her bonus action; a guard swings at the
    # prone target
    die = sup_die(me)
    me.res["sup"] -= 1
    guard.reacted = True
    fight.log(f"   Commander's Strike: {guard.name}")
    weapon = melee_weapon(guard)
    assert weapon is not None, "the guard was picked for having a melee weapon"
    fight.attack(guard, target, weapon, extra=die)
    return True


def bodyguard(fight: Fight, me: Unit) -> None:
    """A guard (Joseph, 2026-12-13): keeps to the side of d["ward"] and swings a halberd (reach 10)
    at whoever is nearest her. Interception and Sentinel work as reactions (Fight.attack,
    Fight.walk). Second Wind when bloodied, Action Surge on turn 1. If she's out of reach and nobody
    threatens her, it fights whoever is nearest.
    """
    ward = next((unit for unit in fight.units if unit.name == me.data["ward"] and unit.up), None)
    if fight.out:  # Chamas got out: Mara has them block the doors, one each
        guards = [unit for unit in fight.units if unit.brain is bodyguard]
        doors = sorted(fight.grid.exits.values())
        fight.approach(me, Spot(doors[guards.index(me) % len(doors)]), 0)
    elif ward:
        fight.approach(me, ward, 1)
    for _ in range(second_wind_and_surge(fight, me)):
        near = [foe for foe in fight.foes_of(me) if fight.within(me, foe, fight.reach(me))]
        target = (
            min(near, key=lambda foe: (fight.dist(ward, foe) if ward else 0, foe.ac, foe.hp))
            if near
            else pick_target(fight, me)
        )
        if not target or not fight.approach(me, target, fight.reach(me)):
            return
        fight.attack(me, target, me.data["weapon"])


# A record of what a PC goes on for one turn: one field for each thing they weigh
@dataclasses.dataclass(eq=False)
# pylint: disable-next=too-many-instance-attributes
class Situation:
    """What a PC goes on this turn (size_up): the fight, the character, their sheet, the tactics,
    their foes, the prisoner still in the room (or None), the prisoner's rescuers, whether the party
    screens them, and the foe to laugh at."""
    fight: Fight
    me: Unit
    sheet: lib.settings.JsonObject
    tactics: Tactics
    foes: list[Unit]
    prisoner: Unit | None
    rescuers: list[Unit]
    # screening: everyone hits whoever is nearest the rescuer
    screen: bool
    laugh_target: Unit | None


def pc_brain(fight: Fight, me: Unit) -> None:
    """How each PC fights, from the sheet plus the table tactics (party-tactics in project memory).
    Spells and shots need a clear line; touch spells and melee need them to walk up first. Each
    step below takes the turn (True) or leaves it to the next."""
    situation = size_up(fight, me)
    if not situation:
        return
    if tend_the_wounded(situation) or try_free_prisoner(situation):
        return
    if fight.out and situation.tactics.get("fight_out") and fight_way_out(situation):
        return
    if melee_turn(situation):
        return
    ranged_turn(situation)


def size_up(fight: Fight, me: Unit) -> Situation | None:
    """What a PC goes on this turn: the fight, the character, their sheet, the tactics, their
    foes, the prisoner still in the room (or None), the prisoner's rescuers, whether the party
    screens them, and the foe to laugh at. None if no foes are left."""
    tactics, foes = fight.tactics, fight.foes_of(me)
    if not foes:
        return None
    # leave a laughing foe alone: damage gives it a save to stop (unless that's all there is)
    if tactics.get("spare_laughing"):
        foes = [foe for foe in foes if "laughing" not in foe.fx] or foes
    prisoner = (
        fight.captive
        if fight.captive and not fight.captive.gone and not fight.captive.dead
        else None
    )
    rescuers = [
        friend
        for friend in fight.friends_of(me)
        if prisoner and friend.name in prisoner.data["rescuers"]
    ]
    return Situation(
        fight=fight,
        me=me,
        sheet=me.data,
        tactics=tactics,
        foes=foes,
        prisoner=prisoner,
        rescuers=rescuers,
        # screening: everyone hits whoever is nearest the rescuer
        screen=bool(
            tactics.get("screen") and prisoner and not prisoner.data["freed"] and rescuers
        ),
        laugh_target=named_foe(foes, tactics.get("laugh_at")),
    )


def named_foe(pool: collections.abc.Iterable[Unit], name: str | None) -> Unit | None:
    return next((foe for foe in pool if foe.name == name), None)


def distance_to_prisoner(situation: Situation, foe: Unit) -> int:
    """How far foe is from the prisoner, for picking targets (0 with no prisoner): from his
    nearest rescuer while the party screens them."""
    fight, prisoner, rescuers = situation.fight, situation.prisoner, situation.rescuers
    # else whoever is nearest him
    return (
        (
            min(fight.dist(foe, rescuer) for rescuer in rescuers)
            if situation.screen
            else fight.grid.dist(foe.pos, prisoner.pos)
        )
        if prisoner
        else 0
    )


def choose_foe(situation: Situation, pool: list[Unit]) -> Unit:
    """The focus foe if it's in pool, else whoever is nearest the prisoner, then lowest HP, then
    nearest the character."""
    fight, me = situation.fight, situation.me
    return named_foe(pool, situation.tactics.get("focus")) or min(
        pool,
        key=lambda foe: (distance_to_prisoner(situation, foe), foe.hp, fight.dist(me, foe)),
    )


def gnorma_has_laughter_ready(situation: Situation) -> bool:
    me = situation.me
    return (
        me.name == "G'Norma"
        and situation.laugh_target is not None
        and not me.conc
        and me.res["slots"] >= 2
    )


def has_healing_magic(unit: Unit) -> bool:
    return bool(
        unit.res["loh"] or (unit.res["slots"] and "cure_wounds" in unit.data.get("spells", []))
    )


def tend_the_wounded(situation: Situation) -> bool:
    """Healing comes first: magic by touch, else a potion for a fallen friend (if nobody has healing
    magic), else one for themselves. True if that took their turn."""
    fight, me = situation.fight, situation.me
    down, hurt = pick_patients(situation)
    healers = [friend for friend in fight.friends_of(me) if has_healing_magic(friend)]
    return (
        try_heal_by_touch(situation, hurt)
        or try_potion_for_fallen(situation, down, healers)
        or try_drink_potion(situation, healers)
    )


def pick_patients(situation: Situation) -> tuple[list[Unit], list[Unit]]:
    """Who needs healing: (the fallen, a list of the one to heal first). Nobody while G'Norma
    opens with Laughter, or for a rescuer going for the prisoner."""
    fight, me, prisoner = situation.fight, situation.me, situation.prisoner
    tactics = situation.tactics
    down = fight.downed(me)
    # get Chamas on his feet
    if (
        not down
        and prisoner
        and prisoner.data["freed"]
        and (not prisoner.up or "restored" not in prisoner.fx)
    ):
        down = [prisoner]
    # Laughter before healing
    if tactics.get("laugh_first") and gnorma_has_laughter_ready(situation):
        return [], []
    if situation.screen and me in situation.rescuers:
        return [], []  # the rescuer goes straight for him
    hurt = (
        down
        or sorted(
            (
                friend
                for friend in fight.friends_of(me)
                if friend.hp <= friend.max * tactics["heal_at"]
            ),
            key=lambda friend: friend.hp / friend.max,
        )
    )[:1]
    return down, hurt


def try_heal_by_touch(situation: Situation, hurt: list[Unit]) -> bool:
    """healing: magic before potions (Joseph, 2026-12-13); all of it by touch. They walk up to the
    one to heal, then use Lay on Hands, else Cure Wounds. True if they healed."""
    fight, me, sheet = situation.fight, situation.me, situation.sheet
    if not (hurt and has_healing_magic(me) and fight.approach(me, hurt[0], 1)):
        return False
    patient = hurt[0]
    if me.res["loh"]:  # Lay on Hands takes Blaze's action
        amount = min(me.res["loh"], patient.max - patient.hp if patient.up and patient.pc else 5)
        me.res["loh"] -= amount
        fight.heal(patient, amount, f"{me.name}'s Lay on Hands")
    else:
        me.res["slots"] -= 1
        fight.heal(patient, fight.roll(f"1d8+{sheet['spell_mod']}"), f"{me.name}'s Cure Wounds")
    return True


def try_potion_for_fallen(situation: Situation, down: list[Unit], healers: list[Unit]) -> bool:
    fight, me = situation.fight, situation.me
    if down and me.res["potion"] and not healers and fight.approach(me, down[0], 1):
        me.res["potion"] -= 1
        fight.heal(down[0], fight.roll("2d4+2"), f"{me.name}'s potion")
        return True
    return False


def try_drink_potion(situation: Situation, healers: list[Unit]) -> bool:
    """They drink a potion when they're badly hurt, if nobody has healing magic (and they aren't
    the rescuer the party screens). True if they drank one."""
    fight, me = situation.fight, situation.me
    if (
        me.hp <= me.max * situation.tactics["heal_at"]
        and me.res["potion"]
        and not healers
        and not (situation.screen and me in situation.rescuers)
    ):
        me.res["potion"] -= 1
        fight.heal(me, fight.roll("2d4+2"), f"{me.name}'s potion")
        return True
    return False


def try_free_prisoner(situation: Situation) -> bool:
    """a rescuer goes to the captive and spends an action on his chains: d20 + Str or Dex (forcing
    or picking) + proficiency. True for a rescuer while he's chained: walking up to him takes their
    turn too."""
    fight, me, sheet, prisoner = situation.fight, situation.me, situation.sheet, situation.prisoner
    if not (prisoner and not prisoner.data["freed"] and me.name in prisoner.data["rescuers"]):
        return False
    if fight.approach(me, prisoner, 1):
        bonus = max(
            lib.statblock.mod(sheet["abilities"]["str"]),
            lib.statblock.mod(sheet["abilities"]["dex"]),
        )
        if fight.d20() + bonus + sheet.get("prof", 2) >= prisoner.data["dc"]:
            prisoner.data["freed"] = True
            fight.log(f"  {me.name} frees {prisoner.name}")
        else:
            fight.log(f"  {me.name} struggles with {prisoner.name}'s frame")
    return True


def fight_way_out(situation: Situation) -> bool:
    """once Chamas is out (Joseph): they fight their way to an open door, gather by it, then go
    together, dragging out anyone who falls (dragging halves speed). True if leaving took their
    turn; else they may walk to a door and hold there, and with every door blocked the party
    focuses the nearest blocker (in situation.tactics)."""
    fight, me, foes = situation.fight, situation.me, situation.foes
    doors = open_doors(fight, foes)
    down = fight.downed(me)
    if not fight.leaving and party_ready_to_leave(fight, me, doors, down):
        fight.leaving = True
        fight.log("  the party makes a break for it")
    if fight.leaving and doors:
        leave_through_door(fight, me, doors, down)
        return True
    if doors and not beside_door(fight, me, doors):
        fight.approach(me, Spot(nearest_door(fight, me, doors)), 1)
    if doors and beside_door(fight, me, doors):
        me.move = 0  # hold by the door and fight from there
    blockers = [foe for foe in foes if foe.pos in fight.grid.exits.values()]
    if not doors and blockers:
        situation.tactics = dict(
            situation.tactics,
            focus=min(blockers, key=lambda foe: (fight.dist(me, foe), foe.hp)).name,
        )
    return False


def open_doors(fight: Fight, foes: list[Unit]) -> list[lib.grid.Square]:
    return [
        square
        for square in fight.grid.exits.values()
        if square not in {foe.pos for foe in foes}
    ]


def beside_door(fight: Fight, unit: Unit, doors: list[lib.grid.Square]) -> bool:
    return any(fight.grid.dist(unit.pos, square) <= 1 for square in doors)


def nearest_door(fight: Fight, me: Unit, doors: list[lib.grid.Square]) -> lib.grid.Square:
    return min(doors, key=lambda square: fight.grid.dist(me.pos, square))


def party_ready_to_leave(
    fight: Fight, me: Unit, doors: list[lib.grid.Square], down: list[Unit]
) -> bool:
    """True once there's an open door, someone can drag each fallen friend, not everyone is down,
    and everyone standing is beside a door."""
    friends = fight.friends_of(me)
    # someone can drag each fallen friend
    carried = all(
        any(fight.grid.dist(fallen.pos, friend.pos) <= 1 for friend in friends)
        for fallen in down
    )
    return (
        bool(doors)
        and carried
        and len(down) < len(friends)
        and all(beside_door(fight, friend, doors) for friend in friends)
    )


def leave_through_door(
    fight: Fight, me: Unit, doors: list[lib.grid.Square], down: list[Unit]
) -> None:
    """The party is leaving: with no fallen friend beside them they go back for the nearest one;
    else they head out the nearest open door, dragging the fallen friend beside them (if any) at
    half speed."""
    drag = next((fallen for fallen in down if fight.grid.dist(fallen.pos, me.pos) <= 1), None)
    # back for a fallen friend
    if down and not drag:
        fight.approach(me, min(down, key=lambda fallen: fight.dist(me, fallen)), 1)
        return
    if drag:
        me.move //= 2
    door = nearest_door(fight, me, doors)
    prev = fight.grid.paths(me.pos, fight.walls(me))
    if door in prev:
        route = fight.grid.route(prev, door)
        fight.walk(me, route)
        if drag and me.pos in route and route.index(me.pos):
            drag.pos = route[route.index(me.pos) - 1]
    if me.pos == door and me.move > 0 and me.up:
        me.gone = True
        fight.log(f"  {me.name} gets out" + (f", dragging {drag.name}" if drag else ""))
        if drag:
            drag.gone = True


def foe_in_reach(fight: Fight, me: Unit, foes: list[Unit]) -> bool:
    return any(fight.within(me, foe, fight.reach(me)) for foe in foes)


def blaze_throws_javelins(situation: Situation) -> bool:
    fight, me = situation.fight, situation.me
    return bool(
        me.name == "Blaze"
        and situation.tactics["blaze_javelins"]
        and me.res["javelins"]
        and not fight.engaged(me)
    )


def melee_turn(situation: Situation) -> bool:
    """melee characters walk to their foe (around the screen if they must) and attack. True if they
    fights in melee this turn, even if nobody ends up in reach."""
    fight, me, foes = situation.fight, situation.me, situation.foes
    # melee_throw: with nobody in reach and no way to get there, a melee character throws (darts,
    # javelins) instead
    throw = (
        situation.tactics.get("melee_throw")
        and me.melee_class
        and not foe_in_reach(fight, me, foes)
        and not fight.approach(me, choose_foe(situation, foes), fight.reach(me))
        and not foe_in_reach(fight, me, foes)
    )
    if not me.melee_class or throw or blaze_throws_javelins(situation):
        return False
    foe = pick_melee_foe(situation)
    if foe:
        strike_in_melee(situation, foe)
        bonus_attacks(situation, foe)
    return True


def pick_melee_foe(situation: Situation) -> Unit | None:
    """The foe they choose if they can walk into reach of it, else the one they choose of those
    already in reach; None if nobody is."""
    fight, me, foes = situation.fight, situation.me, situation.foes
    foe = choose_foe(situation, foes)
    if fight.approach(me, foe, fight.reach(me)):
        return foe
    near = [other for other in foes if fight.within(me, other, fight.reach(me))]
    return choose_foe(situation, near) if near else None


def strike_in_melee(situation: Situation, foe: Unit) -> None:
    """Thun's Booming Blade, or a plain melee attack (with a Divine Smite on a hit if they can)."""
    fight, me, sheet = situation.fight, situation.me, situation.sheet
    if (
        me.name == "Thun"
        and situation.tactics["booming_blade"]
        and "booming_blade" in sheet.get("cantrips", [])
    ):
        if fight.attack(me, foe, make_weapon(sheet["melee"], True)):
            foe.fx.add("bb_mark")
        return
    hit = fight.attack(me, foe, make_weapon(sheet["melee"], True))
    if hit and can_smite(me, foe):
        me.res["free_smite" if me.res["free_smite"] else "slots"] -= 1
        fight.hurt(foe, fight.roll("2d8"), f"{me.name}'s smite", True, "radiant")


def can_smite(me: Unit, foe: Unit) -> bool:
    return bool(
        "divine_smite" in me.data.get("spells", [])
        and foe.up
        and foe.data.get("just_broke") != me.name
        and (me.res["free_smite"] or me.res["slots"])
    )


def bonus_attacks(situation: Situation, foe: Unit) -> None:
    fight, me, sheet = situation.fight, situation.me, situation.sheet
    if "bonus_attack" in sheet and foe.up:  # Martial Arts, then Flurry of Blows for a ki point
        fight.attack(me, foe, make_weapon(sheet["bonus_attack"], True))
        if me.res["ki"] and foe.up:
            me.res["ki"] -= 1
            fight.attack(me, foe, make_weapon(sheet["bonus_attack"], True))


def ranged_turn(situation: Situation) -> None:
    """The rest need to see their foe: once they have a clear line, they cast or shoot at the
    foe they choose of those they see."""
    fight, me, foes = situation.fight, situation.me, situation.foes
    if not find_clear_line(situation):
        return
    # go where she can see her
    if gnorma_has_laughter_ready(situation) and situation.laugh_target is not None:
        fight.step_to_see(me, [situation.laugh_target])
    seen = [foe for foe in foes if fight.sees(me, foe)]
    cast_or_shoot(situation, seen, choose_foe(situation, seen))


def find_clear_line(situation: Situation) -> bool:
    """the rest need to see their foe: step out to where they can, or knock the screen over. True
    if they can see a foe and still have their action."""
    fight, me, foes, tactics = situation.fight, situation.me, situation.foes, situation.tactics
    seen = [foe for foe in foes if fight.sees(me, foe)]
    wanted = named_foe(foes, tactics.get("focus"))
    screen_in_the_way = (
        not seen or (wanted and wanted not in seen) or me.name == tactics.get("knock_screen")
    )
    if screen_in_the_way and "screen" in fight.grid.furniture:
        if deal_with_screen(situation, seen):
            return False
    return bool(seen) or fight.step_to_see(me, foes)


def deal_with_screen(situation: Situation, seen: list[Unit]) -> bool:
    """Beside the screen, they knock it over (their action). Else, if they see no foe or are the
    one told to knock it over, they walk up to it. True if that took their turn."""
    fight, me, foes = situation.fight, situation.me, situation.foes
    if fight.grid.next_to(me.pos, "screen"):
        del fight.grid.furniture["screen"]
        fight.log(f"  {me.name} knocks the screen over")
        return True
    if not seen or me.name == situation.tactics.get("knock_screen"):
        walk_to_screen(fight, me)
        if fight.grid.next_to(me.pos, "screen") and not any(
            fight.sees(me, foe) for foe in foes
        ):
            return True  # it takes the action next turn
    return False


def walk_to_screen(fight: Fight, me: Unit) -> None:
    prev = fight.grid.paths(me.pos, fight.walls(me))
    spots = [
        square
        for square in prev
        if fight.grid.next_to(square, "screen") and square not in fight.taken(me)
    ]
    if spots:
        fight.walk(
            me,
            fight.grid.route(
                prev, min(spots, key=lambda square: len(fight.grid.route(prev, square)))
            ),
        )


def cast_or_shoot(situation: Situation, seen: list[Unit], foe: Unit) -> None:
    """Their action at range: G'Norma's openers, Nokka's Faerie Fire, Magic Missile, else a ranged
    attack."""
    # openers: control and buffs, keeping a slot back for Cure Wounds
    if situation.me.name == "G'Norma" and gnorma_opener(situation, seen, foe):
        return
    if try_faerie_fire(situation, foe) or try_magic_missile(situation, foe):
        return
    shoot(situation, foe)


def gnorma_opener(situation: Situation, seen: list[Unit], foe: Unit) -> bool:
    """G'Norma gives out Bardic Inspiration, then tries Tasha's Hideous Laughter, Bane, then
    Vicious Mockery. True if one of those took their action."""
    tactics = situation.tactics
    give_inspiration(situation)
    laugh_target = (
        named_foe(seen, tactics["laugh_at"])
        if tactics.get("laugh_at")
        else max(seen, key=lambda other: other.hp)
    )
    return (
        try_laughter(situation, laugh_target)
        or try_bane(situation, foe)
        or try_mockery(situation, foe)
    )


def give_inspiration(situation: Situation) -> None:
    """G'Norma gives Bardic Inspiration (while she has uses) to the first friend without it."""
    fight, me = situation.fight, situation.me
    if me.res["bi"]:
        ally = next(
            (
                friend
                for friend in fight.friends_of(me)
                if friend is not me and "inspired" not in friend.fx
            ),
            None,
        )
        if ally:
            me.res["bi"] -= 1
            ally.fx.add("inspired")


def table_allows_laughter(situation: Situation) -> bool:
    """True if the table tactics let G'Norma cast Laughter now: not on mindless foes, not while
    she concentrates, with a slot kept back, and only if no foe is laughing already."""
    fight, me, tactics = situation.fight, situation.me, situation.tactics
    return (
        tactics["gnorma_table"]
        and not tactics.get("mindless")
        and not me.conc
        and me.res["slots"] >= 2
        and not any("laughing" in foe.fx for foe in fight.foes_of(me))
    )


def try_laughter(situation: Situation, foe: Unit | None) -> bool:
    """Tasha's Hideous Laughter on foe, if G'Norma has one and may cast it. True if she cast it."""
    fight, me, sheet = situation.fight, situation.me, situation.sheet
    if not foe or not table_allows_laughter(situation):
        return False
    me.res["slots"] -= 1
    if not fight.save(foe, "wis", sheet["spell_dc"]):
        foe.laughed_dc = sheet["spell_dc"]
        fight.concentrate(me, "laughing", foe)
        foe.fx.add("prone")
        fight.log(f"  G'Norma: Tasha's Hideous Laughter, {foe.name} collapses laughing")
    else:
        fight.log(f"  G'Norma: Tasha's Hideous Laughter, {foe.name} shrugs it off")
    return True


def try_bane(situation: Situation, foe: Unit) -> bool:
    fight, me = situation.fight, situation.me
    if situation.tactics["bane"] and not me.conc and me.res["slots"] >= 2:
        me.res["slots"] -= 1
        if not fight.save(foe, "cha", situation.sheet["spell_dc"]):
            fight.concentrate(me, "bane", foe)
            fight.log("  G'Norma: Bane")
        return True
    return False


def try_mockery(situation: Situation, foe: Unit) -> bool:
    fight = situation.fight
    if situation.tactics["gnorma_table"] and ("laughing" in foe.fx or fight.rng.random() < 0.5):
        fight.log("  G'Norma: Vicious Mockery")
        if not fight.save(foe, "wis", situation.sheet["spell_dc"]):
            foe.fx.add("mocked")
            fight.hurt(foe, fight.roll("1d4"), "Vicious Mockery", True, "psychic")
        return True
    return False


def try_faerie_fire(situation: Situation, foe: Unit) -> bool:
    """Nokka's Faerie Fire on foe, if the tactics allow it and Nokka has a slot to spare. True
    if it was cast."""
    fight, me, sheet = situation.fight, situation.me, situation.sheet
    if not (
        me.name == "Nokka"
        and situation.tactics["faerie_fire"]
        and "faerie_fire" in sheet.get("spells", [])
        and not me.conc
        and me.res["slots"] >= 2
    ):
        return False
    me.res["slots"] -= 1
    if not fight.save(foe, "dex", sheet["spell_dc"]):
        fight.concentrate(me, "faerie_fire", foe)
        fight.log(f"  Nokka: Faerie Fire outlines {foe.name}")
    else:
        fight.log("  Nokka: Faerie Fire misses")
    return True


def try_magic_missile(situation: Situation, foe: Unit) -> bool:
    """Magic Missile on foe, from a slot or, without one, 2 sorcery points. True if it was
    cast."""
    fight, me = situation.fight, situation.me
    if not (
        "magic_missile" in situation.sheet.get("spells", [])
        and (me.res["slots"] or me.res["sp"] >= 2)
    ):
        return False
    if me.res["slots"]:
        me.res["slots"] -= 1
    else:
        me.res["sp"] -= 2  # Flexible Casting
    fight.log(f"  {me.name}: Magic Missile")
    fight.hurt(foe, fight.roll("3d4+3"), "Magic Missile", True, "force")
    return True


def shoot(situation: Situation, foe: Unit) -> None:
    """A ranged attack: Blaze throws a javelin while one is left; a thrown weapon needs javelins
    left (melee_throw)."""
    fight, me, sheet = situation.fight, situation.me, situation.sheet
    if me.name == "Blaze" and me.res["javelins"]:
        me.res["javelins"] -= 1
    elif sheet["ranged"].get("ammo") and not me.res["javelins"]:
        return  # out of javelins (melee_throw)
    fight.attack(me, foe, make_weapon(sheet["ranged"], False))


# ---------- many fights ----------
def batch(
    make_units: collections.abc.Callable[[], tuple[list[Unit], lib.grid.Grid]],
    tactics: Tactics | None = None,
    runs: int = 2000,
    seed: int = 1,
    fight: collections.abc.Callable[..., Fight] | None = None,
) -> lib.settings.JsonObject:
    """Run that many fights (runs); counts, not percentages. make_units() -> (a fresh list of
    placed Units, a fresh Grid). fight: the Fight class to use (a subclass such as
    haunts.HauntFight), Fight by default."""
    rng = random.Random(seed)
    out: lib.settings.JsonObject = {"fights": runs}

    def tally(key: str, amount: int = 1) -> None:
        out[key] = out.get(key, 0) + amount

    rounds: list[int] = []
    for _ in range(runs):
        units, grid = make_units()
        played = (fight or Fight)(units, grid, tactics, rng=rng).run()
        assert played.result is not None, "a fight that has run has a result"
        tally(played.result)
        if played.result == "win":
            rounds.append(played.round)
        if played.captive:
            tally("captive_freed", played.captive.data["freed"])
            tally("captive_out", played.out)
            tally("captive_died", played.captive.dead)
            tally("captive_out_and_" + played.result, played.out)
        pcs = [unit for unit in played.units if unit.pc]
        drops = sum(unit.hp == 0 or unit.dead for unit in pcs)
        tally("pcs_got_out", sum(unit.gone for unit in pcs))
        tally("fights_with_a_pc_down", drops > 0)
        tally("pcs_down_at_end", drops)
        tally("pc_deaths", sum(unit.dead for unit in pcs))
        tally(
            "fights_a_potion_was_drunk",
            any(unit.res["potion"] < unit.start["potion"] for unit in pcs),
        )
        for key in ("potion", "slots", "ki", "loh", "bi", "javelins", "sp"):
            tally("used_" + key, sum(unit.start[key] - unit.res[key] for unit in pcs))
            out.setdefault("had_" + key, sum(unit.start[key] for unit in pcs) * runs)
        tally("pc_hp_lost", sum(unit.max - unit.hp for unit in pcs))
    for key in ("win", "loss", "escaped", "withdrew", "timeout"):
        out.setdefault(key, 0)
    out["avg_rounds_to_win"] = round(sum(rounds) / len(rounds), 1) if rounds else None
    out["win_rounds"] = {length: rounds.count(length) for length in sorted(set(rounds))}
    out["avg_pc_hp_lost"] = round(out.pop("pc_hp_lost") / runs, 1)
    return out


# Accepted until Joseph's refactor (PR #14): a fight's pieces passed in one by one
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def party_batch(
    setup: collections.abc.Callable[
        [lib.settings.JsonObject | None], tuple[lib.settings.JsonObject, Tactics]
    ],
    units: collections.abc.Callable[
        [lib.settings.JsonObject, list[Unit]], tuple[list[Unit], lib.grid.Grid]
    ],
    fight: collections.abc.Callable[..., Fight],
    party_names: list[str],
    level: int,
    over: lib.settings.JsonObject | None = None,
    runs: int = 2000,
    seed: int = 1,
) -> lib.settings.JsonObject:
    """batch for a fight on the settings, which is given its party when it's run (Joseph, Dec 23):
    setup(changes) -> (its settings, tactics), units(settings, pcs) -> (units, grid); a fresh party
    of party_names at level each fight."""
    cfg, tactics = setup(over)
    return batch(
        lambda: units(cfg, party_units(level, party_names)), tactics, runs, seed, fight=fight
    )

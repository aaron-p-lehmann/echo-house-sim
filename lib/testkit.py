"""Helpers the tests share: small fights to test one rule in, and dice fixed to the rolls a test
wants."""

import collections.abc

import lib.engine
import lib.events
import lib.grid
import lib.haunts
import lib.settings

# pieces of furniture for room(): (name, lower-left corner, upper-right corner)
type Furniture = collections.abc.Iterable[tuple[str, lib.grid.Point, lib.grid.Point]]

ZERO = {"str": 0, "dex": 0, "con": 0, "int": 0, "wis": 0, "cha": 0}


# Accepted until Joseph's refactor (PR #14): a test helper with a keyword per number
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def foe(
    name: str = "Foe",
    hp: int = 30,
    ac: int = 12,
    at: lib.grid.Square = (5, 5),
    hit: int = 4,
    dmg: str = "1d6+2",
    reach: int = 5,
    melee: bool = True,
    init: int = 0,
    **d: lib.settings.JsonValue,
) -> lib.engine.Unit:
    """A plain monster with one weapon and +0 saves."""
    data = {
        "weapon": {
            "name": "claw",
            "hit": hit,
            "dmg": dmg,
            "type": "slashing",
            "melee": melee,
            "reach": reach,
            "magic": False,
        },
        **d,
    }
    unit = lib.engine.Unit(name, "foes", hp, ac, init, dict(ZERO), data, lib.engine.brute, {})
    unit.pos = at
    return unit


# Accepted until Joseph's refactor (PR #14): a test helper with a keyword per number
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def character(
    name: str = "Front",
    at: lib.grid.Square = (1, 1),
    hp: int = 30,
    ac: int = 14,
    hit: int = 5,
    dmg: str = "1d8+3",
    saves: dict[str, int] | None = None,
    speed_sq: int = 6,
    **d: lib.settings.JsonValue,
) -> lib.engine.Unit:
    """A plain party member, belonging to no real party: one melee weapon, +0 saves unless saves
    says otherwise, no class features, spells or potions. Its brain walks up to its target and
    attacks (engine.brute)."""
    sword = {"name": "sword", "hit": hit, "dmg": dmg, "type": "slashing", "magic": False}
    data = {
        "melee": sword,
        "ranged": dict(sword, name="sling"),
        "weapon": dict(sword, melee=True, reach=5),
        "speed_sq": speed_sq,
        **d,
    }
    unit = lib.engine.Unit(
        name, "party", hp, ac, 0, {**ZERO, **(saves or {})}, data, lib.engine.brute, {}
    )
    unit.pos = at
    return unit


def party(
    count: int = 5,
    at: collections.abc.Sequence[lib.grid.Square] = ((0, 0),),
    **stats: lib.settings.JsonValue,
) -> list[lib.engine.Unit]:
    """count plain characters in marching order, "Character 1" at the front, standing on the squares
    in at (in order)."""
    at = list(at) + [(0, index) for index in range(len(at), count)]
    return [
        character(f"Character {index + 1}", at[index], **stats) for index in range(count)
    ]


def hero(name: str = "Thun", at: lib.grid.Square = (1, 1)) -> lib.engine.Unit:
    """A character from the level-2 party sheets."""
    unit = lib.engine.party_units(2, [name])[0]
    unit.pos = at
    return unit


def room(
    width: int = 10,
    height: int = 10,
    furniture: Furniture = (),
) -> lib.grid.Grid:
    plan = lib.haunts.box(width, height)
    plan["furniture"] = [
        {"name": piece_name, "lo": lo, "hi": hi} for piece_name, lo, hi in furniture
    ]
    return lib.grid.Grid(plan)


def fight(
    *units: lib.engine.Unit,
    furniture: Furniture = (),
    cls: type[lib.engine.Fight] = lib.engine.Fight,
    **tactics: lib.settings.JsonValue,
) -> lib.engine.Fight:
    return cls(list(units), room(furniture=furniture), tactics, seed=1, log=True)


def d20s(battle: lib.engine.Fight, *rolls: int) -> list[int]:
    """Every d20 from now on comes from rolls, in order (the last one repeats). Returns the
    advantage each was rolled with (1 advantage, -1 disadvantage, 0 neither)."""
    seen: list[int] = []
    left = list(rolls)

    def d20(adv: int = 0) -> int:
        seen.append(adv)
        return left.pop(0) if len(left) > 1 else left[0]

    battle.d20 = d20  # type: ignore[method-assign]
    return seen


def damage(battle: lib.engine.Fight, amount: int) -> list[tuple[str, bool]]:
    """Every damage roll comes out as amount. Returns the (dice, crit) of each roll."""
    seen: list[tuple[str, bool]] = []

    def roll(expr: str, crit: bool = False) -> int:
        seen.append((expr, crit))
        return amount

    battle.roll = roll  # type: ignore[method-assign]
    return seen


def listen(unit: lib.events.Publisher, *messages: str) -> list[tuple[str, lib.events.Data]]:
    """Records each of messages published on unit (a creature, or anything else that publishes),
    with a copy of its data, in the list returned."""
    heard: list[tuple[str, lib.events.Data]] = []

    def recorder(message: str) -> lib.events.Response:
        def record(
            _subscription: lib.events.Subscription,
            _subscriber: lib.events.Subscriber,
            _publisher: lib.events.Publisher,
            _resubscribed: list[lib.events.Subscription],
            data: lib.events.Data,
        ) -> tuple[bool, lib.events.Data]:
            heard.append((message, dict(data)))
            return True, {}
        return record

    unit.subscribe(
        lib.events.Subscription(
            lib.events.Subscriber(), {message: recorder(message) for message in messages}
        )
    )
    return heard

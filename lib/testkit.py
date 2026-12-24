"""Helpers the tests share: small fights to test one rule in, and dice fixed to the rolls a test
wants."""

import lib.engine
import lib.grid
import lib.haunts

ZERO = {"str": 0, "dex": 0, "con": 0, "int": 0, "wis": 0, "cha": 0}


# Accepted until Joseph's refactor (PR #14): a test helper with a keyword per number
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def foe(name="Foe", hp=30, ac=12, at=(5, 5), hit=4, dmg="1d6+2", reach=5, melee=True, init=0, **d):
    """A plain monster with one weapon and +0 saves."""
    data = {
        "weapon": {
            "name": "claw",
            "hit": hit,
            "dmg": dmg,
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
    name="Front", at=(1, 1), hp=30, ac=14, hit=5, dmg="1d8+3", saves=None, speed_sq=6, **d
):
    """A plain party member, belonging to no real party: one melee weapon, +0 saves unless saves
    says otherwise, no class features, spells or potions. Its brain walks up to its target and
    attacks (engine.brute)."""
    sword = {"name": "sword", "hit": hit, "dmg": dmg, "magic": False}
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


def party(count=5, at=((0, 0),), **stats):
    """count plain characters in marching order, "Character 1" at the front, standing on the squares
    in at (in order)."""
    at = list(at) + [(0, index) for index in range(len(at), count)]
    return [
        character(f"Character {index + 1}", tuple(at[index]), **stats) for index in range(count)
    ]


def hero(name="Thun", at=(1, 1)):
    """A character from the level-2 party sheets."""
    unit = lib.engine.party_units(2, [name])[0]
    unit.pos = at
    return unit


def room(width=10, height=10, furniture=()):
    plan = lib.haunts.box(width, height)
    plan["furniture"] = [
        {"name": piece_name, "lo": lo, "hi": hi} for piece_name, lo, hi in furniture
    ]
    return lib.grid.Grid(plan)


def fight(*units, furniture=(), cls=lib.engine.Fight, **tactics):
    return cls(list(units), room(furniture=furniture), tactics, seed=1, log=True)


def d20s(battle, *rolls):
    """Every d20 from now on comes from rolls, in order (the last one repeats). Returns the
    advantage each was rolled with (1 advantage, -1 disadvantage, 0 neither)."""
    seen, left = [], list(rolls)

    def d20(adv=0):
        seen.append(adv)
        return left.pop(0) if len(left) > 1 else left[0]

    battle.d20 = d20
    return seen


def damage(battle, amount):
    """Every damage roll comes out as amount. Returns the (dice, crit) of each roll."""
    seen = []

    def roll(expr, crit=False):
        seen.append((expr, crit))
        return amount

    battle.roll = roll
    return seen

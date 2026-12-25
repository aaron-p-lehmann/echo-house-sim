"""python3 -m pytest gremlins/test_gremlins.py  (the Wine Cellar gremlins: their settings, Magic
Allergy and the swarm it can make)"""

import pytest

import gremlins.gremlins
import lib.engine
import lib.testkit

pytestmark = [pytest.mark.gremishka, pytest.mark.room_27, pytest.mark.present]


def fight(*units: lib.engine.Unit, d6: int = 1) -> gremlins.gremlins.CellarFight:
    """A fight to test one rule in, where every die of any size rolls d6 (the allergy's d6 too)."""
    battle = lib.testkit.fight(*units, cls=gremlins.gremlins.CellarFight)
    assert isinstance(battle, gremlins.gremlins.CellarFight)
    battle.round = 1
    battle.order = list(battle.units)
    battle.rng.randint = lambda low, high: d6  # type: ignore[method-assign,assignment]
    return battle


def gremlin(at: tuple[int, int] = (5, 5), **changes: bool | str) -> lib.engine.Unit:
    """A cellar gremlin from its settings, with changes, as the fight builds it."""
    entry = {"monster": {"inherits": "monsters/cellar_gremlin", "name": "Gremlin", **changes}}
    unit = gremlins.gremlins.gremlin_unit(entry)
    unit.pos = at
    return unit


def swarm(at: tuple[int, int] = (5, 5)) -> lib.engine.Unit:
    unit = gremlins.gremlins.swarm_unit("gremishka_swarm", "Swarm")
    unit.pos = at
    return unit


def test_the_fight_puts_three_gremlins_in_the_back_corner_and_the_party_in_formation() -> None:
    cfg, _ = gremlins.gremlins.setup()
    us, _ = gremlins.gremlins.units(cfg, lib.testkit.party(4))
    assert [unit.pos for unit in us[:4]] == [(5, 12), (5, 13), (4, 12), (4, 13)]
    assert [(unit.name, unit.pos, unit.max) for unit in us[4:]] == [
        ("Gremlin 1", (11, 14), 16),
        ("Gremlin 2", (11, 13), 16),
        ("Gremlin 3", (10, 14), 16),
    ]


def test_a_gremlins_bite_adds_its_force_damage() -> None:
    assert gremlin().data["weapon"]["dmg"] == "1d4+2+1d6"


def test_the_fight_takes_only_gremishkas() -> None:
    with pytest.raises(ValueError, match="no brain for"):
        gremlins.gremlins.gremlin_unit({"monster": {"inherits": "monsters/scarecrow"}})


def test_hold_spells_takes_away_slots_and_cantrips() -> None:
    cfg, tactics = gremlins.gremlins.setup({"hold_spells": True})
    dagger = {"name": "dagger", "hit": 4, "dmg": "1d4+2", "magic": False}
    caster = lib.testkit.character(ranged={"name": "Fire Bolt", "cantrip": True}, melee=dagger)
    caster.res["slots"] = 2
    gremlins.gremlins.units(cfg, [caster])
    assert caster.res["slots"] == 0 and caster.data["ranged"]["name"] == "dagger"
    assert not tactics["faerie_fire"]


@pytest.mark.parametrize(
    ("d6", "caster_hp", "gremlin_hp", "swarmed"),
    [(1, 29, 16, False), (2, 28, 16, False), (3, 30, 16, False), (5, 30, 0, True)],
)
def test_magic_allergy_bursts_feeds_or_explodes(
    d6: int, caster_hp: int, gremlin_hp: int, swarmed: bool
) -> None:
    """1-2: a burst of force at everyone within 30 ft who fails a DC 10 Con save; 3-4: it heals
    (from 15 of 16 HP); 5-6: it's gone, and a swarm takes its square."""
    (caster,) = lib.testkit.party(1, at=[(5, 3)])
    biter = gremlin()
    biter.hp = 15 if d6 == 3 else 16
    battle = fight(caster, biter, d6=d6)
    lib.testkit.d20s(battle, 1)
    battle.on_cast(caster)
    assert (caster.hp, biter.hp) == (caster_hp, gremlin_hp)
    swarms = [unit for unit in battle.units if unit.name == "Swarm from Gremlin"]
    assert bool(swarms) == swarmed
    if swarmed:
        assert swarms[0].pos == (5, 5) and battle.order.index(swarms[0]) == 2


def test_the_allergy_fires_once_a_day_and_only_within_30_ft() -> None:
    (caster,) = lib.testkit.party(1, at=[(0, 0)])
    near, far, without = gremlin((3, 3)), gremlin((9, 9)), gremlin((2, 2), allergy=False)
    battle = fight(caster, near, far, without, d6=3)
    battle.on_cast(caster)
    assert (near.data["allergy_left"], far.data["allergy_left"]) == (False, True)
    near.hp = 10
    battle.on_cast(caster)
    assert near.hp == 10 and not without.data["allergy_left"]


def test_the_swarm_turns_a_spell_attack_on_the_most_hurt_character_once() -> None:
    caster, hurt = lib.testkit.party(2, at=[(5, 3), (4, 4)])
    hurt.hp = 10
    target = swarm()
    battle = fight(caster, hurt, target, d6=4)
    bolt = {"name": "Fire Bolt", "hit": 5, "dmg": "1d10", "melee": False}
    assert not battle.attack(caster, target, bolt)
    assert (hurt.hp, target.hp, target.reacted) == (6, 42, True)
    battle.attack(caster, target, bolt)
    assert hurt.hp == 6  # its reaction is spent


def test_the_swarm_halves_weapon_damage_but_not_spells_and_passes_spell_saves() -> None:
    target = swarm()
    battle = fight(target)
    battle.hurt(target, 10, "Character 1's sword")
    battle.hurt(target, 10, "Magic Missile")
    assert target.hp == 42 - 5 - 10
    assert target.saves["wis"] == target.saves["dex"] == target.saves["cha"] == 30

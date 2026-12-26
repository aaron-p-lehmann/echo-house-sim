"""python3 -m pytest gremlins/test_gremlins.py  (the Wine Cellar gremlins: their settings, Magic
Allergy and the swarm it can make)"""

import pytest

import gremlins.gremlins
import lib.engine
import lib.settings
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


def gremlin(at: tuple[int, int] = (5, 5), **changes: lib.settings.JsonValue) -> lib.engine.Unit:
    """A cellar gremlin from its settings, with changes, as the fight builds it."""
    entry = {"monster": {"inherits": "monsters/cellar_gremlin", "name": "Gremlin", **changes}}
    unit = gremlins.gremlins.gremlin_unit(entry)
    unit.pos = at
    return unit


def swarm(at: tuple[int, int] = (5, 5)) -> lib.engine.Unit:
    unit = gremlins.gremlins.swarm_unit("gremishka_swarm", "Swarm")
    unit.pos = at
    return unit


def test_party_in_formation_and_each_gremlin_on_its_square_or_the_nearest_open_one() -> None:
    """A fight's own formation and gremlins (as changes), in Room 27 (x 4 to 11, y 10 to 14)."""
    def entry(name: str, at: list[int]) -> lib.settings.JsonValue:
        return {
            "monster": {"inherits": "monsters/cellar_gremlin", "name": name},
            "position": {"from": "room", "offset": at},
            "goes_for": "",
            "wakes": 1,
        }
    formation = {"front": [7, 11], "width": 1, "row": [0, 1], "back": [-1, 0]}
    group = {"name": "test", "monsters": [entry("Near", [9, 12, 0]), entry("Late", [6, 11, 0])]}
    cfg, _ = gremlins.gremlins.setup({"party_formation": formation, "groups": [group]})
    us, _ = gremlins.gremlins.units(cfg, lib.testkit.party(2))
    assert [unit.pos for unit in us[:2]] == [(7, 11), (6, 11)]
    # (6, 11) is taken by the second character, so Late takes the nearest open square
    assert [(unit.name, unit.pos) for unit in us[2:]] == [("Near", (9, 12)), ("Late", (5, 10))]


def test_a_gremlins_bite_adds_its_extra_damage() -> None:
    bite = {
        "name": "Bite", "text": "", "kind": "Melee Weapon", "to_hit": 3, "reach": 5, "range": 0,
        "damage": "1d8", "type": "piercing", "extra": "2d4", "extra_type": "acid",
        "half_damage": "", "effect": "", "target": "", "magic": False,
    }
    assert gremlin(actions=[bite]).data["weapon"]["dmg"] == "1d8+2d4"


def test_the_fight_takes_only_gremishkas() -> None:
    with pytest.raises(ValueError, match="no brain for"):
        gremlins.gremlins.gremlin_unit({"monster": {"inherits": "monsters/scarecrow"}})


def caster_with_slots() -> lib.engine.Unit:
    dagger = {"name": "dagger", "hit": 4, "dmg": "1d4+2", "type": "piercing", "magic": False}
    caster = lib.testkit.character(ranged={"name": "Fire Bolt", "cantrip": True}, melee=dagger)
    caster.res["slots"] = 2
    return caster


def test_holding_spells_from_the_start_takes_away_slots_and_cantrips() -> None:
    cfg, tactics = gremlins.gremlins.setup({"hold_spells": "from_start"})
    caster = caster_with_slots()
    gremlins.gremlins.units(cfg, [caster])
    assert caster.res["slots"] == 0 and caster.data["ranged"]["name"] == "dagger"
    assert not tactics["faerie_fire"]


@pytest.mark.parametrize(("hold", "slots_after"), [("never", 2), ("after_first_reaction", 0)])
def test_holding_spells_after_the_first_reaction(hold: str, slots_after: int) -> None:
    """The caster keeps their slots through setup either way, and loses them once a gremlin's
    Magic Allergy goes off only if the party holds its spells after the first reaction."""
    cfg, tactics = gremlins.gremlins.setup({"hold_spells": hold})
    caster = caster_with_slots()
    gremlins.gremlins.units(cfg, [caster])
    assert caster.res["slots"] == 2
    caster.pos = (5, 3)
    battle = fight(caster, gremlin(), d6=3)
    battle.tactics.update(tactics)
    battle.on_cast(caster)
    assert caster.res["slots"] == slots_after
    assert battle.tactics["faerie_fire"] == (hold == "never")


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
    bolt = {"name": "Fire Bolt", "hit": 5, "dmg": "1d10", "type": "fire", "melee": False}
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

"""python3 -m pytest iago/test_iago.py  (Iago as a foe on the grounds: the bigger versions,
Dreadful Aspect's fear, Lay on Hands, smites and going for the casters)"""

import pytest

import iago.iago
import lib.engine
import lib.testkit

pytestmark = [pytest.mark.iago, pytest.mark.grounds, pytest.mark.present]


def fight(*units: lib.engine.Unit) -> iago.iago.IagoFight:
    battle = lib.testkit.fight(*units, cls=iago.iago.IagoFight)
    assert isinstance(battle, iago.iago.IagoFight)
    battle.round = 1
    return battle


def foe_iago(version: str = "level5", at: tuple[int, int] = (5, 5)) -> lib.engine.Unit:
    unit = iago.iago.make_iago(iago.iago.version({"version": version}))
    unit.pos = at
    return unit


@pytest.mark.parametrize(
    ("version", "hp", "hit", "attacks"),
    [
        ("sheet", 39, 5, 1),
        ("kit", 39, 5, 1),
        ("level4", 52, 6, 1),
        ("level5", 65, 7, 2),
        ("standard", 90, 7, 2),
    ],
)
def test_each_version_has_its_hp_axe_and_swings(
    version: str, hp: int, hit: int, attacks: int
) -> None:
    """Each version's HP, axe to-hit bonus and swings a turn."""
    unit = foe_iago(version)
    assert (unit.max, unit.data["weapon"]["hit"], unit.data.get("attacks", 1)) == (hp, hit, attacks)


def test_the_standard_is_level_5_at_90_hp_without_dreadful_aspect() -> None:
    assert iago.iago.SCENE["version"] == "standard"
    unit = foe_iago("standard")
    assert not unit.data.get("aspect_dc") and unit.res["lay"] == 25


def test_an_unknown_version_is_a_clear_error() -> None:
    with pytest.raises(ValueError, match="version: 'level9'"):
        iago.iago.version({"version": "level9"})


def test_dreadful_aspect_frightens_who_fails_and_costs_his_action() -> None:
    near_one, near_two = lib.testkit.party(2, at=[(5, 3), (4, 3)])
    battle = fight(near_one, near_two, foe_iago())
    lib.testkit.d20s(battle, 1)
    assert iago.iago.dreadful_aspect(battle, battle.units[2])
    assert {"frightened"} <= near_one.fx and {"frightened"} <= near_two.fx
    assert not iago.iago.dreadful_aspect(battle, battle.units[2])  # once a fight


def test_dreadful_aspect_waits_for_two_in_range() -> None:
    near, far = lib.testkit.party(2, at=[(5, 3), (0, 9)])
    battle = fight(near, far, foe_iago(at=(9, 0)))
    assert not iago.iago.dreadful_aspect(battle, battle.units[2])


def test_a_frightened_character_cannot_step_closer_to_him() -> None:
    (scared,) = lib.testkit.party(1, at=[(5, 2)])
    him = foe_iago()
    battle = fight(scared, him)
    scared.data["iago_fear"] = {"dc": 13, "until": 11}
    scared.move = 6
    assert not battle.approach(scared, him, 1)
    assert scared.pos == (5, 2)


def test_the_fear_lets_go_only_beyond_30_ft() -> None:
    """Both roll a 20 on the save at the end of their turns; only the one more than 30 ft from
    him gets to make it."""
    close, distant = lib.testkit.party(2, at=[(5, 3), (0, 0)])
    battle = fight(close, distant, foe_iago(at=(5, 9)))
    for unit in (close, distant):
        unit.fx.add("frightened")
        unit.data.update(fear_dc=99, iago_fear={"dc": 13, "until": 11})
        unit.brain = lambda fight, me: None
    lib.testkit.d20s(battle, 20)
    battle.turn(close)
    battle.turn(distant)
    assert "frightened" in close.fx and "frightened" not in distant.fx


def test_lay_on_hands_only_at_40_percent_or_less() -> None:
    him = foe_iago()
    battle = fight(*lib.testkit.party(1), him)
    him.hp = 27  # over 40% of 65
    assert not iago.iago.lay_on_hands(battle, him)
    him.hp = 26
    assert iago.iago.lay_on_hands(battle, him)
    assert (him.hp, him.res["lay"]) == (51, 0)


def test_second_level_smites_go_first() -> None:
    (target,) = lib.testkit.party(1, at=[(5, 4)], hp=200)
    him = foe_iago()
    battle = fight(target, him)
    rolls = lib.testkit.damage(battle, 1)
    for _ in range(3):
        iago.iago.smite(battle, him, target)
    assert [dice for dice, _ in rolls] == ["3d8", "3d8", "2d8"]


def test_going_for_casters_he_walks_past_a_fighter_to_the_caster() -> None:
    fighter, caster = lib.testkit.party(2, at=[(5, 4), (0, 0)])
    caster.data["class"] = "sorcerer"
    him = foe_iago()
    him.data["goes_for"] = "casters"
    battle = fight(fighter, caster, him)
    assert lib.engine.goes_for(battle, him) is caster


@pytest.mark.end_to_end
def test_the_fights_run_for_each_version() -> None:
    for version in iago.iago.VERSIONS:
        result = iago.iago.one_fight({"version": version, "goes_for": "casters"}, seed=2)
        assert result["result"] in ("win", "loss", "timeout")

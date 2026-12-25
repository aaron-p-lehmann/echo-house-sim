"""python3 -m pytest iago/test_iago.py  (Iago as a foe on the grounds: his settings, Dreadful
Aspect's fear, Lay on Hands, smites and going for the casters)"""

import pytest

import iago.iago
import lib.engine
import lib.haunts
import lib.testkit

pytestmark = [pytest.mark.iago, pytest.mark.grounds, pytest.mark.present]


def fight(*units: lib.engine.Unit) -> iago.iago.IagoFight:
    battle = lib.testkit.fight(*units, cls=iago.iago.IagoFight)
    assert isinstance(battle, iago.iago.IagoFight)
    battle.round = 1
    return battle


def foe_iago(at: tuple[int, int] = (5, 5), **changes: int) -> lib.engine.Unit:
    """Iago from his settings, with changes, as the fight builds him."""
    entry = {"monster": {"inherits": "monsters/iago_drastrom", **changes}, "goes_for": ""}
    unit = iago.iago.iago_unit(entry)
    unit.pos = at
    return unit


def test_he_is_level_5_at_90_hp_with_two_swings_and_his_resources() -> None:
    """Joseph, Dec 25: level 5 at 90 HP, without Dreadful Aspect."""
    him = foe_iago()
    assert (him.max, him.data["attacks"], him.data["weapon"]["hit"]) == (90, 2, 7)
    assert him.res["slots"] == 4 and him.res["second_level_slots"] == 2
    assert (him.res["lay"], him.res["aspect"]) == (25, 0)


def test_the_fight_puts_the_party_in_formation_and_iago_at_his_grave() -> None:
    cfg, _ = iago.iago.setup()
    us, ground = iago.iago.units(cfg, lib.testkit.party(4))
    assert [unit.pos for unit in us[:4]] == [(2, 2), (3, 2), (2, 1), (3, 1)]
    assert us[4].pos == (3, 5) and len(ground.cells) == 64  # 8 x 8 squares of open ground


def test_gasping_he_starts_at_half_hp() -> None:
    cfg, _ = iago.iago.setup({"gasping": True})
    him = iago.iago.units(cfg, lib.testkit.party(1))[0][-1]
    assert (him.hp, him.max) == (45, 90)


def test_dreadful_aspect_frightens_who_fails_and_costs_his_action() -> None:
    near_one, near_two = lib.testkit.party(2, at=[(5, 3), (4, 3)])
    him = foe_iago(aspect_dc=13)
    battle = fight(near_one, near_two, him)
    lib.testkit.d20s(battle, 1)
    assert lib.haunts.dreadful_aspect(battle, him)
    assert {"frightened"} <= near_one.fx and {"frightened"} <= near_two.fx
    assert not lib.haunts.dreadful_aspect(battle, him)  # once a fight


def test_dreadful_aspect_waits_for_two_in_range() -> None:
    near, far = lib.testkit.party(2, at=[(5, 3), (0, 9)])
    him = foe_iago(at=(9, 0), aspect_dc=13)
    assert not lib.haunts.dreadful_aspect(fight(near, far, him), him)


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
    him.hp = 37  # over 40% of 90
    assert not lib.haunts.lay_on_hands(battle, him)
    him.hp = 36
    assert lib.haunts.lay_on_hands(battle, him)
    assert (him.hp, him.res["lay"]) == (61, 0)


def test_second_level_smites_go_first() -> None:
    (target,) = lib.testkit.party(1, at=[(5, 4)], hp=200)
    him = foe_iago()
    battle = fight(target, him)
    rolls = lib.testkit.damage(battle, 1)
    for _ in range(3):
        lib.haunts.smite(battle, him, target)
    assert [dice for dice, _ in rolls] == ["3d8", "3d8", "2d8"]


def test_going_for_casters_he_walks_past_a_fighter_to_the_caster() -> None:
    fighter, caster = lib.testkit.party(2, at=[(5, 4), (0, 0)])
    caster.data["class"] = "sorcerer"
    him = foe_iago()
    him.data["goes_for"] = "casters"
    assert lib.engine.goes_for(fight(fighter, caster, him), him) is caster


def test_a_monster_that_isnt_iago_is_refused() -> None:
    with pytest.raises(ValueError, match="no brain for 'Scarecrow'"):
        iago.iago.iago_unit({"monster": {"inherits": "monsters/scarecrow"}, "goes_for": ""})


@pytest.mark.end_to_end
def test_a_whole_fight_runs_against_any_party() -> None:
    result = iago.iago.one_fight(lib.testkit.party(4), {"gasping": True}, seed=2)
    assert result["result"] in ("win", "loss", "timeout")

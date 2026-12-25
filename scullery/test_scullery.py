"""python3 -m pytest scullery/test_scullery.py  (Mother Scullery in the Kitchen: her settings, her
hearth, when she leaves, her cones, and fire resistance from the character sheet)"""

import pytest

import lib.engine
import lib.testkit
import scullery.scullery

pytestmark = [pytest.mark.mother_scullery, pytest.mark.room_10, pytest.mark.present]

HEARTH = (5, 5)


def fight(*units: lib.engine.Unit, flee_at: float = 0.5) -> scullery.scullery.KitchenFight:
    battle = lib.testkit.fight(
        *units, cls=scullery.scullery.KitchenFight, hearth=list(HEARTH), flee_at=flee_at
    )
    assert isinstance(battle, scullery.scullery.KitchenFight)
    battle.round = 1
    return battle


def mother(at: tuple[int, int] = (5, 4)) -> lib.engine.Unit:
    """Mother Scullery from her settings, as the fight builds her."""
    unit = scullery.scullery.scullery_unit(
        {"monster": {"inherits": "monsters/mother_scullery"}, "goes_for": ""}
    )
    unit.pos = at
    return unit


def test_her_stat_block_comes_from_her_settings() -> None:
    her = mother()
    assert (her.max, her.ac, her.data["weapon"]["name"]) == (70, 13, "Hammered Copper Skillet")
    assert (her.data["cinders"]["hit"], her.data["cinders"]["range"]) == (4, 30)


def test_the_fight_puts_the_party_in_the_hall_and_her_beside_the_hearth() -> None:
    cfg, tactics = scullery.scullery.setup()
    us, ground = scullery.scullery.units(cfg, lib.testkit.party(4))
    assert [unit.pos for unit in us[:4]] == [(10, 12), (10, 11), (9, 12), (9, 11)]
    assert us[4].pos == (12, 11) and tactics == {"flee_at": 0.5, "hearth": [12, 12]}
    assert (8, 7) in ground.cells  # the hall outside the kitchen door is part of the ground


@pytest.mark.parametrize(
    "flee_at, hp, leaves", [(0.5, 35, True), (0.5, 36, False), (0.0, 1, False)]
)
def test_she_leaves_up_the_chimney_at_flee_at(flee_at: float, hp: int, leaves: bool) -> None:
    """Joseph, Dec 22: she never fights to the end. At flee_at of her HP or less she's gone, and
    the fight counts as fled; at 0 she fights on."""
    her = mother()
    battle = fight(*lib.testkit.party(1, at=[(5, 3)], hp=200), her, flee_at=flee_at)
    her.hp = hp
    scullery.scullery.scullery(battle, her)
    assert her.gone is leaves
    if leaves:
        battle.check()
        assert battle.result == "fled"


@pytest.mark.parametrize("party_at", [(1, 1), (9, 9), (5, 3)])
def test_she_never_strays_more_than_a_step_from_the_hearth(party_at: tuple[int, int]) -> None:
    her = mother(at=(5, 5))
    battle = fight(*lib.testkit.party(1, at=[party_at], hp=200), her)
    scullery.scullery.scullery(battle, her)
    assert battle.grid.dist(her.pos, HEARTH) <= 1


@pytest.mark.parametrize("resist, taken", [(["fire"], 5), ([], 10)])
def test_fire_resistance_comes_from_the_character_sheet(resist: list[str], taken: int) -> None:
    (target,) = lib.testkit.party(1, at=[(5, 3)], hp=50, resist=resist)
    battle = fight(target, mother())
    battle.hurt(target, 10, "Mother Scullery's Scorching Cinders", magic=True)
    assert target.hp == 50 - taken


def test_scorching_grease_catches_two_in_a_cone_and_knocks_them_prone() -> None:
    near, behind = lib.testkit.party(2, at=[(5, 3), (5, 2)], hp=200)
    her = mother()
    battle = fight(near, behind, her)
    lib.testkit.d20s(battle, 1)
    assert scullery.scullery.try_cones(battle, her, near)
    assert "prone" in near.fx and "prone" in behind.fx and not her.data["grease_ready"]


@pytest.mark.parametrize("who, expected", [("attacker", -1), ("target", 1)])
def test_blinded_attacks_with_disadvantage_and_is_hit_with_advantage(
    who: str, expected: int
) -> None:
    """Soot and Cinder Cloud's blindness: the blinded one's own attacks have disadvantage, and
    attacks against it have advantage."""
    (hero,) = lib.testkit.party(1, at=[(5, 3)], hp=200)
    her = mother()
    battle = fight(hero, her)
    (hero if who == "attacker" else her).fx.add("blinded")
    seen = lib.testkit.d20s(battle, 10)
    battle.attack(hero, her, hero.data["weapon"])
    assert seen[0] == expected


def test_a_monster_that_isnt_her_is_refused() -> None:
    with pytest.raises(ValueError, match="no brain for 'Scarecrow'"):
        scullery.scullery.scullery_unit(
            {"monster": {"inherits": "monsters/scarecrow"}, "goes_for": ""}
        )


@pytest.mark.end_to_end
def test_a_whole_fight_runs_against_any_party() -> None:
    result = scullery.scullery.one_fight(lib.testkit.party(4), seed=2)
    assert result["result"] in ("win", "fled", "loss", "timeout")

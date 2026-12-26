"""Class features from level 3 up (RULES.md section 15).
Run: python3 -m pytest golem/tests/test_features.py"""

import pytest

import golem.golem_sim.settings
import golem.golem_sim.features.artificer
import golem.golem_sim.features.monk
import golem.golem_sim.features.paladin
import golem.golem_sim.features.sorcerer
import golem.golem_sim.fight
import golem.golem_sim.mutations.poppets
import golem.golem_sim.pc
import golem.tests.helpers
import lib.settings

pytestmark = [pytest.mark.golem, pytest.mark.golem_engine, pytest.mark.room_31, pytest.mark.present]

ZONE_INDEX = golem.golem_sim.settings.ZONES.index


# ---------- Thun (monk, Sun Soul) ----------
def test_slow_fall_cuts_fall_damage() -> None:
    # fails the catch, 3d6 = 18 from the shoulders
    fight = golem.tests.helpers.make_fight(
        level=4, rules={"auto_loadout": False}, dice=[1, 1] + [6] * 3
    )
    thun = golem.tests.helpers.pc(fight, "Thun")
    thun.zone = ZONE_INDEX("Shoulders")
    fight.fall(thun, "test")
    assert thun.hp == thun.max_hp  # Slow Fall at level 4 takes off 20
    assert thun.reaction_round == fight.round


def test_slow_fall_once_per_round() -> None:
    fight = golem.tests.helpers.make_fight(
        level=4, rules={"auto_loadout": False}, dice=[1, 1] + [6] * 3 + [1, 1] + [6] * 3
    )
    thun = golem.tests.helpers.pc(fight, "Thun")
    for _ in range(2):
        thun.zone = ZONE_INDEX("Shoulders")
        fight.fall(thun, "test")
    assert thun.hp == thun.max_hp - 18


def test_vertical_movement_still_rolls_but_does_not_fall(monkeypatch: pytest.MonkeyPatch) -> None:
    """Joseph 2026-12-06: Unarmored Movement (9) still rolls to climb; a miss by 5+ spends the
    movement, no fall."""
    fight = golem.tests.helpers.make_fight(level=9, strategies={"Thun": {"role": "climb"}})
    thun = golem.tests.helpers.pc(fight, "Thun")
    calls: list[tuple[object, ...]] = []

    def fake_skill(*args: object) -> int:
        calls.append(args)
        return -10
    monkeypatch.setattr(fight, "skill", fake_skill)
    fight.climber_turn(thun)
    assert calls and thun.up and not thun.prone


def test_checkless_climb_per_character(monkeypatch: pytest.MonkeyPatch) -> None:
    """A character with checkless_climb climbs without a check."""
    fight = golem.tests.helpers.make_fight(
        strategies={"Blaze": {"role": "climb", "checkless_climb": True}}
    )
    blaze = golem.tests.helpers.pc(fight, "Blaze")
    calls: list[tuple[object, ...]] = []

    def fake_skill(*args: object) -> int:
        calls.append(args)
        return 10
    monkeypatch.setattr(fight, "skill", fake_skill)
    fight.climber_turn(blaze)
    assert not calls and blaze.zone is not None


@pytest.mark.parametrize("saved, lost", [(True, 0), (False, 5)])
def test_evasion(saved: bool, lost: int) -> None:
    fight = golem.tests.helpers.make_fight(level=7)
    thun = golem.tests.helpers.pc(fight, "Thun")
    assert fight.dex_half(thun, 10, saved) == lost
    assert fight.dex_half(golem.tests.helpers.pc(fight, "Blaze"), 10, saved) == (5 if saved else 10)


def test_stunning_strike_stuns_on_a_failed_save() -> None:
    """Stunning Strike stuns the golem on a failed Con save and costs a ki point, but not while its
    seals are up, and never the crystal."""
    fight = golem.tests.helpers.make_fight(level=5, dice=[1, 1])  # the golem's Con save: natural 1
    thun = golem.tests.helpers.pc(fight, "Thun")
    ki = thun.ki
    fight.feature(thun, golem.golem_sim.features.monk.Monk).after_hit(thun.data["melee"], "body")
    assert fight.golem_stunned is None and thun.ki == ki  # seals still up: no stun (Joseph)
    fight.seals = {seal: 0 for seal in fight.seals}
    fight.feature(thun, golem.golem_sim.features.monk.Monk).after_hit(thun.data["melee"], "crystal")
    assert fight.golem_stunned is None  # the crystal can't be stunned
    fight.feature(thun, golem.golem_sim.features.monk.Monk).after_hit(thun.data["melee"], "body")
    assert fight.golem_stunned is thun and thun.ki == ki - 1


def test_stunned_golem_does_nothing() -> None:
    fight = golem.tests.helpers.make_fight(level=5, strategies={"Thun": {"role": "climb"}})
    thun = golem.tests.helpers.pc(fight, "Thun")
    thun.zone = ZONE_INDEX("Palm")
    fight.golem_stunned = thun
    fight.round = 2  # a shake-off round
    hp = [character.hp for character in fight.pcs]
    fight.golem_turn()
    assert (
        golem.golem_sim.settings.ZONES[thun.zone] == "Palm"
        and [character.hp for character in fight.pcs] == hp
        and fight.pool == 0
    )


def test_stillness_of_mind() -> None:
    fight = golem.tests.helpers.make_fight(level=7)
    thun = golem.tests.helpers.pc(fight, "Thun")
    thun.frightened = True
    fight.pc_turn(thun)
    assert not thun.frightened


def test_sun_bolt_bonus_spends_ki(monkeypatch: pytest.MonkeyPatch) -> None:
    """Thun's Radiant Sun Bolt as a bonus action spends 1 ki for the extra shots."""
    fight = golem.tests.helpers.make_fight(level=3, strategies={"Thun": {"area": "ceiling"}})
    thun = golem.tests.helpers.pc(fight, "Thun")
    ki = thun.ki
    shots: list[str] = []

    def fake_attack(
        _pc: golem.golem_sim.pc.PC, weapon: lib.settings.JsonObject, _target: str, _adv: int = 0
    ) -> bool:
        shots.append(weapon["name"])
        return False
    monkeypatch.setattr(fight, "weapon_attack", fake_attack)
    fight.hit_target(thun, "palm")
    assert shots == ["Radiant Sun Bolt"] * 3 and thun.ki == ki - 1


# ---------- Blaze (paladin) ----------
def test_extra_attack(monkeypatch: pytest.MonkeyPatch) -> None:
    """At level 5, Blaze swings twice in a turn."""
    fight = golem.tests.helpers.make_fight(level=5)
    blaze = golem.tests.helpers.pc(fight, "Blaze")
    blaze.near = True
    swings: list[str] = []

    def fake_attack(
        _pc: golem.golem_sim.pc.PC, weapon: lib.settings.JsonObject, _target: str, _adv: int = 0
    ) -> bool:
        swings.append(weapon["name"])
        return False
    monkeypatch.setattr(fight, "weapon_attack", fake_attack)
    fight.hit_target(blaze, "knee")
    assert len(swings) == 2


def test_aura_of_protection_needs_shares_area() -> None:
    """Blaze's Aura of Protection adds Blaze's Cha bonus only for characters standing with Blaze
    (shares_area in the open, or the same climbing zone), and nothing once Blaze drops."""
    fight = golem.tests.helpers.make_fight(
        level=6,
        strategies={"Blaze": {"area": "sword", "shares_area": ["Thun"]}, "Thun": {"area": "sword"}},
    )
    blaze, thun, nokka = (
        golem.tests.helpers.pc(fight, "Blaze"),
        golem.tests.helpers.pc(fight, "Thun"),
        golem.tests.helpers.pc(fight, "Nokka"),
    )
    cha = blaze.data["spell_mod"]
    assert fight.aura_bonus(thun) == cha and fight.aura_bonus(blaze) == cha
    assert fight.aura_bonus(nokka) == 0  # in the open, but not standing with Blaze
    thun.covered, thun.near = True, False  # ducks under the ceiling: no longer together
    assert fight.aura_bonus(thun) == 0
    thun.covered, thun.near = False, True
    thun.zone = ZONE_INDEX("Torso")
    assert fight.aura_bonus(thun) == 0
    blaze.zone = ZONE_INDEX("Torso")  # climbing: the same zone counts
    assert fight.aura_bonus(thun) == cha
    blaze.hp = 0
    assert fight.aura_bonus(thun) == 0


def test_aura_of_courage() -> None:
    fight = golem.tests.helpers.make_fight(level=10)
    blaze, thun = golem.tests.helpers.pc(fight, "Blaze"), golem.tests.helpers.pc(fight, "Thun")
    blaze.zone = thun.zone = ZONE_INDEX("Head")
    assert fight.fear_immune(thun)
    assert not golem.tests.helpers.make_fight(level=9).fear_immune(
        golem.tests.helpers.pc(golem.tests.helpers.make_fight(level=9), "Thun")
    )


def test_smite_scales_with_slot() -> None:
    fight = golem.tests.helpers.make_fight(level=9)
    # lowest slot first: 1st level = 2d8
    assert (
        fight.feature(
            golem.tests.helpers.pc(fight, "Blaze"), golem.golem_sim.features.paladin.Paladin
        ).smite_dice()
        == 2
    )


# ---------- G'Norma (bard) ----------
@pytest.mark.parametrize("level, die", [(2, "1d6"), (5, "1d8"), (10, "1d10")])
def test_inspiration_die_grows(level: int, die: str) -> None:
    fight = golem.tests.helpers.make_fight(level=level)
    assert golem.tests.helpers.pc(fight, "G'Norma").data["inspiration_die"] == die


def test_countercharm_gives_advantage_on_fear_saves() -> None:
    """With the poppets out, G'Norma's Countercharm gives a frightened ally advantage on fear
    saves."""
    fight = golem.tests.helpers.make_fight(level=6, fight="golem_first_smash_wicker_poppets")
    gnorma, thun = golem.tests.helpers.pc(fight, "G'Norma"), golem.tests.helpers.pc(fight, "Thun")
    thun.frightened = True
    fight.ground_turn(gnorma)
    assert fight.countercharm_by is gnorma
    pops = next(
        mutation
        for mutation in fight.mutations
        if isinstance(mutation, golem.golem_sim.mutations.poppets.Poppets)
    )
    assert pops.countercharm("frightened", thun) == 1


# ---------- Nokka (artificer) ----------
def test_flash_of_genius_turns_a_near_miss() -> None:
    # 10 + Thun's bonus vs a DC just above it
    fight = golem.tests.helpers.make_fight(level=7, dice=[10, 10])
    thun, nokka = golem.tests.helpers.pc(fight, "Thun"), golem.tests.helpers.pc(fight, "Nokka")
    flash = fight.feature(nokka, golem.golem_sim.features.artificer.Artificer)
    uses = flash.flash_uses
    assert fight.check(thun, 0, 11, "test") >= 0
    assert flash.flash_uses == uses - 1 and nokka.reaction_round == fight.round


# ---------- where characters stand ----------
def test_shares_area_sword_and_open_mix_but_not_the_ceiling() -> None:
    fight = golem.tests.helpers.make_fight(
        strategies={"Blaze": {"area": "sword", "shares_area": ["Nokka"]}, "Nokka": {"area": "open"}}
    )
    assert fight.together(
        golem.tests.helpers.pc(fight, "Blaze"), golem.tests.helpers.pc(fight, "Nokka")
    )
    with pytest.raises(ValueError):
        golem.tests.helpers.make_fight(
            strategies={
                "Blaze": {"area": "sword", "shares_area": ["Nokka"]},
                "Nokka": {"area": "ceiling"},
            }
        )


def test_shares_area_names_other_characters() -> None:
    with pytest.raises(ValueError):
        golem.tests.helpers.make_fight(strategies={"Blaze": {"shares_area": ["Blaze"]}})


GROUP = {
    name: {"area": "open", "shares_area": ["Blaze", "G'Norma", "Nokka"]}
    for name in ("Blaze", "G'Norma", "Nokka")
}
for name in GROUP:
    GROUP[name]["shares_area"] = [other for other in GROUP[name]["shares_area"] if other != name]


@pytest.mark.parametrize("group, sweeps", [(True, True), (False, False)])
def test_three_together_in_the_open_draw_the_sweep(group: bool, sweeps: bool) -> None:
    """With Thun climbing, Blaze, G'Norma and Nokka standing together in the open draw the golem's
    Sweep and are all in its cone; apart, they draw none."""
    strategies = {"Thun": {"role": "climb"}, **(GROUP if group else {})}
    fight = golem.tests.helpers.make_fight(
        strategies=strategies,
        golem_settings={"no_sweep_while_climbing": True},
        rules={"seals": ["palm"]},
    )
    golem.tests.helpers.pc(fight, "Thun").zone = ZONE_INDEX("Shoulders")
    fight.pool = fight.st["legendary_pool"]
    fight.legendary()
    assert (fight.result["sweeps"] == 1) == sweeps
    if sweeps:
        assert {"Blaze", "G'Norma", "Nokka"} <= {character.name for character in fight.cone}


def test_group_under_the_ceiling_is_safe() -> None:
    """The same three standing together under the ceiling draw no Sweep."""
    strategies = {
        "Thun": {"role": "climb"},
        **{name: {**strategy, "area": "ceiling"} for name, strategy in GROUP.items()},
    }
    fight = golem.tests.helpers.make_fight(
        strategies=strategies,
        golem_settings={"no_sweep_while_climbing": True},
        rules={"seals": ["palm"]},
    )
    golem.tests.helpers.pc(fight, "Thun").zone = ZONE_INDEX("Shoulders")
    fight.pool = fight.st["legendary_pool"]
    fight.legendary()
    assert fight.result["sweeps"] == 0


def test_unconscious_characters_dont_draw_the_sweep() -> None:
    """A character at 0 HP standing with the group doesn't count toward drawing the Sweep."""
    strategies = {"Thun": {"role": "climb"}, **GROUP}
    fight = golem.tests.helpers.make_fight(
        strategies=strategies,
        golem_settings={"no_sweep_while_climbing": True},
        rules={"seals": ["palm"]},
    )
    golem.tests.helpers.pc(fight, "Thun").zone = ZONE_INDEX("Shoulders")
    golem.tests.helpers.pc(fight, "Nokka").hp = 0
    fight.pool = fight.st["legendary_pool"]
    fight.legendary()
    assert fight.result["sweeps"] == 0


@pytest.mark.parametrize(
    "blaze, other, inside",
    [
        ("Torso", "Shoulders", True),
        ("Torso", "Legs", True),
        ("Torso", "Head", False),
        ("Palm", "Blade", True),
        ("Head", "Palm", False),
        ("Legs", None, True),
    ],
)
def test_aura_reaches_the_next_climbing_zone(
    blaze: str, other: str | None, inside: bool
) -> None:
    """Blaze's aura reaches a character one climbing zone from Blaze (from the Legs, one on the
    ground), and no further."""
    fight = golem.tests.helpers.make_fight(level=6, strategies={"Thun": {"area": "sword"}})
    blaze_pc, thun_pc = golem.tests.helpers.pc(fight, "Blaze"), golem.tests.helpers.pc(
        fight, "Thun"
    )
    blaze_pc.zone = ZONE_INDEX(blaze)
    thun_pc.zone = None if other is None else ZONE_INDEX(other)
    assert (fight.aura_bonus(thun_pc) > 0) == inside


def test_area_golem_means_climbing() -> None:
    fight = golem.tests.helpers.make_fight(strategies={"Blaze": {"area": "golem"}})
    assert golem.tests.helpers.pc(fight, "Blaze").strategy["role"] == "climb"


# ---------- Iver (sorcerer) ----------
def _iver_fight(
    meta: dict[str, bool],
) -> tuple[golem.golem_sim.fight.Fight, golem.golem_sim.pc.PC]:
    fight = golem.tests.helpers.make_fight(
        party=("Thun", "Blaze", "Iver"),
        level=6,
        rules={"auto_loadout": False},
        strategies={"Thun": {"role": "climb"}, "Blaze": {"stake_backup": True}},
    )
    iver = golem.tests.helpers.pc(fight, "Iver")
    iver.data["spells"], iver.data["metamagic"] = ["haste"], meta
    return fight, iver


def test_twinned_haste_on_climber_and_stake_backup() -> None:
    fight, iver = _iver_fight({"twinned": True})
    sp = iver.sp
    fight.cast_buff(iver)
    assert (
        "haste" in golem.tests.helpers.pc(fight, "Thun").fx
        and "haste" in golem.tests.helpers.pc(fight, "Blaze").fx
    )
    assert iver.sp == sp - 3


def test_quickened_buff_leaves_the_action_for_a_cantrip() -> None:
    fight, iver = _iver_fight({"quickened": True})
    golem.golem_sim.features.sorcerer.Sorcerer(fight, iver).turn_start()
    assert "haste" in golem.tests.helpers.pc(fight, "Thun").fx and fight.bonus_used
    assert not fight.has_spell(iver, "haste")  # no second leveled spell this turn


def test_font_of_magic_makes_a_slot() -> None:
    fight, iver = _iver_fight({})
    iver.slot_levels = {level: 0 for level in iver.slot_levels}
    iver.slots = 0
    golem.golem_sim.features.sorcerer.Sorcerer(fight, iver).turn_start()
    assert iver.slots == 1 and iver.slot_levels[3] == 1 and iver.sp == 1

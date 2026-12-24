"""Class features from level 3 up (RULES.md section 15). Run: ../.venv/bin/pytest"""

import pytest

from golem_sim.settings import ZONES
from golem_sim.features import Artificer, Monk, Paladin
from tests.helpers import make_fight, pc

pytestmark = [pytest.mark.golem, pytest.mark.golem_engine, pytest.mark.room_31, pytest.mark.present]

Z = ZONES.index


# ---------- Thun (monk, Sun Soul) ----------
def test_slow_fall_cuts_fall_damage():
    # fails the catch, 3d6 = 18 from the shoulders
    f = make_fight(level=4, rules={"auto_loadout": False}, dice=[1, 1] + [6] * 3)
    thun = pc(f, "Thun")
    thun.zone = Z("Shoulders")
    f.fall(thun, "test")
    assert thun.hp == thun.max_hp  # Slow Fall at level 4 takes off 20
    assert thun.reaction_round == f.round


def test_slow_fall_once_per_round():
    f = make_fight(level=4, rules={"auto_loadout": False}, dice=[1, 1] + [6] * 3 + [1, 1] + [6] * 3)
    thun = pc(f, "Thun")
    for _ in range(2):
        thun.zone = Z("Shoulders")
        f.fall(thun, "test")
    assert thun.hp == thun.max_hp - 18


def test_vertical_movement_still_rolls_but_does_not_fall():
    # Joseph 2026-12-06: Unarmored Movement (9) still rolls to climb; a miss by 5+ spends the
    # movement, no fall
    f = make_fight(level=9, strategies={"Thun": {"role": "climb"}})
    thun = pc(f, "Thun")
    calls = []
    f.skill = lambda *a, **k: calls.append(a) or -10
    f.climber_turn(thun)
    assert calls and thun.up and not thun.prone


def test_checkless_climb_per_character():
    f = make_fight(strategies={"Blaze": {"role": "climb", "checkless_climb": True}})
    blaze = pc(f, "Blaze")
    calls = []
    f.skill = lambda *a, **k: calls.append(a) or 10
    f.climber_turn(blaze)
    assert not calls and blaze.zone is not None


@pytest.mark.parametrize("saved, lost", [(True, 0), (False, 5)])
def test_evasion(saved, lost):
    f = make_fight(level=7)
    thun = pc(f, "Thun")
    assert f.dex_half(thun, 10, saved) == lost
    assert f.dex_half(pc(f, "Blaze"), 10, saved) == (5 if saved else 10)


def test_stunning_strike_stuns_on_a_failed_save():
    """Stunning Strike stuns the golem on a failed Con save and costs a ki point, but not while its
    seals are up, and never the crystal."""
    f = make_fight(level=5, dice=[1, 1])  # the golem's Con save: natural 1
    thun = pc(f, "Thun")
    ki = thun.ki
    f.feature(thun, Monk).after_hit(thun.d["melee"], "body")
    assert f.golem_stunned is None and thun.ki == ki  # seals still up: no stun (Joseph)
    f.seals = {s: 0 for s in f.seals}
    f.feature(thun, Monk).after_hit(thun.d["melee"], "crystal")
    assert f.golem_stunned is None  # the crystal can't be stunned
    f.feature(thun, Monk).after_hit(thun.d["melee"], "body")
    assert f.golem_stunned is thun and thun.ki == ki - 1


def test_stunned_golem_does_nothing():
    f = make_fight(level=5, strategies={"Thun": {"role": "climb"}})
    thun = pc(f, "Thun")
    thun.zone = Z("Palm")
    f.golem_stunned = thun
    f.round = 2  # a shake-off round
    hp = [p.hp for p in f.pcs]
    f.golem_turn()
    assert ZONES[thun.zone] == "Palm" and [p.hp for p in f.pcs] == hp and f.pool == 0


def test_stillness_of_mind():
    f = make_fight(level=7)
    thun = pc(f, "Thun")
    thun.frightened = True
    f.pc_turn(thun)
    assert not thun.frightened


def test_sun_bolt_bonus_spends_ki():
    f = make_fight(level=3, strategies={"Thun": {"area": "ceiling"}})
    thun = pc(f, "Thun")
    ki = thun.ki
    shots = []
    f.weapon_attack = lambda p, w, t, adv=0: shots.append(w["name"]) or False
    f.hit_target(thun, "palm")
    assert shots == ["Radiant Sun Bolt"] * 3 and thun.ki == ki - 1


# ---------- Blaze (paladin) ----------
def test_extra_attack():
    f = make_fight(level=5)
    blaze = pc(f, "Blaze")
    blaze.near = True
    swings = []
    f.weapon_attack = lambda p, w, t, adv=0: swings.append(w["name"]) or False
    f.hit_target(blaze, "knee")
    assert len(swings) == 2


def test_aura_of_protection_needs_shares_area():
    """Blaze's Aura of Protection adds Blaze's Cha bonus only for characters standing with Blaze
    (shares_area in the open, or the same climbing zone), and nothing once Blaze drops."""
    f = make_fight(
        level=6,
        strategies={"Blaze": {"area": "sword", "shares_area": ["Thun"]}, "Thun": {"area": "sword"}},
    )
    blaze, thun, nokka = pc(f, "Blaze"), pc(f, "Thun"), pc(f, "Nokka")
    cha = blaze.d["spell_mod"]
    assert f.aura_bonus(thun) == cha and f.aura_bonus(blaze) == cha
    assert f.aura_bonus(nokka) == 0  # in the open, but not standing with Blaze
    thun.covered, thun.near = True, False  # ducks under the ceiling: no longer together
    assert f.aura_bonus(thun) == 0
    thun.covered, thun.near = False, True
    thun.zone = Z("Torso")
    assert f.aura_bonus(thun) == 0
    blaze.zone = Z("Torso")  # climbing: the same zone counts
    assert f.aura_bonus(thun) == cha
    blaze.hp = 0
    assert f.aura_bonus(thun) == 0


def test_aura_of_courage():
    f = make_fight(level=10)
    blaze, thun = pc(f, "Blaze"), pc(f, "Thun")
    blaze.zone = thun.zone = Z("Head")
    assert f.fear_immune(thun)
    assert not make_fight(level=9).fear_immune(pc(make_fight(level=9), "Thun"))


def test_smite_scales_with_slot():
    f = make_fight(level=9)
    # lowest slot first: 1st level = 2d8
    assert f.feature(pc(f, "Blaze"), Paladin).smite_dice() == 2


# ---------- G'Norma (bard) ----------
@pytest.mark.parametrize("level, die", [(2, "1d6"), (5, "1d8"), (10, "1d10")])
def test_inspiration_die_grows(level, die):
    f = make_fight(level=level)
    assert pc(f, "G'Norma").d["inspiration_die"] == die


def test_countercharm_gives_advantage_on_fear_saves():
    f = make_fight(level=6, stage="first_smash_wicker_poppets")
    gnorma, thun = pc(f, "G'Norma"), pc(f, "Thun")
    thun.frightened = True
    f.ground_turn(gnorma)
    assert f.countercharm_by is gnorma
    pops = next(m for m in f.mutations if hasattr(m, "countercharm"))
    assert pops.countercharm("frightened", thun) == 1


# ---------- Nokka (artificer) ----------
def test_flash_of_genius_turns_a_near_miss():
    f = make_fight(level=7, dice=[10, 10])  # 10 + Thun's bonus vs a DC just above it
    thun, nokka = pc(f, "Thun"), pc(f, "Nokka")
    flash = f.feature(nokka, Artificer)
    uses = flash.flash_uses
    assert f.check(thun, 0, 11, "test") >= 0
    assert flash.flash_uses == uses - 1 and nokka.reaction_round == f.round


# ---------- where characters stand ----------
def test_shares_area_sword_and_open_mix_but_not_the_ceiling():
    f = make_fight(
        strategies={"Blaze": {"area": "sword", "shares_area": ["Nokka"]}, "Nokka": {"area": "open"}}
    )
    assert f.together(pc(f, "Blaze"), pc(f, "Nokka"))
    with pytest.raises(ValueError):
        make_fight(
            strategies={
                "Blaze": {"area": "sword", "shares_area": ["Nokka"]},
                "Nokka": {"area": "ceiling"},
            }
        )


def test_shares_area_names_other_characters():
    with pytest.raises(ValueError):
        make_fight(strategies={"Blaze": {"shares_area": ["Blaze"]}})


GROUP = {
    n: {"area": "open", "shares_area": ["Blaze", "G'Norma", "Nokka"]}
    for n in ("Blaze", "G'Norma", "Nokka")
}
for n in GROUP:
    GROUP[n]["shares_area"] = [x for x in GROUP[n]["shares_area"] if x != n]


@pytest.mark.parametrize("group, sweeps", [(True, True), (False, False)])
def test_three_together_in_the_open_draw_the_sweep(group, sweeps):
    """With Thun climbing, Blaze, G'Norma and Nokka standing together in the open draw the golem's
    Sweep and are all in its cone; apart, they draw none."""
    strategies = {"Thun": {"role": "climb"}, **(GROUP if group else {})}
    f = make_fight(
        strategies=strategies, golem={"no_sweep_while_climbing": True}, rules={"seals": ["palm"]}
    )
    pc(f, "Thun").zone = Z("Shoulders")
    f.pool = f.st["legendary_pool"]
    f.legendary()
    assert (f.result["sweeps"] == 1) == sweeps
    if sweeps:
        assert {"Blaze", "G'Norma", "Nokka"} <= {p.name for p in f.cone}


def test_group_under_the_ceiling_is_safe():
    """The same three standing together under the ceiling draw no Sweep."""
    strategies = {
        "Thun": {"role": "climb"},
        **{n: {**s, "area": "ceiling"} for n, s in GROUP.items()},
    }
    f = make_fight(
        strategies=strategies, golem={"no_sweep_while_climbing": True}, rules={"seals": ["palm"]}
    )
    pc(f, "Thun").zone = Z("Shoulders")
    f.pool = f.st["legendary_pool"]
    f.legendary()
    assert f.result["sweeps"] == 0


def test_unconscious_characters_dont_draw_the_sweep():
    strategies = {"Thun": {"role": "climb"}, **GROUP}
    f = make_fight(
        strategies=strategies, golem={"no_sweep_while_climbing": True}, rules={"seals": ["palm"]}
    )
    pc(f, "Thun").zone = Z("Shoulders")
    pc(f, "Nokka").hp = 0
    f.pool = f.st["legendary_pool"]
    f.legendary()
    assert f.result["sweeps"] == 0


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
def test_aura_reaches_the_next_climbing_zone(blaze, other, inside):
    """Blaze's aura reaches a character one climbing zone from Blaze (from the Legs, one on the
    ground), and no further."""
    f = make_fight(level=6, strategies={"Thun": {"area": "sword"}})
    b, t = pc(f, "Blaze"), pc(f, "Thun")
    b.zone = Z(blaze)
    t.zone = None if other is None else Z(other)
    assert (f.aura_bonus(t) > 0) == inside


def test_area_golem_means_climbing():
    f = make_fight(strategies={"Blaze": {"area": "golem"}})
    assert pc(f, "Blaze").s["role"] == "climb"


# ---------- Iver (sorcerer) ----------
def _iver_fight(meta):
    f = make_fight(
        party=("Thun", "Blaze", "Iver"),
        level=6,
        rules={"auto_loadout": False},
        strategies={"Thun": {"role": "climb"}, "Blaze": {"stake_backup": True}},
    )
    iver = pc(f, "Iver")
    iver.d["spells"], iver.d["metamagic"] = ["haste"], meta
    return f, iver


def test_twinned_haste_on_climber_and_stake_backup():
    f, iver = _iver_fight({"twinned": True})
    sp = iver.sp
    f.cast_buff(iver)
    assert "haste" in pc(f, "Thun").fx and "haste" in pc(f, "Blaze").fx
    assert iver.sp == sp - 3


def test_quickened_buff_leaves_the_action_for_a_cantrip():
    f, iver = _iver_fight({"quickened": True})
    from golem_sim.features import Sorcerer

    Sorcerer(f, iver).turn_start()
    assert "haste" in pc(f, "Thun").fx and f.bonus_used
    assert not f.has_spell(iver, "haste")  # no second leveled spell this turn


def test_font_of_magic_makes_a_slot():
    f, iver = _iver_fight({})
    iver.slot_levels = {k: 0 for k in iver.slot_levels}
    iver.slots = 0
    from golem_sim.features import Sorcerer

    Sorcerer(f, iver).turn_start()
    assert iver.slots == 1 and iver.slot_levels[3] == 1 and iver.sp == 1

"""Rule tests (RULES.md). Run: ../.venv/bin/pytest"""

import pytest

from golem_sim.settings import CATCH, HEIGHT, HIGH, ZONES, route
from tests.helpers import make_fight, pc

pytestmark = [pytest.mark.golem, pytest.mark.golem_engine, pytest.mark.room_31, pytest.mark.present]

Z = ZONES.index


# ---------- climbing and falls ----------
@pytest.mark.parametrize(
    "start, goal, path",
    [
        (None, "Head", ["Legs", "Torso", "Shoulders", "Head"]),
        ("Palm", "Head", ["Shoulders", "Head"]),
        ("Head", "Blade", ["Shoulders", "Palm", "Blade"]),
        ("Legs", None, [None]),
    ],
)
def test_route(start, goal, path):
    """A climber's route from one zone to another passes through each zone on the way, in order."""
    a = None if start is None else Z(start)
    b = None if goal is None else Z(goal)
    assert [None if z is None else ZONES[z] for z in route(a, b)] == path


@pytest.mark.parametrize("zone", [z for z in ZONES if CATCH[z]])
def test_catch_lands_on_the_highest_option(zone):
    f = make_fight(dice=[20, 20])  # Dex save to catch: natural 20
    thun = pc(f, "Thun")
    thun.zone = Z(zone)
    f.fall(thun, "test")
    assert ZONES[thun.zone] == CATCH[zone][0]
    assert thun.hp == thun.max_hp


@pytest.mark.parametrize("zone", ZONES)
def test_failed_catch_damage_is_1d6_per_10_feet(zone):
    """A failed catch drops the character to the ground prone, taking 1d6 for every 10 ft fallen."""
    dice = HEIGHT[zone] // 10
    # a d20 draws two numbers (for advantage); 1 = fail
    save = [1, 1] if CATCH[zone] else []
    f = make_fight(dice=save + [3] * dice)
    thun = pc(f, "Thun")
    thun.zone = Z(zone)
    f.fall(thun, "test")
    assert thun.zone is None and thun.prone
    assert thun.hp == thun.max_hp - 3 * dice


def test_nokka_flutters_down():
    f = make_fight()
    nokka = pc(f, "Nokka")
    nokka.zone = Z("Shoulders")
    f.fall(nokka, "test")
    assert nokka.zone is None and nokka.hp == nokka.max_hp


# ---------- the palm ----------
@pytest.mark.parametrize("save, lost, prone", [(1, 12, True), (20, 6, False)])
def test_palm_throw(save, lost, prone):
    # 2d6 = 12, then the Dex save
    f = make_fight(strategies={"Thun": {"role": "climb"}}, dice=[6, 6, save, save])
    thun = pc(f, "Thun")
    thun.zone = Z("Palm")
    f.golem_turn()  # round 1: no shake-off in the package
    assert thun.zone is None and thun.prone == prone
    assert thun.hp == thun.max_hp - lost


def test_swat_jumper_is_not_thrown():
    f = make_fight(strategies={"Thun": {"role": "climb"}})
    thun = pc(f, "Thun")
    thun.zone = Z("Palm")
    thun.on_hand = True
    f.golem_turn()
    assert ZONES[thun.zone] == "Palm"


# ---------- the swat ----------
@pytest.mark.parametrize(
    "zone, working, reachable",
    [
        ("Shoulders", "shoulder", False),
        ("Torso", "back", False),
        ("Torso", "chest", True),
        ("Head", "forehead", True),
        ("Shoulders", None, True),  # between seals
    ],
)
def test_swat_reach(zone, working, reachable):
    """The swat can reach a climber working the chest or forehead seal, or passing between seals,
    but not one working the shoulder or back seal."""
    seals = [working] if working else ["palm"]
    f = make_fight(rules={"seals": seals}, strategies={"Thun": {"role": "climb"}})
    thun = pc(f, "Thun")
    thun.zone = Z(zone)
    if working is None:
        thun.zone = Z("Shoulders")  # palm is the goal, he's passing the shoulders
    assert f.swattable(thun) == reachable


# ---------- staggering ----------
def test_twelve_to_the_body_staggers():
    f = make_fight()
    blaze = pc(f, "Blaze")
    f.damage_target(blaze, "body", 11)
    assert not f.sweep_block
    f.damage_target(blaze, "body", 1)
    assert f.sweep_block and f.skip_shake and f.result["staggers"] == 1


def test_staggered_seals_take_double():
    f = make_fight()
    f.sweep_block = True
    thun = pc(f, "Thun")
    thun.zone = Z("Palm")
    f.damage_target(thun, "palm", 5)
    assert f.seals["palm"] == 18 - 10


# ---------- ground damage ----------
@pytest.mark.parametrize("target", [t for t in HIGH if t != "crystal"] + ["knee"])
def test_ground_damage_to_seals(target):
    f = make_fight(rules={"seals": [target]})
    f.damage_target(pc(f, "Nokka"), target, 10)
    assert f.seals[target] == 18 - (5 if target in HIGH else 10)


@pytest.mark.parametrize("seal, expected", [("back", "body"), ("chest", "chest"), ("palm", "palm")])
def test_targets_from_cover(seal, expected):
    f = make_fight(rules={"seals": [seal]}, strategies={"Nokka": {"area": "ceiling"}})
    assert f.pick_target(pc(f, "Nokka")) == expected


# ---------- death ----------
def test_three_hits_while_down_kill():
    f = make_fight()
    g = pc(f, "G'Norma")
    g.hp = 0
    for _ in range(3):
        f.hurt(g, 3, "sweep")
    assert g.dead


# ---------- Booming Blade ----------
@pytest.mark.parametrize(
    "part", ["crystal", "palm", "knee"], ids=["crystal-sweep", "palm-swat", "knee-walk"]
)
def test_booming_blade_triggers(part):
    """A Booming Blade mark on the crystal, palm or knee goes off on a sweep, swat or walk, hurting
    that part and clearing the mark."""
    f = make_fight(rules={"seals": ["palm", "knee"]}, dice=[5])
    thun = pc(f, "Thun")
    thun.bb_mark = part
    thun.zone = Z("Blade")  # a climber: full damage
    if part == "crystal":
        f.seals = {"palm": 0, "knee": 0}
    before = f.target_hp(part)
    f.booming(part)
    assert f.target_hp(part) == before - 5 and thun.bb_mark is None


# ---------- the blood ----------
def test_blood_draw_heals_crystal_at_most_half():
    f = make_fight(stage="first_smash_blood")
    f.seals = {"palm": 0, "forehead": 0}
    f.crystal = 5
    f.mutations[0].heal(40)
    assert f.crystal == 5 + 12  # half of 25, rounded down


def test_blood_web_restrains():
    f = make_fight(stage="first_smash_blood", dice=[1, 1])
    blood = f.mutations[0]
    blood.blood_up = True
    blaze = pc(f, "Blaze")
    blood.pc_turn_start(blaze)
    assert blaze.restrained


# ---------- the mist ----------
@pytest.mark.parametrize(
    "settings, physical_taken", [({}, 5), ({"belladonna": True}, 10), ({"ghostly": False}, 10)]
)
def test_mist_ghostly_resists_physical(settings, physical_taken):
    """While ghostly, the mist golem takes half physical damage, but not with belladonna or with
    ghostly off; magic damage is never halved."""
    f = make_fight(stage="first_smash_mist")
    f.mutations[0].s.update(settings)
    thun = pc(f, "Thun")
    thun.zone = Z("Palm")
    f.damage_target(thun, "palm", 10)
    f.damage_target(thun, "forehead", 0, magic=4)  # magic damage isn't resisted
    assert f.seals["palm"] == 18 - physical_taken
    assert f.seals["forehead"] == 18 - 4


def test_mist_wind_blows_out_of_cover_unless_holding_a_chain():
    """The mist's wind blows characters out of cover on a failed Str save, unless they are holding a
    chain."""
    f = make_fight(
        stage="first_smash_mist",
        strategies={"Nokka": {"area": "ceiling"}, "Blaze": {"area": "ceiling"}},
        dice=[1, 1] * 8,
    )  # every Str save fails
    mist = f.mutations[0]
    mist.s["loose_chain_attacks"] = 0
    blaze = pc(f, "Blaze")
    blaze.holding_chain = True
    f.round = 2
    mist.lair_action()
    assert not pc(f, "Nokka").covered
    assert blaze.covered


@pytest.mark.parametrize(
    "zone, check, stays", [("Palm", 20, True), ("Palm", 1, False), ("Torso", 20, False)]
)
def test_mist_toss(zone, check, stays):
    """The mist's toss: at a seal a climber holds on with a good Acrobatics check, between seals
    they just fall."""
    # at a seal (the palm) an Acrobatics check holds on; between seals (torso) you just fall
    f = make_fight(
        stage="first_smash_mist",
        strategies={"Thun": {"role": "climb"}},
        dice=[check, check] + [1] * 10,
    )
    mist = f.mutations[0]
    mist.s["stone_chance"] = 0
    thun = pc(f, "Thun")
    thun.zone = Z(zone)
    assert mist.legendary()
    assert (thun.zone is not None) == stays


def test_mist_no_toss_while_staggered():
    f = make_fight(stage="first_smash_mist", strategies={"Thun": {"role": "climb"}})
    pc(f, "Thun").zone = Z("Palm")
    f.sweep_block = True
    assert not f.mutations[0].legendary()


# ---------- the stake ----------
def test_only_the_stake_hurts_seals():
    f = make_fight(rules={"stake": True}, strategies={"Thun": {"role": "climb"}})
    thun, blaze = pc(f, "Thun"), pc(f, "Blaze")
    assert thun.has_stake and not blaze.has_stake
    f.damage_target(blaze, "palm", 10)  # from the ground: nothing
    assert f.seals["palm"] == 18
    thun.zone = Z("Palm")
    f.damage_target(thun, "palm", 10)  # the stake, on the golem
    assert f.seals["palm"] == 8
    assert f.pick_target(blaze) == "body"


def test_dropped_stake_is_picked_up():
    f = make_fight(
        rules={"stake": True},
        strategies={"Thun": {"role": "climb"}, "Blaze": {"stake_backup": True, "heal_with": []}},
    )
    thun, blaze = pc(f, "Thun"), pc(f, "Blaze")
    f.hurt(thun, 100 - 80, "test")  # 20 damage: Thun drops (not massive)
    assert not thun.has_stake and f.stake_on_ground == 1
    f.ground_turn(blaze)
    assert blaze.has_stake and blaze.s["role"] == "climb" and f.stake_on_ground == 0


@pytest.mark.parametrize(
    "where, holder_zone, covered, solid",
    [
        ("climber", "Palm", False, True),
        ("climber", None, False, False),
        ("open_or_climber", None, False, True),
        ("open_or_climber", None, True, False),
        ("anywhere", None, True, True),
    ],
)
def test_belladonna_where(where, holder_zone, covered, solid):
    """The belladonna_where setting decides where the belladonna holder must be to make the mist
    solid: on the golem, in the open, or anywhere."""
    f = make_fight(stage="first_smash_mist", strategies={"G'Norma": {"belladonna": True}})
    mist = f.mutations[0]
    mist.s["belladonna_where"] = where
    g = pc(f, "G'Norma")
    g.zone = None if holder_zone is None else Z(holder_zone)
    g.covered = covered
    assert mist.corporeal() == solid


# ---------- the Heart ----------
def test_heart_covering_takes_two_climber_turns_and_escalates():
    """A Heart seal takes two climber hits (rip it off, set the piece); ground fire and thunder do
    nothing. As pieces go in, the broadsword gains +1 to hit at two and catches alight at three."""
    f = make_fight(stage="first_smash_heart", strategies={"Thun": {"role": "climb"}})
    heart = f.mutations[0]
    thun, nokka = pc(f, "Thun"), pc(f, "Nokka")
    thun.zone = Z("Palm")
    f.damage_target(nokka, "palm", 10)  # ground fire: nothing
    f.damage_target(thun, "palm", 0, magic=5)  # thunder: nothing
    assert f.seals["palm"] == 2
    f.damage_target(thun, "palm", 9)  # rip it off
    f.damage_target(thun, "palm", 9)  # set the piece
    assert f.seals["palm"] == 0
    f.seals["forehead"] = 0
    f.seals["extra"] = 0  # three pieces in place
    heart.escalate()
    assert f.st["broadsword"]["hit"] == 6 + 1  # +1 at two pieces
    assert f.st["broadsword"]["dice"] == "2d8+1d6"  # alight at three


def test_heart_bond_takes_all_of_a_crystal_hit():
    f = make_fight(stage="first_smash_heart")
    heart = f.mutations[0]
    g, thun = pc(f, "G'Norma"), pc(f, "Thun")
    heart.bound = g
    f.seals = {"palm": 0, "forehead": 0}
    thun.zone = Z("Blade")
    f.damage_target(thun, "crystal", 7)
    assert g.hp == g.max_hp - 7 and heart.bound is None


def test_heart_fire_rides_on_the_bolt():
    f = make_fight(stage="first_smash_heart")
    f.seals = {"palm": 0, "forehead": 0, "extra": 0}
    f.mutations[0].escalate()
    assert f.st["bolt"]["dice"] == "2d6+1d6"


def test_no_bolt_swings_at_someone_in_reach():
    """With no Crystal Bolt, the golem swings its broadsword at someone in reach when its top threat
    is out of reach."""
    f = make_fight(
        stats={"bolt": None}, strategies={"Blaze": {"area": "sword"}, "Thun": {"role": "climb"}}
    )
    # the top threat is out of reach
    thun = pc(f, "Thun")
    thun.zone = Z("Palm")
    thun.total_dmg = 50
    f.verbose = True
    f.golem_action()
    assert any("Broadsword at Blaze" in line for line in f.log_lines)


@pytest.mark.parametrize("seals_left, uses_bolt", [(1, False), (0, True)])
def test_bolt_after_seals(seals_left, uses_bolt):
    """With bolt_after_seals on, the golem uses its Crystal Bolt only once every seal is broken."""
    f = make_fight(
        stats={"bolt_after_seals": True},
        strategies={"Blaze": {"area": "sword"}, "Thun": {"role": "climb"}},
    )
    f.seals = {"palm": seals_left, "forehead": 0}
    thun = pc(f, "Thun")
    thun.zone = Z("Blade")
    thun.total_dmg = 50
    f.verbose = True
    f.golem_action()
    assert any("Crystal Bolt" in line for line in f.log_lines) == uses_bolt


# ---------- the wicker ----------
def test_wicker_makes_climbing_harder():
    f = make_fight(stage="first_smash_wicker")
    # Joseph: harder checks, not half speed
    assert f.climb_dc_bonus == 2


def test_wicker_burning_sword_and_climber_fire():
    """The wicker's lair action sets it alight: climbers on it take fire at the end of the golem's
    turn and the sword adds 2d6 fire. It stops burning at the start of the next round."""
    f = make_fight(stage="first_smash_wicker", strategies={"Thun": {"role": "climb"}}, dice=[3])
    wicker = f.mutations[0]
    f.round = 2
    assert wicker.lair_action() and wicker.burning()
    thun = pc(f, "Thun")
    thun.zone = Z("Legs")
    wicker.turn_end("golem")
    assert thun.hp == thun.max_hp - 3
    f.rng.queue = [4, 4]  # the sword's 2d6 fire
    blaze = pc(f, "Blaze")
    wicker.sword_hit(blaze, False, False)
    assert blaze.hp == blaze.max_hp - 4  # tiefling: fire resistance halves 8
    f.round = 3
    wicker.round_start()
    assert not wicker.burning()


def test_wicker_cage_and_breaking_it_open():
    """The wicker's legendary action cages its top target, restrained and under cover; an ally's
    damage to the cage frees them and doesn't count toward a stagger."""
    f = make_fight(
        stage="first_smash_wicker", strategies={"Blaze": {"area": "sword"}}, dice=[20, 20]
    )
    wicker = f.mutations[0]
    blaze, nokka = pc(f, "Blaze"), pc(f, "Nokka")
    blaze.total_dmg = 99  # its top target
    assert wicker.legendary()
    assert blaze in wicker.caged and blaze.restrained and blaze.covered
    assert f.pick_target(nokka) == "cage"
    f.damage_target(nokka, "cage", 20)
    assert blaze not in wicker.caged and not blaze.restrained
    assert f.body_dmg == 0  # cage damage isn't stagger damage


# ---------- the poppets ----------
def poppet_fight(**settings):
    f = make_fight(stage="first_smash_wicker_poppets", strategies={"Thun": {"role": "climb"}})
    pops = f.mutations[1]
    pops.s.update(settings)
    pops.lair_action()
    return f, pops


def test_burning_poppet_shields_its_double():
    f, pops = poppet_fight()
    thun = pc(f, "Thun")
    pops.poppets["Thun"].burning = True
    f.rng.queue = [3]  # the poppet's 1d4
    f.burn(thun, 10, "test fire")
    assert thun.hp == thun.max_hp and pops.poppets["Thun"].hp == 40 - 3


def test_fear_only_on_the_double():
    f, pops = poppet_fight()
    g, blaze = pc(f, "G'Norma"), pc(f, "Blaze")
    # hit; 2d4 damage (crit: 4d4); Wis save 1 (fail)
    f.rng.queue = [20, 20, 1, 1, 1, 1, 1, 1]
    pops.claw(pops.poppets["G'Norma"], g)
    assert g.frightened and not g.paralyzed
    f.rng.queue = [20, 20, 1, 1, 1, 1]
    pops.claw(pops.poppets["G'Norma"], blaze)  # not its double
    assert not blaze.frightened


def test_paralysis_option_spares_elves():
    f, pops = poppet_fight(touch_effect="paralyzed", touch_save="con")
    thun = pc(f, "Thun")
    f.rng.queue = [20, 20, 1, 1, 1, 1]
    pops.claw(pops.poppets["Thun"], thun)
    assert not thun.paralyzed


def test_frightened_means_disadvantage_on_climb_checks():
    f, _ = poppet_fight()
    thun = pc(f, "Thun")
    thun.frightened = True
    f.rng.queue = [20, 1]  # disadvantage keeps the 1
    assert f.skill(thun, 12, "climb") < 0


@pytest.mark.parametrize("climb, expect_zone", [(False, None), (True, "Legs")])
def test_poppet_chases_a_climbing_double(climb, expect_zone):
    f, pops = poppet_fight(climb=climb)
    thun = pc(f, "Thun")
    thun.zone = Z("Torso")
    f.rng.queue = [20, 20]  # its climb check
    if climb:
        pops.climb_toward(pops.poppets["Thun"], thun)
    pop = pops.poppets["Thun"]
    assert (ZONES[pop.zone] if pop.zone is not None else None) == expect_zone


def test_ground_character_fights_their_poppet():
    f, pops = poppet_fight()
    assert f.pick_target(pc(f, "Nokka")) == "poppet:Nokka"
    f.damage_target(pc(f, "Nokka"), "poppet:Nokka", 15)
    assert pops.poppets["Nokka"].hp == 25


def test_burning_poppet_keeps_burning_under_the_ceiling():
    """A burning poppet stays alight when it follows its double under the ceiling, but a poppet
    there can't catch fire from the burning golem."""
    f, pops = poppet_fight()
    g = pc(f, "G'Norma")
    g.covered = True
    pop = pops.poppets["G'Norma"]
    pop.burning = True
    pops.lit_by_dm = True
    pops.take_turn()  # follows her under the ceiling
    assert pop.burning
    other = pops.poppets["Nokka"]
    pc(f, "Nokka").covered = True
    f.mutations[0].burning_until = f.round  # the golem is alight
    pops.ignite()
    assert not other.burning  # can't catch fire under the ceiling


def test_flyers_hover_over_the_blood():
    f = make_fight(stage="first_smash_blood")
    blood = f.mutations[0]
    assert not blood.in_blood(pc(f, "Nokka")) and blood.in_blood(pc(f, "Blaze"))


@pytest.mark.parametrize("still_there", [True, False])
def test_new_blood_keeps_a_found_seal_only_while_the_climber_is_there(still_there):
    f = make_fight(stage="first_smash_blood", strategies={"Thun": {"role": "climb"}})
    thun = pc(f, "Thun")
    thun.found = {"palm"}
    thun.zone = Z("Palm") if still_there else Z("Torso")
    f.round = 2
    f.mutations[0].lair_action()
    assert (thun.found == {"palm"}) == still_there


def test_blood_draw_heals_only_the_crystal():
    f = make_fight(stage="first_smash_blood")
    blood = f.mutations[0]
    f.crystal = 10
    f.seals["palm"] = 5
    blood.heal(30)
    assert f.seals["palm"] == 5 and f.crystal > 10


def test_spotter_flies_up_and_marks_the_climbers_seal():
    """In the obscuring blood, a spotter flies up and marks the climber's goal seal, so it's no
    longer hidden from them."""
    f = make_fight(
        stage="first_smash_blood", strategies={"Thun": {"role": "climb"}, "Nokka": {"role": "spot"}}
    )
    nokka, blood = pc(f, "Nokka"), f.mutations[0]
    blood.obscured = True
    goal = f.goal(pc(f, "Thun"))[1]
    turns = 0
    while goal not in blood.marked:
        assert blood.spot_turn(nokka)
        turns += 1
    assert turns >= 1 and not blood.hidden(pc(f, "Thun"), goal)


@pytest.mark.parametrize("roll, found_now", [(20, True), (1, False)])
def test_find_seal_check(roll, found_now):
    """With find_seal_cost set to a check, a climber finds a hidden seal either way, but hits it the
    same turn only on a passing check."""
    f = make_fight(
        stage="first_smash_blood",
        strategies={"Thun": {"role": "climb"}},
        rules={"seals": ["palm"]},
        dice=[roll, roll],
    )
    blood = f.mutations[0]
    blood.s["find_seal_cost"] = "check"
    blood.obscured = True
    thun = pc(f, "Thun")
    thun.zone = Z("Palm")
    f.bonus_used = False
    hits = []
    f.damage_target = lambda *a, **k: hits.append(a[1])
    f.hit_target(thun, "palm", climber=True)
    assert "palm" in thun.found and bool(hits) == found_now


def test_faerie_fire_reveals_its_seal_when_on():
    f = make_fight(stage="first_smash_blood")
    blood = f.mutations[0]
    blood.obscured, f.faerie_fire, f.ff_target = True, "Nokka", "palm"
    thun = pc(f, "Thun")
    assert blood.hidden(thun, "palm")
    blood.s["faerie_fire_reveals"] = True
    assert not blood.hidden(thun, "palm") and blood.hidden(thun, "forehead")


# ---------- roles and moves ----------
def test_stage_strategies_are_defaults_the_scenario_overrides():
    """A stage's strategies are defaults: a scenario's own strategy settings override them, and the
    rest are kept."""
    import json
    from golem_sim import settings

    stage = {
        "name": "t",
        "extends": "first_smash",
        "strategies": {"Nokka": {"role": "debuff", "cover_at": 5}},
    }
    (settings.Path(settings.__file__).parent.parent / "golems" / "_test_stage.json").write_text(
        json.dumps(stage)
    )
    try:
        f = make_fight(stage="_test_stage", strategies={"Nokka": {"cover_at": 9}})
        nokka = pc(f, "Nokka")
        assert nokka.s["role"] == "debuff" and nokka.s["cover_at"] == 9
    finally:
        (settings.Path(settings.__file__).parent.parent / "golems" / "_test_stage.json").unlink()


def test_own_move_list():
    f = make_fight(strategies={"Nokka": {"moves": ["faerie_fire", "attack"]}})
    nokka = pc(f, "Nokka")
    casts = []
    f.cast_on_golem = lambda p, spell, b: casts.append(spell)
    from golem_sim.moves import run_moves

    run_moves(f, nokka)
    assert casts == ["faerie_fire"]


def test_unknown_move_is_an_error():
    with pytest.raises(ValueError):
        make_fight(strategies={"Nokka": {"moves": ["fireball"]}})


@pytest.mark.parametrize(
    "strategy, spells", [({"role": "debuff"}, ["faerie_fire"]), ({"tactics": ["attack"]}, [])]
)
def test_debuff_tactic_casts_attack_only_does_not(strategy, spells):
    f = make_fight(strategies={"Nokka": strategy})
    casts = []
    f.cast_on_golem = lambda p, spell, b: casts.append(spell)
    f.hit_target = lambda *a, **k: None
    f.pc_turn(pc(f, "Nokka"))
    assert casts == spells


# ---------- heal_low ----------
def test_heal_low_lowest_first_then_nearest_with_a_potion():
    """heal_low gives a potion to the most wounded ally, the nearest first among equals, and the
    dying come first however far away."""
    f = make_fight(
        strategies={n: {"area": "sword", "cover_at": 9} for n in ("Blaze", "G'Norma", "Nokka")}
        | {"Blaze": {"area": "sword", "cover_at": 9, "shares_area": ["Nokka"]}}
    )
    blaze, gnorma, nokka = pc(f, "Blaze"), pc(f, "G'Norma"), pc(f, "Nokka")
    gnorma.hp, nokka.hp = 8, 8  # equally wounded; Nokka stands with Blaze
    potions = blaze.potions
    from golem_sim.healing import heal_low

    assert heal_low(f, blaze) and blaze.potions == potions - 1 and nokka.hp > 8 and gnorma.hp == 8
    gnorma.hp = 0  # the dying come first, however far
    assert heal_low(f, blaze) and gnorma.hp > 0


def test_heal_low_ground_does_not_reach_climbers():
    f = make_fight(strategies={"Thun": {"role": "climb"}})
    thun = pc(f, "Thun")
    thun.zone = Z("Torso")
    thun.hp = 1
    from golem_sim.healing import heal_low

    assert not heal_low(f, pc(f, "Blaze")) and thun.hp == 1


def test_heal_low_uses_healing_word_as_a_bonus_action_when_out_of_potions():
    """heal_low falls back to Healing Word as a bonus action when the healer has no potions left."""
    f = make_fight(level=5, strategies={"G'Norma": {"heal_with": ["potion", "healing_word"]}})
    gnorma = pc(f, "G'Norma")
    gnorma.potions = 0
    if "healing_word" not in gnorma.d.get("spells", []):
        gnorma.d = {**gnorma.d, "spells": gnorma.d.get("spells", []) + ["healing_word"]}
    blaze = pc(f, "Blaze")
    blaze.hp = 0
    f.bonus_used = False
    from golem_sim.healing import heal_low

    assert heal_low(f, gnorma) is False and blaze.hp > 0 and f.bonus_used


# ---------- retreat and rescue ----------
def test_no_retreat_while_someone_can_heal():
    f = make_fight(rules={"retreat_when_down": 2})
    for n in ("Blaze", "Nokka"):
        pc(f, n).hp = 0
    assert not f.should_retreat()  # potions are still around
    for p in f.pcs:
        p.potions, p.slots, p.loh = 0, 0, 0
    assert f.should_retreat()


def test_an_ally_uses_the_downed_characters_own_potion():
    f = make_fight()
    blaze, gnorma = pc(f, "Blaze"), pc(f, "G'Norma")
    blaze.hp = 0
    from golem_sim.healing import by_potion

    assert (
        by_potion(f, gnorma, blaze) and blaze.potions == 0 and gnorma.potions == 1 and blaze.hp > 0
    )


def test_climber_comes_down_when_nobody_on_the_ground_can_heal():
    """A climber comes down to heal a downed ally when nobody on the ground can heal."""
    f = make_fight(strategies={"Thun": {"role": "climb"}}, dice=[20, 20] * 4)
    thun = pc(f, "Thun")
    thun.zone = Z("Legs")
    for p in f.pcs:
        if p is not thun:
            p.potions, p.slots, p.loh = 0, 0, 0
    blaze = pc(f, "Blaze")
    blaze.hp = 0
    from golem_sim.healing import rescue

    assert rescue(f, thun) and thun.zone is None and blaze.hp > 0


def test_palm_grabs_then_throws_next_turn():
    """With palm_grabs on, the palm grabs and restrains a climber on one turn and throws them off on
    the next."""
    f = make_fight(
        strategies={"Thun": {"role": "climb"}},
        stats={"palm_grabs": True, "palm_crush": "1d4", "palm_throw": "2d6"},
    )
    thun = pc(f, "Thun")
    thun.zone = Z("Palm")
    f.golem_turn()
    assert thun.restrained and thun.palm_held and ZONES[thun.zone] == "Palm"
    f.round = 2
    f.golem_turn()
    assert thun.zone is None and not thun.palm_held and not thun.restrained


@pytest.mark.parametrize("ruling, bonus", [(True, True), (False, False)])
def test_booming_blade_bonus_strike_ruling(ruling, bonus):
    """With booming_blade_bonus_strike on, Thun keeps his Martial Arts strike after attacking with
    Booming Blade."""
    # Joseph: Thun's attack is the spell's somatic component, so he keeps his Martial Arts strike
    f = make_fight(strategies={"Thun": {"booming_blade": True}}, rules={"seals": ["palm", "knee"]})
    thun = pc(f, "Thun")
    thun.near = True
    thun.d = {**thun.d, "booming_blade_bonus_strike": ruling}
    calls = []
    f.weapon_attack = lambda *a: True
    f.first = lambda p, hook, *a: calls.append(hook)
    f.hit_target(thun, "knee")
    assert thun.bb_mark == "knee" and (calls == ["after_attack"]) == bonus

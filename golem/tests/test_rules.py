"""Rule tests (RULES.md). Run: python3 -m pytest golem/tests/test_rules.py"""

import pytest

import golem.golem_sim.settings
import golem.golem_sim.fight
import golem.golem_sim.healing
import golem.golem_sim.moves
import golem.golem_sim.mutations.blood_mutation
import golem.golem_sim.mutations.heart_mutation
import golem.golem_sim.mutations.mist_mutation
import golem.golem_sim.mutations.poppets
import golem.golem_sim.mutations.wicker_mutation
import golem.tests.helpers
import lib.events
import lib.settings
import lib.testkit

pytestmark = [pytest.mark.golem, pytest.mark.golem_engine, pytest.mark.room_31, pytest.mark.present]

ZONE_INDEX = golem.golem_sim.settings.ZONES.index
BLOOD = golem.golem_sim.mutations.blood_mutation.BloodMutation
HEART = golem.golem_sim.mutations.heart_mutation.HeartMutation
MIST = golem.golem_sim.mutations.mist_mutation.MistMutation
POPPETS = golem.golem_sim.mutations.poppets.Poppets
WICKER = golem.golem_sim.mutations.wicker_mutation.WickerMutation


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
def test_route(start: str | None, goal: str | None, path: list[str | None]) -> None:
    """A climber's route from one zone to another passes through each zone on the way, in order."""
    start_zone = None if start is None else ZONE_INDEX(start)
    goal_zone = None if goal is None else ZONE_INDEX(goal)
    assert [
        None if zone is None else golem.golem_sim.settings.ZONES[zone]
        for zone in golem.golem_sim.settings.route(start_zone, goal_zone)
    ] == path


@pytest.mark.parametrize(
    "zone",
    [zone for zone in golem.golem_sim.settings.ZONES if golem.golem_sim.settings.CATCH[zone]],
)
def test_catch_lands_on_the_highest_option(zone: str) -> None:
    """A falling character who makes the catch lands on the first (highest) zone they can catch,
    unhurt."""
    fight = golem.tests.helpers.make_fight(dice=[20, 20])  # Dex save to catch: natural 20
    thun = golem.tests.helpers.pc(fight, "Thun")
    thun.zone = ZONE_INDEX(zone)
    fight.fall(thun, "test")
    assert golem.golem_sim.settings.ZONES[thun.zone] == golem.golem_sim.settings.CATCH[zone][0]
    assert thun.hp == thun.max_hp


@pytest.mark.parametrize("zone", golem.golem_sim.settings.ZONES)
def test_failed_catch_damage_is_1d6_per_10_feet(zone: str) -> None:
    """A failed catch drops the character to the ground prone, taking 1d6 for every 10 ft fallen."""
    dice = golem.golem_sim.settings.HEIGHT[zone] // 10
    # a d20 draws two numbers (for advantage); 1 = fail
    save = [1, 1] if golem.golem_sim.settings.CATCH[zone] else []
    fight = golem.tests.helpers.make_fight(dice=save + [3] * dice)
    thun = golem.tests.helpers.pc(fight, "Thun")
    thun.zone = ZONE_INDEX(zone)
    fight.fall(thun, "test")
    assert thun.zone is None and thun.prone
    assert thun.hp == thun.max_hp - 3 * dice


def test_nokka_flutters_down() -> None:
    fight = golem.tests.helpers.make_fight()
    nokka = golem.tests.helpers.pc(fight, "Nokka")
    nokka.zone = ZONE_INDEX("Shoulders")
    fight.fall(nokka, "test")
    assert nokka.zone is None and nokka.hp == nokka.max_hp


def test_a_fall_is_published_then_the_move_to_the_ground() -> None:
    """A climber's fall goes out as "fall", then the change of zone as "moved"."""
    fight = golem.tests.helpers.make_fight()
    nokka = golem.tests.helpers.pc(fight, "Nokka")
    nokka.zone = ZONE_INDEX("Shoulders")
    heard = lib.testkit.listen(nokka, "fall", "moved")
    fight.fall(nokka, "test")
    assert heard == [
        ("fall", {"why": "test"}),
        ("moved", {"from": ZONE_INDEX("Shoulders"), "to": None}),
    ]


def test_damage_to_the_golem_is_published_and_a_subscriber_can_change_it() -> None:
    """Damage to the golem goes out as "damage" first, and a subscriber that halves it halves
    what the body takes."""
    fight = golem.tests.helpers.make_fight()
    blaze = golem.tests.helpers.pc(fight, "Blaze")

    def halve(
        _subscription: lib.events.Subscription,
        _subscriber: lib.events.Subscriber,
        _publisher: lib.events.Publisher,
        _resubscribed: list[lib.events.Subscription],
        data: lib.events.Data,
    ) -> tuple[bool, lib.events.Data]:
        data["amount"] //= 2
        return True, {}

    fight.monster.subscribe(lib.events.Subscription(lib.events.Subscriber(), {"damage": halve}))
    fight.damage_target(blaze, "body", 10)
    assert fight.body_dmg == 5


# ---------- the palm ----------
@pytest.mark.parametrize("save, lost, prone", [(1, 12, True), (20, 6, False)])
def test_palm_throw(save: int, lost: int, prone: bool) -> None:
    """The palm throws a climber off for 2d6 (12 here); a made Dex save halves it and keeps them
    standing."""
    fight = golem.tests.helpers.make_fight(
        strategies={"Thun": {"role": "climb"}}, dice=[6, 6, save, save]
    )
    thun = golem.tests.helpers.pc(fight, "Thun")
    thun.zone = ZONE_INDEX("Palm")
    fight.golem_turn()  # round 1: no shake-off in the package
    assert thun.zone is None and thun.prone == prone
    assert thun.hp == thun.max_hp - lost


def test_swat_jumper_is_not_thrown() -> None:
    fight = golem.tests.helpers.make_fight(strategies={"Thun": {"role": "climb"}})
    thun = golem.tests.helpers.pc(fight, "Thun")
    thun.zone = ZONE_INDEX("Palm")
    thun.on_hand = True
    fight.golem_turn()
    assert golem.golem_sim.settings.ZONES[thun.zone] == "Palm"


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
def test_swat_reach(zone: str, working: str | None, reachable: bool) -> None:
    """The swat can reach a climber working the chest or forehead seal, or passing between seals,
    but not one working the shoulder or back seal."""
    seals = [working] if working else ["palm"]
    fight = golem.tests.helpers.make_fight(
        rules={"seals": seals}, strategies={"Thun": {"role": "climb"}}
    )
    thun = golem.tests.helpers.pc(fight, "Thun")
    thun.zone = ZONE_INDEX(zone)
    if working is None:
        thun.zone = ZONE_INDEX("Shoulders")  # palm is the goal, he's passing the shoulders
    assert fight.swattable(thun) == reachable


# ---------- staggering ----------
def test_twelve_to_the_body_staggers() -> None:
    fight = golem.tests.helpers.make_fight()
    blaze = golem.tests.helpers.pc(fight, "Blaze")
    fight.damage_target(blaze, "body", 11)
    assert not fight.sweep_block
    fight.damage_target(blaze, "body", 1)
    assert fight.sweep_block and fight.skip_shake and fight.result["staggers"] == 1


def test_staggered_seals_take_double() -> None:
    fight = golem.tests.helpers.make_fight()
    fight.sweep_block = True
    thun = golem.tests.helpers.pc(fight, "Thun")
    thun.zone = ZONE_INDEX("Palm")
    fight.damage_target(thun, "palm", 5)
    assert fight.seals["palm"] == 18 - 10


# ---------- ground damage ----------
@pytest.mark.parametrize(
    "target", [target for target in golem.golem_sim.settings.HIGH if target != "crystal"] + ["knee"]
)
def test_ground_damage_to_seals(target: str) -> None:
    fight = golem.tests.helpers.make_fight(rules={"seals": [target]})
    fight.damage_target(golem.tests.helpers.pc(fight, "Nokka"), target, 10)
    assert fight.seals[target] == 18 - (5 if target in golem.golem_sim.settings.HIGH else 10)


@pytest.mark.parametrize("seal, expected", [("back", "body"), ("chest", "chest"), ("palm", "palm")])
def test_targets_from_cover(seal: str, expected: str) -> None:
    fight = golem.tests.helpers.make_fight(
        rules={"seals": [seal]}, strategies={"Nokka": {"area": "ceiling"}}
    )
    assert fight.pick_target(golem.tests.helpers.pc(fight, "Nokka")) == expected


# ---------- death ----------
def test_three_hits_while_down_kill() -> None:
    fight = golem.tests.helpers.make_fight()
    gnorma = golem.tests.helpers.pc(fight, "G'Norma")
    gnorma.hp = 0
    for _ in range(3):
        fight.hurt(gnorma, 3, "sweep")
    assert gnorma.dead


# ---------- Booming Blade ----------
@pytest.mark.parametrize(
    "part", ["crystal", "palm", "knee"], ids=["crystal-sweep", "palm-swat", "knee-walk"]
)
def test_booming_blade_triggers(part: str) -> None:
    """A Booming Blade mark on the crystal, palm or knee goes off on a sweep, swat or walk, hurting
    that part and clearing the mark."""
    fight = golem.tests.helpers.make_fight(rules={"seals": ["palm", "knee"]}, dice=[5])
    thun = golem.tests.helpers.pc(fight, "Thun")
    thun.bb_mark = part
    thun.zone = ZONE_INDEX("Blade")  # a climber: full damage
    if part == "crystal":
        fight.seals = {"palm": 0, "knee": 0}
    before = fight.target_hp(part)
    fight.booming(part)
    assert fight.target_hp(part) == before - 5 and thun.bb_mark is None


# ---------- the blood ----------
def test_blood_draw_heals_crystal_at_most_half() -> None:
    fight = golem.tests.helpers.make_fight(fight="golem_first_smash_blood")
    fight.seals = {"palm": 0, "forehead": 0}
    fight.crystal = 5
    golem.tests.helpers.mutation(fight, 0, BLOOD).heal(40)
    assert fight.crystal == 5 + 12  # half of 25, rounded down


def test_blood_web_restrains() -> None:
    fight = golem.tests.helpers.make_fight(fight="golem_first_smash_blood", dice=[1, 1])
    blood = golem.tests.helpers.mutation(fight, 0, BLOOD)
    blood.blood_up = True
    blaze = golem.tests.helpers.pc(fight, "Blaze")
    blood.pc_turn_start(blaze)
    assert blaze.restrained


# ---------- the mist ----------
@pytest.mark.parametrize(
    "settings, physical_taken", [({}, 5), ({"belladonna": True}, 10), ({"ghostly": False}, 10)]
)
def test_mist_ghostly_resists_physical(
    settings: lib.settings.JsonObject, physical_taken: int
) -> None:
    """While ghostly, the mist golem takes half physical damage, but not with belladonna or with
    ghostly off; magic damage is never halved."""
    fight = golem.tests.helpers.make_fight(fight="golem_first_smash_mist")
    fight.mutations[0].settings.update(settings)
    thun = golem.tests.helpers.pc(fight, "Thun")
    thun.zone = ZONE_INDEX("Palm")
    fight.damage_target(thun, "palm", 10)
    fight.damage_target(thun, "forehead", 0, magic=4)  # magic damage isn't resisted
    assert fight.seals["palm"] == 18 - physical_taken
    assert fight.seals["forehead"] == 18 - 4


def test_mist_wind_blows_out_of_cover_unless_holding_a_chain() -> None:
    """The mist's wind blows characters out of cover on a failed Str save, unless they are holding a
    chain."""
    fight = golem.tests.helpers.make_fight(
        fight="golem_first_smash_mist",
        strategies={"Nokka": {"area": "ceiling"}, "Blaze": {"area": "ceiling"}},
        dice=[1, 1] * 8,
    )  # every Str save fails
    mist = golem.tests.helpers.mutation(fight, 0, MIST)
    mist.settings["loose_chain_attacks"] = 0
    blaze = golem.tests.helpers.pc(fight, "Blaze")
    blaze.holding_chain = True
    fight.round = 2
    mist.lair_action()
    assert not golem.tests.helpers.pc(fight, "Nokka").covered
    assert blaze.covered


@pytest.mark.parametrize(
    "zone, check, stays", [("Palm", 20, True), ("Palm", 1, False), ("Torso", 20, False)]
)
def test_mist_toss(zone: str, check: int, stays: bool) -> None:
    """The mist's toss: at a seal a climber holds on with a good Acrobatics check, between seals
    they just fall."""
    # at a seal (the palm) an Acrobatics check holds on; between seals (torso) you just fall
    fight = golem.tests.helpers.make_fight(
        fight="golem_first_smash_mist",
        strategies={"Thun": {"role": "climb"}},
        dice=[check, check] + [1] * 10,
    )
    mist = golem.tests.helpers.mutation(fight, 0, MIST)
    mist.settings["stone_chance"] = 0
    thun = golem.tests.helpers.pc(fight, "Thun")
    thun.zone = ZONE_INDEX(zone)
    assert mist.legendary()
    assert (thun.zone is not None) == stays


def test_mist_no_toss_while_staggered() -> None:
    fight = golem.tests.helpers.make_fight(
        fight="golem_first_smash_mist", strategies={"Thun": {"role": "climb"}}
    )
    golem.tests.helpers.pc(fight, "Thun").zone = ZONE_INDEX("Palm")
    fight.sweep_block = True
    assert not fight.mutations[0].legendary()


# ---------- the stake ----------
def test_only_the_stake_hurts_seals() -> None:
    """With the stake rule on, only the stake bearer, on the golem, damages a seal; anyone else aims
    at the body."""
    fight = golem.tests.helpers.make_fight(
        rules={"stake": True}, strategies={"Thun": {"role": "climb"}}
    )
    thun, blaze = golem.tests.helpers.pc(fight, "Thun"), golem.tests.helpers.pc(fight, "Blaze")
    assert thun.has_stake and not blaze.has_stake
    fight.damage_target(blaze, "palm", 10)  # from the ground: nothing
    assert fight.seals["palm"] == 18
    thun.zone = ZONE_INDEX("Palm")
    fight.damage_target(thun, "palm", 10)  # the stake, on the golem
    assert fight.seals["palm"] == 8
    assert fight.pick_target(blaze) == "body"


def test_dropped_stake_is_picked_up() -> None:
    fight = golem.tests.helpers.make_fight(
        rules={"stake": True},
        strategies={"Thun": {"role": "climb"}, "Blaze": {"stake_backup": True, "heal_with": []}},
    )
    thun, blaze = golem.tests.helpers.pc(fight, "Thun"), golem.tests.helpers.pc(fight, "Blaze")
    fight.hurt(thun, 100 - 80, "test")  # 20 damage: Thun drops (not massive)
    assert not thun.has_stake and fight.stake_on_ground == 1
    fight.ground_turn(blaze)
    assert blaze.has_stake and blaze.strategy["role"] == "climb" and fight.stake_on_ground == 0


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
def test_belladonna_where(
    where: str, holder_zone: str | None, covered: bool, solid: bool
) -> None:
    """The belladonna_where setting decides where the belladonna holder must be to make the mist
    solid: on the golem, in the open, or anywhere."""
    fight = golem.tests.helpers.make_fight(
        fight="golem_first_smash_mist", strategies={"G'Norma": {"belladonna": True}}
    )
    mist = golem.tests.helpers.mutation(fight, 0, MIST)
    mist.settings["belladonna_where"] = where
    gnorma = golem.tests.helpers.pc(fight, "G'Norma")
    gnorma.zone = None if holder_zone is None else ZONE_INDEX(holder_zone)
    gnorma.covered = covered
    assert mist.corporeal() == solid


# ---------- the Heart ----------
def test_heart_covering_takes_two_climber_turns_and_escalates() -> None:
    """A Heart seal takes two climber hits (rip it off, set the piece); ground fire and thunder do
    nothing. As pieces go in, the broadsword gains +1 to hit at two and catches alight at three."""
    fight = golem.tests.helpers.make_fight(
        fight="golem_first_smash_heart", strategies={"Thun": {"role": "climb"}}
    )
    heart = golem.tests.helpers.mutation(fight, 0, HEART)
    thun, nokka = golem.tests.helpers.pc(fight, "Thun"), golem.tests.helpers.pc(fight, "Nokka")
    thun.zone = ZONE_INDEX("Palm")
    fight.damage_target(nokka, "palm", 10)  # ground fire: nothing
    fight.damage_target(thun, "palm", 0, magic=5)  # thunder: nothing
    assert fight.seals["palm"] == 2
    fight.damage_target(thun, "palm", 9)  # rip it off
    fight.damage_target(thun, "palm", 9)  # set the piece
    assert fight.seals["palm"] == 0
    fight.seals["forehead"] = 0
    fight.seals["extra"] = 0  # three pieces in place
    heart.escalate()
    assert fight.st["broadsword"]["hit"] == 6 + 1  # +1 at two pieces
    assert fight.st["broadsword"]["dice"] == "2d8+1d6"  # alight at three


def test_heart_bond_takes_all_of_a_crystal_hit() -> None:
    fight = golem.tests.helpers.make_fight(fight="golem_first_smash_heart")
    heart = golem.tests.helpers.mutation(fight, 0, HEART)
    gnorma, thun = golem.tests.helpers.pc(fight, "G'Norma"), golem.tests.helpers.pc(fight, "Thun")
    heart.bound = gnorma
    fight.seals = {"palm": 0, "forehead": 0}
    thun.zone = ZONE_INDEX("Blade")
    fight.damage_target(thun, "crystal", 7)
    assert gnorma.hp == gnorma.max_hp - 7 and heart.bound is None


def test_heart_fire_rides_on_the_bolt() -> None:
    fight = golem.tests.helpers.make_fight(fight="golem_first_smash_heart")
    fight.seals = {"palm": 0, "forehead": 0, "extra": 0}
    golem.tests.helpers.mutation(fight, 0, HEART).escalate()
    assert fight.st["bolt"]["dice"] == "2d6+1d6"


def test_no_bolt_swings_at_someone_in_reach() -> None:
    """With no Crystal Bolt, the golem swings its broadsword at someone in reach when its top threat
    is out of reach."""
    fight = golem.tests.helpers.make_fight(
        stats={"actions": golem.tests.helpers.golem_actions("Broadsword")},
        strategies={"Blaze": {"area": "sword"}, "Thun": {"role": "climb"}},
    )
    # the top threat is out of reach
    thun = golem.tests.helpers.pc(fight, "Thun")
    thun.zone = ZONE_INDEX("Palm")
    thun.total_dmg = 50
    fight.verbose = True
    fight.golem_action()
    assert any("Broadsword at Blaze" in line for line in fight.log_lines)


@pytest.mark.parametrize("seals_left, uses_bolt", [(1, False), (0, True)])
def test_bolt_after_seals(seals_left: int, uses_bolt: bool) -> None:
    """With bolt_after_seals on, the golem uses its Crystal Bolt only once every seal is broken."""
    fight = golem.tests.helpers.make_fight(
        stats={"bolt_after_seals": True},
        strategies={"Blaze": {"area": "sword"}, "Thun": {"role": "climb"}},
    )
    fight.seals = {"palm": seals_left, "forehead": 0}
    thun = golem.tests.helpers.pc(fight, "Thun")
    thun.zone = ZONE_INDEX("Blade")
    thun.total_dmg = 50
    fight.verbose = True
    fight.golem_action()
    assert any("Crystal Bolt" in line for line in fight.log_lines) == uses_bolt


# ---------- the wicker ----------
def test_wicker_makes_climbing_harder() -> None:
    fight = golem.tests.helpers.make_fight(fight="golem_first_smash_wicker")
    # Joseph: harder checks, not half speed
    assert fight.climb_dc_bonus == 2


def test_wicker_burning_sword_and_climber_fire() -> None:
    """The wicker's lair action sets it alight: climbers on it take fire at the end of the golem's
    turn and the sword adds 2d6 fire. It stops burning at the start of the next round."""
    fight = golem.tests.helpers.make_fight(
        fight="golem_first_smash_wicker", strategies={"Thun": {"role": "climb"}}, dice=[3]
    )
    wicker = golem.tests.helpers.mutation(fight, 0, WICKER)
    fight.round = 2
    assert wicker.lair_action() and wicker.burning()
    thun = golem.tests.helpers.pc(fight, "Thun")
    thun.zone = ZONE_INDEX("Legs")
    wicker.turn_end("golem")
    assert thun.hp == thun.max_hp - 3
    golem.tests.helpers.queue_dice(fight, 4, 4)  # the sword's 2d6 fire
    blaze = golem.tests.helpers.pc(fight, "Blaze")
    wicker.sword_hit(blaze, False, False)
    assert blaze.hp == blaze.max_hp - 4  # tiefling: fire resistance halves 8
    fight.round = 3
    wicker.round_start()
    assert not wicker.burning()


def test_wicker_cage_and_breaking_it_open() -> None:
    """The wicker's legendary action cages its top target, restrained and under cover; an ally's
    damage to the cage frees them and doesn't count toward a stagger."""
    fight = golem.tests.helpers.make_fight(
        fight="golem_first_smash_wicker", strategies={"Blaze": {"area": "sword"}}, dice=[20, 20]
    )
    wicker = golem.tests.helpers.mutation(fight, 0, WICKER)
    blaze, nokka = golem.tests.helpers.pc(fight, "Blaze"), golem.tests.helpers.pc(fight, "Nokka")
    blaze.total_dmg = 99  # its top target
    assert wicker.legendary()
    assert blaze in wicker.caged and blaze.restrained and blaze.covered
    assert fight.pick_target(nokka) == "cage"
    fight.damage_target(nokka, "cage", 20)
    assert blaze not in wicker.caged and not blaze.restrained
    assert fight.body_dmg == 0  # cage damage isn't stagger damage


# ---------- the poppets ----------
def poppet_fight(
    **settings: str | bool,
) -> tuple[golem.golem_sim.fight.Fight, golem.golem_sim.mutations.poppets.Poppets]:
    fight = golem.tests.helpers.make_fight(
        fight="golem_first_smash_wicker_poppets", strategies={"Thun": {"role": "climb"}}
    )
    pops = golem.tests.helpers.mutation(fight, 1, POPPETS)
    pops.settings.update(settings)
    pops.lair_action()
    return fight, pops


def test_burning_poppet_shields_its_double() -> None:
    fight, pops = poppet_fight()
    thun = golem.tests.helpers.pc(fight, "Thun")
    pops.poppets["Thun"].burning = True
    golem.tests.helpers.queue_dice(fight, 3)  # the poppet's 1d4
    fight.burn(thun, 10, "test fire")
    assert thun.hp == thun.max_hp and pops.poppets["Thun"].hp == 40 - 3


def test_fear_only_on_the_double() -> None:
    fight, pops = poppet_fight()
    gnorma, blaze = golem.tests.helpers.pc(fight, "G'Norma"), golem.tests.helpers.pc(fight, "Blaze")
    # hit; 2d4 damage (crit: 4d4); Wis save 1 (fail)
    golem.tests.helpers.queue_dice(fight, 20, 20, 1, 1, 1, 1, 1, 1)
    pops.claw(pops.poppets["G'Norma"], gnorma)
    assert gnorma.frightened and not gnorma.paralyzed
    golem.tests.helpers.queue_dice(fight, 20, 20, 1, 1, 1, 1)
    pops.claw(pops.poppets["G'Norma"], blaze)  # not its double
    assert not blaze.frightened


def test_paralysis_option_spares_elves() -> None:
    fight, pops = poppet_fight(touch_effect="paralyzed", touch_save="con")
    thun = golem.tests.helpers.pc(fight, "Thun")
    golem.tests.helpers.queue_dice(fight, 20, 20, 1, 1, 1, 1)
    pops.claw(pops.poppets["Thun"], thun)
    assert not thun.paralyzed


def test_frightened_means_disadvantage_on_climb_checks() -> None:
    fight, _ = poppet_fight()
    thun = golem.tests.helpers.pc(fight, "Thun")
    thun.frightened = True
    golem.tests.helpers.queue_dice(fight, 20, 1)  # disadvantage keeps the 1
    assert fight.skill(thun, 12, "climb") < 0


@pytest.mark.parametrize("climb, expect_zone", [(False, None), (True, "Legs")])
def test_poppet_chases_a_climbing_double(climb: bool, expect_zone: str | None) -> None:
    fight, pops = poppet_fight(climb=climb)
    thun = golem.tests.helpers.pc(fight, "Thun")
    thun.zone = ZONE_INDEX("Torso")
    golem.tests.helpers.queue_dice(fight, 20, 20)  # its climb check
    if climb:
        pops.climb_toward(pops.poppets["Thun"], thun)
    pop = pops.poppets["Thun"]
    assert (
        golem.golem_sim.settings.ZONES[pop.zone] if pop.zone is not None else None
    ) == expect_zone


def test_ground_character_fights_their_poppet() -> None:
    fight, pops = poppet_fight()
    assert fight.pick_target(golem.tests.helpers.pc(fight, "Nokka")) == "poppet:Nokka"
    fight.damage_target(golem.tests.helpers.pc(fight, "Nokka"), "poppet:Nokka", 15)
    assert pops.poppets["Nokka"].hp == 25


def test_burning_poppet_keeps_burning_under_the_ceiling() -> None:
    """A burning poppet stays alight when it follows its double under the ceiling, but a poppet
    there can't catch fire from the burning golem."""
    fight, pops = poppet_fight()
    gnorma = golem.tests.helpers.pc(fight, "G'Norma")
    gnorma.covered = True
    pop = pops.poppets["G'Norma"]
    pop.burning = True
    pops.lit_by_dm = True
    pops.take_turn()  # follows her under the ceiling
    assert pop.burning
    other = pops.poppets["Nokka"]
    golem.tests.helpers.pc(fight, "Nokka").covered = True
    wicker = golem.tests.helpers.mutation(fight, 0, WICKER)
    wicker.burning_until = fight.round  # the golem is alight
    pops.ignite()
    assert not other.burning  # can't catch fire under the ceiling


def test_flyers_hover_over_the_blood() -> None:
    fight = golem.tests.helpers.make_fight(fight="golem_first_smash_blood")
    blood = golem.tests.helpers.mutation(fight, 0, BLOOD)
    assert not blood.in_blood(golem.tests.helpers.pc(fight, "Nokka")) and blood.in_blood(
        golem.tests.helpers.pc(fight, "Blaze")
    )


@pytest.mark.parametrize("still_there", [True, False])
def test_new_blood_keeps_a_found_seal_only_while_the_climber_is_there(
    still_there: bool,
) -> None:
    """The blood's lair action hides a found seal again unless its finder is still on it."""
    fight = golem.tests.helpers.make_fight(
        fight="golem_first_smash_blood", strategies={"Thun": {"role": "climb"}}
    )
    thun = golem.tests.helpers.pc(fight, "Thun")
    thun.found = {"palm"}
    thun.zone = ZONE_INDEX("Palm") if still_there else ZONE_INDEX("Torso")
    fight.round = 2
    fight.mutations[0].lair_action()
    assert (thun.found == {"palm"}) == still_there


def test_blood_draw_heals_only_the_crystal() -> None:
    fight = golem.tests.helpers.make_fight(fight="golem_first_smash_blood")
    blood = golem.tests.helpers.mutation(fight, 0, BLOOD)
    fight.crystal = 10
    fight.seals["palm"] = 5
    blood.heal(30)
    assert fight.seals["palm"] == 5 and fight.crystal > 10


def test_spotter_flies_up_and_marks_the_climbers_seal() -> None:
    """In the obscuring blood, a spotter flies up and marks the climber's goal seal, so it's no
    longer hidden from them."""
    fight = golem.tests.helpers.make_fight(
        fight="golem_first_smash_blood",
        strategies={"Thun": {"role": "climb"}, "Nokka": {"role": "spot"}},
    )
    nokka = golem.tests.helpers.pc(fight, "Nokka")
    blood = golem.tests.helpers.mutation(fight, 0, BLOOD)
    blood.obscured = True
    goal = fight.goal(golem.tests.helpers.pc(fight, "Thun"))[1]
    turns = 0
    while goal not in blood.marked:
        assert blood.spot_turn(nokka)
        turns += 1
    assert turns >= 1 and not blood.hidden(golem.tests.helpers.pc(fight, "Thun"), goal)


@pytest.mark.parametrize("roll, found_now", [(20, True), (1, False)])
def test_find_seal_check(roll: int, found_now: bool, monkeypatch: pytest.MonkeyPatch) -> None:
    """With find_seal_cost set to a check, a climber finds a hidden seal either way, but hits it the
    same turn only on a passing check."""
    fight = golem.tests.helpers.make_fight(
        fight="golem_first_smash_blood",
        strategies={"Thun": {"role": "climb"}},
        rules={"seals": ["palm"]},
        dice=[roll, roll],
    )
    blood = golem.tests.helpers.mutation(fight, 0, BLOOD)
    blood.settings["find_seal_cost"] = "check"
    blood.obscured = True
    thun = golem.tests.helpers.pc(fight, "Thun")
    thun.zone = ZONE_INDEX("Palm")
    fight.bonus_used = False
    hits: list[str] = []
    monkeypatch.setattr(fight, "damage_target", lambda *args, **kwargs: hits.append(args[1]))
    fight.hit_target(thun, "palm", climber=True)
    assert "palm" in thun.found and bool(hits) == found_now


def test_faerie_fire_reveals_its_seal_when_on() -> None:
    fight = golem.tests.helpers.make_fight(fight="golem_first_smash_blood")
    blood = golem.tests.helpers.mutation(fight, 0, BLOOD)
    blood.obscured, fight.faerie_fire, fight.ff_target = True, "Nokka", "palm"
    thun = golem.tests.helpers.pc(fight, "Thun")
    assert blood.hidden(thun, "palm")
    blood.settings["faerie_fire_reveals"] = True
    assert not blood.hidden(thun, "palm") and blood.hidden(thun, "forehead")


# ---------- roles and moves ----------
def test_own_move_list(monkeypatch: pytest.MonkeyPatch) -> None:
    """A character's own move list decides what they do."""
    fight = golem.tests.helpers.make_fight(
        strategies={"Nokka": {"moves": ["faerie_fire", "attack"]}}
    )
    nokka = golem.tests.helpers.pc(fight, "Nokka")
    casts: list[str] = []
    monkeypatch.setattr(
        fight, "cast_on_golem", lambda pc, spell, save_bonus: casts.append(spell)
    )
    golem.golem_sim.moves.run_moves(fight, nokka)
    assert casts == ["faerie_fire"]


def test_unknown_move_is_an_error() -> None:
    with pytest.raises(ValueError):
        golem.tests.helpers.make_fight(strategies={"Nokka": {"moves": ["fireball"]}})


@pytest.mark.parametrize(
    "strategy, spells", [({"role": "debuff"}, ["faerie_fire"]), ({"tactics": ["attack"]}, [])]
)
def test_debuff_tactic_casts_attack_only_does_not(
    strategy: lib.settings.JsonObject, spells: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The debuff tactic casts on the golem; attack only doesn't."""
    fight = golem.tests.helpers.make_fight(strategies={"Nokka": strategy})
    casts: list[str] = []
    monkeypatch.setattr(
        fight, "cast_on_golem", lambda pc, spell, save_bonus: casts.append(spell)
    )
    monkeypatch.setattr(fight, "hit_target", lambda *args, **kwargs: None)
    fight.pc_turn(golem.tests.helpers.pc(fight, "Nokka"))
    assert casts == spells


# ---------- heal_low ----------
def test_heal_low_lowest_first_then_nearest_with_a_potion() -> None:
    """heal_low gives a potion to the most wounded ally, the nearest first among equals, and the
    dying come first however far away."""
    fight = golem.tests.helpers.make_fight(
        strategies={
            name: {"area": "sword", "cover_at": 9} for name in ("Blaze", "G'Norma", "Nokka")
        }
        | {"Blaze": {"area": "sword", "cover_at": 9, "shares_area": ["Nokka"]}}
    )
    blaze, gnorma, nokka = (
        golem.tests.helpers.pc(fight, "Blaze"),
        golem.tests.helpers.pc(fight, "G'Norma"),
        golem.tests.helpers.pc(fight, "Nokka"),
    )
    gnorma.hp, nokka.hp = 8, 8  # equally wounded; Nokka stands with Blaze
    potions = blaze.potions
    assert (
        golem.golem_sim.healing.heal_low(fight, blaze)
        and blaze.potions == potions - 1
        and nokka.hp > 8
        and gnorma.hp == 8
    )
    gnorma.hp = 0  # the dying come first, however far
    assert golem.golem_sim.healing.heal_low(fight, blaze) and gnorma.hp > 0


def test_heal_low_ground_does_not_reach_climbers() -> None:
    fight = golem.tests.helpers.make_fight(strategies={"Thun": {"role": "climb"}})
    thun = golem.tests.helpers.pc(fight, "Thun")
    thun.zone = ZONE_INDEX("Torso")
    thun.hp = 1
    assert (
        not golem.golem_sim.healing.heal_low(fight, golem.tests.helpers.pc(fight, "Blaze"))
        and thun.hp == 1
    )


def test_heal_low_uses_healing_word_as_a_bonus_action_when_out_of_potions() -> None:
    """heal_low falls back to Healing Word as a bonus action when the healer has no potions left."""
    fight = golem.tests.helpers.make_fight(
        level=5, strategies={"G'Norma": {"heal_with": ["potion", "healing_word"]}}
    )
    gnorma = golem.tests.helpers.pc(fight, "G'Norma")
    gnorma.potions = 0
    if "healing_word" not in gnorma.data.get("spells", []):
        gnorma.data = {**gnorma.data, "spells": gnorma.data.get("spells", []) + ["healing_word"]}
    blaze = golem.tests.helpers.pc(fight, "Blaze")
    blaze.hp = 0
    fight.bonus_used = False
    assert (
        golem.golem_sim.healing.heal_low(fight, gnorma) is False
        and blaze.hp > 0
        and fight.bonus_used
    )


# ---------- retreat and rescue ----------
def test_no_retreat_while_someone_can_heal() -> None:
    fight = golem.tests.helpers.make_fight(rules={"retreat_when_down": 2})
    for name in ("Blaze", "Nokka"):
        golem.tests.helpers.pc(fight, name).hp = 0
    assert not fight.should_retreat()  # potions are still around
    for character in fight.pcs:
        character.potions, character.slots, character.loh = 0, 0, 0
    assert fight.should_retreat()


def test_an_ally_uses_the_downed_characters_own_potion() -> None:
    fight = golem.tests.helpers.make_fight()
    blaze, gnorma = golem.tests.helpers.pc(fight, "Blaze"), golem.tests.helpers.pc(fight, "G'Norma")
    blaze.hp = 0
    assert (
        golem.golem_sim.healing.by_potion(fight, gnorma, blaze)
        and blaze.potions == 0
        and gnorma.potions == 1
        and blaze.hp > 0
    )


def test_climber_comes_down_when_nobody_on_the_ground_can_heal() -> None:
    """A climber comes down to heal a downed ally when nobody on the ground can heal."""
    fight = golem.tests.helpers.make_fight(
        strategies={"Thun": {"role": "climb"}}, dice=[20, 20] * 4
    )
    thun = golem.tests.helpers.pc(fight, "Thun")
    thun.zone = ZONE_INDEX("Legs")
    for character in fight.pcs:
        if character is not thun:
            character.potions, character.slots, character.loh = 0, 0, 0
    blaze = golem.tests.helpers.pc(fight, "Blaze")
    blaze.hp = 0
    assert golem.golem_sim.healing.rescue(fight, thun) and thun.zone is None and blaze.hp > 0


def test_palm_grabs_then_throws_next_turn() -> None:
    """With palm_grabs on, the palm grabs and restrains a climber on one turn and throws them off on
    the next."""
    fight = golem.tests.helpers.make_fight(
        strategies={"Thun": {"role": "climb"}},
        stats={"palm_grabs": True, "palm_crush": "1d4", "palm_throw": "2d6"},
    )
    thun = golem.tests.helpers.pc(fight, "Thun")
    thun.zone = ZONE_INDEX("Palm")
    fight.golem_turn()
    assert (
        thun.restrained and thun.palm_held and golem.golem_sim.settings.ZONES[thun.zone] == "Palm"
    )
    fight.round = 2
    fight.golem_turn()
    assert thun.zone is None and not thun.palm_held and not thun.restrained


@pytest.mark.parametrize("ruling, bonus", [(True, True), (False, False)])
def test_booming_blade_bonus_strike_ruling(
    ruling: bool, bonus: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With booming_blade_bonus_strike on, Thun keeps his Martial Arts strike after attacking with
    Booming Blade."""
    # Joseph: Thun's attack is the spell's somatic component, so he keeps his Martial Arts strike
    fight = golem.tests.helpers.make_fight(
        strategies={"Thun": {"booming_blade": True}}, rules={"seals": ["palm", "knee"]}
    )
    thun = golem.tests.helpers.pc(fight, "Thun")
    thun.near = True
    thun.data = {**thun.data, "booming_blade_bonus_strike": ruling}
    calls: list[str] = []
    monkeypatch.setattr(fight, "weapon_attack", lambda *args: True)
    monkeypatch.setattr(fight, "first", lambda pc, hook, *args: calls.append(hook))
    fight.hit_target(thun, "knee")
    assert thun.bb_mark == "knee" and (calls == ["after_attack"]) == bonus

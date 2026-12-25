"""Spell loadouts and the spells they bring (RULES.md section 19).
Run: python3 -m pytest golem/tests/test_spells.py"""

import pytest

import golem.golem_sim.spellbook
import golem.golem_sim.settings
import golem.tests.helpers
import golem.golem_sim.healing
import party.build_parties

pytestmark = [pytest.mark.golem, pytest.mark.golem_engine, pytest.mark.room_31, pytest.mark.present]

ZONE_INDEX = golem.golem_sim.settings.ZONES.index


def test_level_2_keeps_the_sheets() -> None:
    fight = golem.tests.helpers.make_fight()
    assert golem.tests.helpers.pc(fight, "G'Norma").data["spells"] == [
        "cure_wounds",
        "bane",
        "bardic_inspiration",
    ]


def test_loadout_fills_the_limit_from_the_tactics_in_order() -> None:
    """A caster's spells fill their limit from their tactics, in order, leaving out spells that
    don't work on the golem."""
    fight = golem.tests.helpers.make_fight(
        level=5, strategies={"G'Norma": {"tactics": ["heal", "debuff"]}}
    )
    gnorma = golem.tests.helpers.pc(fight, "G'Norma")
    spells = [spell for spell in gnorma.data["spells"] if spell != "bardic_inspiration"]
    assert (
        len(spells) <= golem.golem_sim.spellbook.limit(gnorma.data)
        and "healing_word" in spells
        and "faerie_fire" in spells
    )
    assert "charm_person" not in spells  # the golem can't be charmed: dropped


def test_only_castable_spells() -> None:
    fight = golem.tests.helpers.make_fight(level=5)
    # 3rd-level slots come at artificer 9
    assert "haste" not in golem.tests.helpers.pc(fight, "Nokka").data["spells"]
    assert "haste" in golem.golem_sim.spellbook.loadout(
        golem.tests.helpers.make_fight(level=9).pcs[3].data, ["support"]
    )


def test_spider_climb_means_no_climb_checks() -> None:
    fight = golem.tests.helpers.make_fight(level=5, strategies={"Thun": {"role": "climb"}})
    thun = golem.tests.helpers.pc(fight, "Thun")
    assert not fight.checkless(thun)
    thun.fx["spider_climb"] = golem.tests.helpers.pc(fight, "Nokka")
    assert fight.checkless(thun)


def test_losing_concentration_ends_the_buff() -> None:
    fight = golem.tests.helpers.make_fight(level=5, strategies={"Thun": {"role": "climb"}})
    thun, nokka = golem.tests.helpers.pc(fight, "Thun"), golem.tests.helpers.pc(fight, "Nokka")
    fight.concentrate(nokka, "spider_climb")
    thun.fx["spider_climb"] = nokka
    fight.drop_conc(nokka)
    assert "spider_climb" not in thun.fx


def test_aid_before_the_fight() -> None:
    fight = golem.tests.helpers.make_fight(level=5)
    assert any("aid" in character.fx for character in fight.pcs)
    helped = [character for character in fight.pcs if "aid" in character.fx]
    assert (
        all(character.max_hp == character.data["hp"] + 5 for character in helped)
        and len(helped) == 3
    )


def test_cure_wounds_upcasts_for_a_big_wound() -> None:
    fight = golem.tests.helpers.make_fight(level=5, rules={"prebuff": False})
    nokka, blaze = golem.tests.helpers.pc(fight, "Nokka"), golem.tests.helpers.pc(fight, "Blaze")
    blaze.hp = 1
    golem.golem_sim.healing.by_cure_wounds(fight, nokka, blaze)
    assert nokka.slot_levels[2] < 2  # spent a 2nd-level slot


def test_feather_fall_stops_fall_damage() -> None:
    fight = golem.tests.helpers.make_fight(
        level=5, strategies={"Thun": {"role": "climb"}}, dice=[1, 1]
    )
    thun = golem.tests.helpers.pc(fight, "Thun")
    thun.zone = ZONE_INDEX("Shoulders")
    assert "feather_fall" in golem.tests.helpers.pc(fight, "G'Norma").data["spells"]
    fight.fall(thun, "test")
    assert thun.hp == thun.max_hp and not thun.prone


def test_lore_bard_takes_mass_healing_word_with_magical_secrets() -> None:
    gnorma = party.build_parties.party(6, plan=None, **{"g'norma": "lore"})["G'Norma"]
    assert "mass_healing_word" in golem.golem_sim.spellbook.loadout(gnorma, ["heal", "support"])


def test_mass_cure_wounds_waits_for_a_clump() -> None:
    """G'Norma's mass heal waits for the wounded to stand together: nothing for Thun and Nokka
    apart, and Mass Cure Wounds (when known) heals Blaze and Nokka together."""
    fight = golem.tests.helpers.make_fight(
        level=9, strategies={"Blaze": {"shares_area": ["Nokka"]}, "Nokka": {}}
    )
    gnorma = golem.tests.helpers.pc(fight, "G'Norma")
    blaze, nokka, thun = (
        golem.tests.helpers.pc(fight, "Blaze"),
        golem.tests.helpers.pc(fight, "Nokka"),
        golem.tests.helpers.pc(fight, "Thun"),
    )
    thun.hp, nokka.hp = 3, 3  # wounded, but not standing together
    assert golem.golem_sim.healing.mass_heal(fight, gnorma, [thun, nokka]) is None
    blaze.hp = 3  # Blaze and Nokka stand together
    if "mass_cure_wounds" in gnorma.data["spells"]:
        assert (
            golem.golem_sim.healing.mass_heal(fight, gnorma, [thun, nokka, blaze]) is True
            and nokka.hp > 3
            and blaze.hp > 3
        )


def test_a_restrained_healer_reaches_only_who_stands_with_them() -> None:
    fight = golem.tests.helpers.make_fight(strategies={"Blaze": {"shares_area": ["G'Norma"]}})
    gnorma, blaze, nokka = (
        golem.tests.helpers.pc(fight, "G'Norma"),
        golem.tests.helpers.pc(fight, "Blaze"),
        golem.tests.helpers.pc(fight, "Nokka"),
    )
    gnorma.restrained = True
    assert (
        golem.golem_sim.healing.reach(fight, gnorma, blaze)
        and golem.golem_sim.healing.reach(fight, gnorma, gnorma)
        and not golem.golem_sim.healing.reach(fight, gnorma, nokka)
    )

"""Spell loadouts and the spells they bring (RULES.md section 19).
Run: python3 -m pytest golem/tests/test_spells.py"""

import pytest

from golem.golem_sim.spellbook import loadout, limit
from golem.golem_sim.settings import ZONES
from golem.tests.helpers import make_fight, pc

pytestmark = [pytest.mark.golem, pytest.mark.golem_engine, pytest.mark.room_31, pytest.mark.present]

ZONE_INDEX = ZONES.index


def test_level_2_keeps_the_sheets():
    fight = make_fight()
    assert pc(fight, "G'Norma").data["spells"] == ["cure_wounds", "bane", "bardic_inspiration"]


def test_loadout_fills_the_limit_from_the_tactics_in_order():
    fight = make_fight(level=5, strategies={"G'Norma": {"tactics": ["heal", "debuff"]}})
    gnorma = pc(fight, "G'Norma")
    spells = [spell for spell in gnorma.data["spells"] if spell != "bardic_inspiration"]
    assert (
        len(spells) <= limit(gnorma.data)
        and "healing_word" in spells
        and "faerie_fire" in spells
    )
    assert "charm_person" not in spells  # the golem can't be charmed: dropped


def test_only_castable_spells():
    fight = make_fight(level=5)
    assert "haste" not in pc(fight, "Nokka").data["spells"]  # 3rd-level slots come at artificer 9
    assert "haste" in loadout(make_fight(level=9).pcs[3].data, ["support"])


def test_spider_climb_means_no_climb_checks():
    fight = make_fight(level=5, strategies={"Thun": {"role": "climb"}})
    thun = pc(fight, "Thun")
    assert not fight.checkless(thun)
    thun.fx["spider_climb"] = pc(fight, "Nokka")
    assert fight.checkless(thun)


def test_losing_concentration_ends_the_buff():
    fight = make_fight(level=5, strategies={"Thun": {"role": "climb"}})
    thun, nokka = pc(fight, "Thun"), pc(fight, "Nokka")
    fight.concentrate(nokka, "spider_climb")
    thun.fx["spider_climb"] = nokka
    fight.drop_conc(nokka)
    assert "spider_climb" not in thun.fx


def test_aid_before_the_fight():
    fight = make_fight(level=5)
    assert any("aid" in character.fx for character in fight.pcs)
    helped = [character for character in fight.pcs if "aid" in character.fx]
    assert (
        all(character.max_hp == character.data["hp"] + 5 for character in helped)
        and len(helped) == 3
    )


def test_cure_wounds_upcasts_for_a_big_wound():
    fight = make_fight(level=5, rules={"prebuff": False})
    nokka, blaze = pc(fight, "Nokka"), pc(fight, "Blaze")
    blaze.hp = 1
    from golem.golem_sim.healing import by_cure_wounds

    by_cure_wounds(fight, nokka, blaze)
    assert nokka.slot_levels[2] < 2  # spent a 2nd-level slot


def test_feather_fall_stops_fall_damage():
    fight = make_fight(level=5, strategies={"Thun": {"role": "climb"}}, dice=[1, 1])
    thun = pc(fight, "Thun")
    thun.zone = ZONE_INDEX("Shoulders")
    assert "feather_fall" in pc(fight, "G'Norma").data["spells"]
    fight.fall(thun, "test")
    assert thun.hp == thun.max_hp and not thun.prone


def test_lore_bard_takes_mass_healing_word_with_magical_secrets():
    from golem.tests.test_subclasses import party

    gnorma = party(6, **{"g'norma": "lore"})["G'Norma"]
    assert "mass_healing_word" in loadout(gnorma, ["heal", "support"])


def test_mass_cure_wounds_waits_for_a_clump():
    """G'Norma's mass heal waits for the wounded to stand together: nothing for Thun and Nokka
    apart, and Mass Cure Wounds (when known) heals Blaze and Nokka together."""
    fight = make_fight(level=9, strategies={"Blaze": {"shares_area": ["Nokka"]}, "Nokka": {}})
    gnorma = pc(fight, "G'Norma")
    from golem.golem_sim.healing import mass_heal

    blaze, nokka, thun = pc(fight, "Blaze"), pc(fight, "Nokka"), pc(fight, "Thun")
    thun.hp, nokka.hp = 3, 3  # wounded, but not standing together
    assert mass_heal(fight, gnorma, [thun, nokka]) is None
    blaze.hp = 3  # Blaze and Nokka stand together
    if "mass_cure_wounds" in gnorma.data["spells"]:
        assert (
            mass_heal(fight, gnorma, [thun, nokka, blaze]) is True and nokka.hp > 3 and blaze.hp > 3
        )


def test_a_restrained_healer_reaches_only_who_stands_with_them():
    fight = make_fight(strategies={"Blaze": {"shares_area": ["G'Norma"]}})
    from golem.golem_sim.healing import reach

    gnorma, blaze, nokka = pc(fight, "G'Norma"), pc(fight, "Blaze"), pc(fight, "Nokka")
    gnorma.restrained = True
    assert (
        reach(fight, gnorma, blaze)
        and reach(fight, gnorma, gnorma)
        and not reach(fight, gnorma, nokka)
    )

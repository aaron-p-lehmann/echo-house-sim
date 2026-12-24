"""Spell loadouts and the spells they bring (RULES.md section 19). Run: ../.venv/bin/pytest"""

import pytest

from golem_sim.spellbook import loadout, limit
from golem_sim.settings import ZONES
from tests.helpers import make_fight, pc

pytestmark = [pytest.mark.golem, pytest.mark.golem_engine, pytest.mark.room_31, pytest.mark.present]

Z = ZONES.index


def test_level_2_keeps_the_sheets():
    f = make_fight()
    assert pc(f, "G'Norma").d["spells"] == ["cure_wounds", "bane", "bardic_inspiration"]


def test_loadout_fills_the_limit_from_the_tactics_in_order():
    f = make_fight(level=5, strategies={"G'Norma": {"tactics": ["heal", "debuff"]}})
    g = pc(f, "G'Norma")
    spells = [s for s in g.d["spells"] if s != "bardic_inspiration"]
    assert len(spells) <= limit(g.d) and "healing_word" in spells and "faerie_fire" in spells
    assert "charm_person" not in spells  # the golem can't be charmed: dropped


def test_only_castable_spells():
    f = make_fight(level=5)
    assert "haste" not in pc(f, "Nokka").d["spells"]  # 3rd-level slots come at artificer 9
    assert "haste" in loadout(make_fight(level=9).pcs[3].d, ["support"])


def test_spider_climb_means_no_climb_checks():
    f = make_fight(level=5, strategies={"Thun": {"role": "climb"}})
    thun = pc(f, "Thun")
    assert not f.checkless(thun)
    thun.fx["spider_climb"] = pc(f, "Nokka")
    assert f.checkless(thun)


def test_losing_concentration_ends_the_buff():
    f = make_fight(level=5, strategies={"Thun": {"role": "climb"}})
    thun, nokka = pc(f, "Thun"), pc(f, "Nokka")
    f.concentrate(nokka, "spider_climb")
    thun.fx["spider_climb"] = nokka
    f.drop_conc(nokka)
    assert "spider_climb" not in thun.fx


def test_aid_before_the_fight():
    f = make_fight(level=5)
    assert any("aid" in p.fx for p in f.pcs)
    helped = [p for p in f.pcs if "aid" in p.fx]
    assert all(p.max_hp == p.d["hp"] + 5 for p in helped) and len(helped) == 3


def test_cure_wounds_upcasts_for_a_big_wound():
    f = make_fight(level=5, rules={"prebuff": False})
    nokka, blaze = pc(f, "Nokka"), pc(f, "Blaze")
    blaze.hp = 1
    from golem_sim.healing import by_cure_wounds

    by_cure_wounds(f, nokka, blaze)
    assert nokka.slot_levels[2] < 2  # spent a 2nd-level slot


def test_feather_fall_stops_fall_damage():
    f = make_fight(level=5, strategies={"Thun": {"role": "climb"}}, dice=[1, 1])
    thun = pc(f, "Thun")
    thun.zone = Z("Shoulders")
    assert "feather_fall" in pc(f, "G'Norma").d["spells"]
    f.fall(thun, "test")
    assert thun.hp == thun.max_hp and not thun.prone


def test_lore_bard_takes_mass_healing_word_with_magical_secrets():
    from tests.test_subclasses import party

    d = party(6, **{"g'norma": "lore"})["G'Norma"]
    assert "mass_healing_word" in loadout(d, ["heal", "support"])


def test_mass_cure_wounds_waits_for_a_clump():
    """G'Norma's mass heal waits for the wounded to stand together: nothing for Thun and Nokka
    apart, and Mass Cure Wounds (when known) heals Blaze and Nokka together."""
    f = make_fight(level=9, strategies={"Blaze": {"shares_area": ["Nokka"]}, "Nokka": {}})
    g = pc(f, "G'Norma")
    from golem_sim.healing import mass_heal

    blaze, nokka, thun = pc(f, "Blaze"), pc(f, "Nokka"), pc(f, "Thun")
    thun.hp, nokka.hp = 3, 3  # wounded, but not standing together
    assert mass_heal(f, g, [thun, nokka]) is None
    blaze.hp = 3  # Blaze and Nokka stand together
    if "mass_cure_wounds" in g.d["spells"]:
        assert mass_heal(f, g, [thun, nokka, blaze]) is True and nokka.hp > 3 and blaze.hp > 3


def test_a_restrained_healer_reaches_only_who_stands_with_them():
    f = make_fight(strategies={"Blaze": {"shares_area": ["G'Norma"]}})
    from golem_sim.healing import reach

    g, blaze, nokka = pc(f, "G'Norma"), pc(f, "Blaze"), pc(f, "Nokka")
    g.restrained = True
    assert reach(f, g, blaze) and reach(f, g, g) and not reach(f, g, nokka)

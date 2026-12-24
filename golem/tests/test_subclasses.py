"""Subclass features (RULES.md section 16). Run: ../.venv/bin/pytest"""

import pytest

from build_parties import party
from golem_sim.features import Artillerist, BattleSmith, Devotion, Vengeance
from golem_sim.fight import Fight
from golem_sim.settings import ZONES
from tests.helpers import ScriptedRng, pc

pytestmark = [pytest.mark.golem, pytest.mark.golem_engine, pytest.mark.room_31, pytest.mark.present]

Z = ZONES.index


def fight(level, strategies=None, dice=(), **subclasses):
    """A fresh first_smash Fight at level on round 1, with subclasses by file name
    (blaze="vengeance") and whose next dice rolls are `dice`."""
    sc = {
        "name": "test",
        "stage": "first_smash",
        "party": ["Thun", "Blaze", "G'Norma", "Nokka"],
        "strategies": strategies or {},
        "rules": {},
        "golem": {},
        "stats": {},
    }
    f = Fight(party(level, **subclasses), sc, 0)
    f.rng = ScriptedRng(*dice)
    f.round = 1
    return f


def test_vow_of_enmity_then_hunters_mark():
    """A Vengeance paladin's first bonus action is Vow of Enmity and the next is Hunter's Mark; the
    vow then gives advantage against the golem."""
    f = fight(3, blaze="vengeance")
    blaze = pc(f, "Blaze")
    oath = f.feature(blaze, Vengeance)
    f.bonus_used = False
    oath.turn_start()
    assert oath.vow and blaze.conc is None
    f.bonus_used = False
    oath.turn_start()
    assert blaze.conc == "hunters_mark"
    assert oath.attack_mod(blaze.d["melee"], "body") == (0, 1)


def test_sacred_weapon_takes_the_action():
    f = fight(3, blaze="devotion")
    blaze = pc(f, "Blaze")
    oath = f.feature(blaze, Devotion)
    assert oath.turn_start() and oath.sacred
    assert oath.attack_mod(blaze.d["melee"], "body")[0] == blaze.d["spell_mod"]
    assert oath.attack_mod(blaze.d["fallback_ranged"], "body")[0] == 0  # Fire Bolt is a spell


def test_cutting_words_turns_a_near_hit():
    f = fight(3, dice=[6, 6], **{"g'norma": "lore"})  # a d6 of 6 against a hit by 2
    assert not f.turn_aside(pc(f, "Thun"), 2)
    assert pc(f, "G'Norma").reaction_round == f.round


def test_cutting_words_not_on_a_big_hit():
    f = fight(3, **{"g'norma": "lore"})
    uses = pc(f, "G'Norma").bi_uses
    assert f.turn_aside(pc(f, "Thun"), 9) and pc(f, "G'Norma").bi_uses == uses


def test_combat_inspiration_on_ac():
    f = fight(3, dice=[5], **{"g'norma": "valor"})
    thun = pc(f, "Thun")
    thun.inspired, thun.inspired_valor = "1d6", True
    assert not f.turn_aside(thun, 3) and thun.inspired is None


def test_shield():
    f = fight(3, nokka="artillerist")
    nokka = pc(f, "Nokka")
    slots = nokka.slots
    assert not f.turn_aside(nokka, 4) and nokka.slots == slots - 1


@pytest.mark.parametrize("kind", ["ballista", "protector"])
def test_eldritch_cannon(kind):
    """An Artillerist's Eldritch Cannon comes out at turn start; at turn end the ballista fires as a
    bonus action, and the protector gives Nokka temporary HP."""
    f = fight(3, strategies={"Nokka": {"cannon": kind}}, nokka="artillerist")
    nokka = pc(f, "Nokka")
    gun = f.feature(nokka, Artillerist)
    assert gun.turn_start() and gun.cannon == kind
    shots = []
    f.weapon_attack = lambda p, w, t, adv=0: shots.append(w["name"])
    f.bonus_used = False
    gun.turn_end()
    assert shots == (["Force Ballista"] if kind == "ballista" else []) and f.bonus_used
    if kind == "protector":
        assert nokka.temp > 0


def test_steel_defender_rends_and_deflects():
    """A Battle Smith's steel defender has 20 HP, attacks the golem's body at the end of Nokka's
    turn, and deflects (disadvantage on) one golem attack a round at Blaze."""
    f = fight(3, nokka="battle_smith")
    nokka, blaze = pc(f, "Nokka"), pc(f, "Blaze")
    smith = f.feature(nokka, BattleSmith)
    assert smith.defender_hp == 2 + 3 + 15
    hits = []
    f.weapon_attack = lambda p, w, t, adv=0: hits.append(t)
    f.bonus_used = False
    smith.turn_end()
    assert hits == ["body"]
    blaze.near, blaze.zone, blaze.covered = True, None, False
    assert f.before_golem_attack(blaze) == -1 and f.before_golem_attack(blaze) == 0  # once a round


def test_arcane_jolt():
    f = fight(9, nokka="battle_smith")
    nokka = pc(f, "Nokka")
    smith = f.feature(nokka, BattleSmith)
    jolts = smith.jolts
    _, magic = smith.on_hit(nokka.d["ranged"], "body", False)
    assert magic > 0 and smith.jolts == jolts - 1
    assert smith.on_hit(nokka.d["ranged"], "body", False) == (0, 0)  # once a turn

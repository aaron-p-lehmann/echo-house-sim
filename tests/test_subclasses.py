"""Subclass features (RULES.md section 16). Run: .venv/bin/pytest"""
import json

import pytest

from build_parties import ROOT, build
from golem_sim.fight import Fight
from golem_sim.settings import ZONES
from tests.helpers import ScriptedRng, pc

Z = ZONES.index


def party(level, **subclasses):
    # the party at `level`, with subclasses given by file name, e.g. blaze="vengeance"
    out = {}
    for f in sorted((ROOT / "characters").glob("*.json")):
        if f.name.endswith(".choices.json"):
            continue
        c = json.loads(f.read_text())
        c["file"] = f.stem
        if f.stem in subclasses:
            c["subclass"] = subclasses[f.stem]
        out[c["name"]] = build(c, level, subclass=subclasses.get(f.stem))
    return out


def fight(level, strategies=None, dice=(), **subclasses):
    sc = {"name": "test", "stage": "first_smash", "party": ["Thun", "Blaze", "G'Norma", "Nokka"],
          "strategies": strategies or {}, "rules": {}, "golem": {}, "stats": {}}
    f = Fight(party(level, **subclasses), sc, 0)
    f.rng = ScriptedRng(*dice)
    f.round = 1
    return f


def test_vow_of_enmity_then_hunters_mark():
    f = fight(3, blaze="vengeance")
    blaze = pc(f, "Blaze")
    f.bonus_used = False
    f.subclass_turn(blaze)
    assert blaze.vow and blaze.conc is None
    f.bonus_used = False
    f.subclass_turn(blaze)
    assert blaze.conc == "Hunter's Mark"
    assert f.subclass_attack_bonus(blaze, blaze.d["melee"], "body") == (0, 1)


def test_sacred_weapon_takes_the_action():
    f = fight(3, blaze="devotion")
    blaze = pc(f, "Blaze")
    assert f.subclass_turn(blaze) and blaze.sacred
    assert f.subclass_attack_bonus(blaze, blaze.d["melee"], "body")[0] == blaze.d["spell_mod"]
    assert f.subclass_attack_bonus(blaze, blaze.d["fallback_ranged"], "body")[0] == 0   # Fire Bolt is a spell


def test_cutting_words_turns_a_near_hit():
    f = fight(3, dice=[6, 6], gnorma="lore")           # a d6 of 6 against a hit by 2
    assert not f.turn_aside(pc(f, "Thun"), 2)
    assert pc(f, "G'Norma").reaction_round == f.round


def test_cutting_words_not_on_a_big_hit():
    f = fight(3, gnorma="lore")
    uses = pc(f, "G'Norma").bi_uses
    assert f.turn_aside(pc(f, "Thun"), 9) and pc(f, "G'Norma").bi_uses == uses


def test_combat_inspiration_on_ac():
    f = fight(3, dice=[5], gnorma="valor")
    thun = pc(f, "Thun"); thun.inspired, thun.inspired_valor = "1d6", True
    assert not f.turn_aside(thun, 3) and thun.inspired is None


def test_shield():
    f = fight(3, nokka="artillerist")
    nokka = pc(f, "Nokka"); slots = nokka.slots
    assert not f.turn_aside(nokka, 4) and nokka.slots == slots - 1


@pytest.mark.parametrize("kind", ["ballista", "protector"])
def test_eldritch_cannon(kind):
    f = fight(3, strategies={"Nokka": {"cannon": kind}}, nokka="artillerist")
    nokka = pc(f, "Nokka")
    assert f.subclass_turn(nokka) and nokka.cannon == kind
    shots = []
    f.weapon_attack = lambda p, w, t, adv=0: shots.append(w["name"])
    f.bonus_used = False
    f.subclass_after(nokka)
    assert shots == (["Force Ballista"] if kind == "ballista" else []) and f.bonus_used
    if kind == "protector":
        assert nokka.temp > 0


def test_steel_defender_rends_and_deflects():
    f = fight(3, nokka="battle_smith")
    nokka, blaze = pc(f, "Nokka"), pc(f, "Blaze")
    assert nokka.defender_hp == 2 + 3 + 15
    hits = []
    f.weapon_attack = lambda p, w, t, adv=0: hits.append(t)
    f.bonus_used = False
    f.subclass_after(nokka)
    assert hits == ["body"]
    blaze.near, blaze.zone, blaze.covered = True, None, False
    assert f.before_golem_attack(blaze) == -1 and f.before_golem_attack(blaze) == 0   # once a round


def test_arcane_jolt():
    f = fight(9, nokka="battle_smith")
    nokka = pc(f, "Nokka"); jolts = nokka.jolts
    phys, magic = f.subclass_damage(nokka, nokka.d["ranged"], False)
    assert magic > 0 and nokka.jolts == jolts - 1
    assert f.subclass_damage(nokka, nokka.d["ranged"], False) == (0, 0)           # once a turn

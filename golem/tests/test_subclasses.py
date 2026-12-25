"""Subclass features (RULES.md section 16). Run: python3 -m pytest golem/tests/test_subclasses.py"""

import collections.abc

import pytest

import party.build_parties
import golem.golem_sim.features.artillerist
import golem.golem_sim.features.battle_smith
import golem.golem_sim.features.devotion
import golem.golem_sim.features.vengeance
import golem.golem_sim.fight
import golem.golem_sim.settings
import golem.tests.helpers
import lib.settings

pytestmark = [pytest.mark.golem, pytest.mark.golem_engine, pytest.mark.room_31, pytest.mark.present]

ZONE_INDEX = golem.golem_sim.settings.ZONES.index


def fight(
    level: int,
    strategies: lib.settings.JsonObject | None = None,
    dice: collections.abc.Iterable[int] = (),
    subclasses: dict[str, str] | None = None,
) -> golem.golem_sim.fight.Fight:
    """A fresh first_smash Fight at level on round 1, with subclasses by file name
    ({"blaze": "vengeance"}) and whose next dice rolls are `dice`."""
    sc = {
        "name": "test",
        "stage": "first_smash",
        "party": ["Thun", "Blaze", "G'Norma", "Nokka"],
        "strategies": strategies or {},
        "rules": {},
        "golem": {},
        "stats": {},
    }
    battle = golem.golem_sim.fight.Fight(
        party.build_parties.party(level, None, **(subclasses or {})), sc, 0
    )
    battle.rng = golem.tests.helpers.ScriptedRng(*dice)
    battle.round = 1
    return battle


def test_vow_of_enmity_then_hunters_mark() -> None:
    """A Vengeance paladin's first bonus action is Vow of Enmity and the next is Hunter's Mark; the
    vow then gives advantage against the golem."""
    battle = fight(3, subclasses={"blaze": "vengeance"})
    blaze = golem.tests.helpers.pc(battle, "Blaze")
    oath = battle.feature(blaze, golem.golem_sim.features.vengeance.Vengeance)
    battle.bonus_used = False
    oath.turn_start()
    assert oath.vow and blaze.conc is None
    battle.bonus_used = False
    oath.turn_start()
    assert blaze.conc == "hunters_mark"
    assert oath.attack_mod(blaze.data["melee"], "body") == (0, 1)


def test_sacred_weapon_takes_the_action() -> None:
    battle = fight(3, subclasses={"blaze": "devotion"})
    blaze = golem.tests.helpers.pc(battle, "Blaze")
    oath = battle.feature(blaze, golem.golem_sim.features.devotion.Devotion)
    assert oath.turn_start() and oath.sacred
    assert oath.attack_mod(blaze.data["melee"], "body")[0] == blaze.data["spell_mod"]
    assert oath.attack_mod(blaze.data["fallback_ranged"], "body")[0] == 0  # Fire Bolt is a spell


def test_cutting_words_turns_a_near_hit() -> None:
    battle = fight(3, dice=[6, 6], subclasses={"g'norma": "lore"})  # a d6 of 6 against a hit by 2
    assert not battle.turn_aside(golem.tests.helpers.pc(battle, "Thun"), 2)
    assert golem.tests.helpers.pc(battle, "G'Norma").reaction_round == battle.round


def test_cutting_words_not_on_a_big_hit() -> None:
    battle = fight(3, subclasses={"g'norma": "lore"})
    uses = golem.tests.helpers.pc(battle, "G'Norma").bi_uses
    assert (
        battle.turn_aside(golem.tests.helpers.pc(battle, "Thun"), 9)
        and golem.tests.helpers.pc(battle, "G'Norma").bi_uses == uses
    )


def test_combat_inspiration_on_ac() -> None:
    battle = fight(3, dice=[5], subclasses={"g'norma": "valor"})
    thun = golem.tests.helpers.pc(battle, "Thun")
    thun.inspired, thun.inspired_valor = "1d6", True
    assert not battle.turn_aside(thun, 3) and thun.inspired is None


def test_shield() -> None:
    battle = fight(3, subclasses={"nokka": "artillerist"})
    nokka = golem.tests.helpers.pc(battle, "Nokka")
    slots = nokka.slots
    assert not battle.turn_aside(nokka, 4) and nokka.slots == slots - 1


@pytest.mark.parametrize("kind", ["ballista", "protector"])
def test_eldritch_cannon(kind: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """An Artillerist's Eldritch Cannon comes out at turn start; at turn end the ballista fires as a
    bonus action, and the protector gives Nokka temporary HP."""
    battle = fight(
        3, strategies={"Nokka": {"cannon": kind}}, subclasses={"nokka": "artillerist"}
    )
    nokka = golem.tests.helpers.pc(battle, "Nokka")
    gun = battle.feature(nokka, golem.golem_sim.features.artillerist.Artillerist)
    assert gun.turn_start() and gun.cannon == kind
    shots = []
    monkeypatch.setattr(
        battle, "weapon_attack", lambda pc, weapon, target, adv=0: shots.append(weapon["name"])
    )
    battle.bonus_used = False
    gun.turn_end()
    assert shots == (["Force Ballista"] if kind == "ballista" else []) and battle.bonus_used
    if kind == "protector":
        assert nokka.temp > 0


def test_steel_defender_rends_and_deflects(monkeypatch: pytest.MonkeyPatch) -> None:
    """A Battle Smith's steel defender has 20 HP, attacks the golem's body at the end of Nokka's
    turn, and deflects (disadvantage on) one golem attack a round at Blaze."""
    battle = fight(3, subclasses={"nokka": "battle_smith"})
    nokka, blaze = golem.tests.helpers.pc(battle, "Nokka"), golem.tests.helpers.pc(battle, "Blaze")
    smith = battle.feature(nokka, golem.golem_sim.features.battle_smith.BattleSmith)
    assert smith.defender_hp == 2 + 3 + 15
    hits = []
    monkeypatch.setattr(
        battle, "weapon_attack", lambda pc, weapon, target, adv=0: hits.append(target)
    )
    battle.bonus_used = False
    smith.turn_end()
    assert hits == ["body"]
    blaze.near, blaze.zone, blaze.covered = True, None, False
    assert (
        battle.before_golem_attack(blaze) == -1 and battle.before_golem_attack(blaze) == 0
    )  # once a round


def test_arcane_jolt() -> None:
    battle = fight(9, subclasses={"nokka": "battle_smith"})
    nokka = golem.tests.helpers.pc(battle, "Nokka")
    smith = battle.feature(nokka, golem.golem_sim.features.battle_smith.BattleSmith)
    jolts = smith.jolts
    _, magic = smith.on_hit(nokka.data["ranged"], "body", False)
    assert magic > 0 and smith.jolts == jolts - 1
    assert smith.on_hit(nokka.data["ranged"], "body", False) == (0, 0)  # once a turn

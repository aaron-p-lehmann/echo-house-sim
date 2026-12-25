"""python3 -m pytest ghouls/test_ghouls.py  (Joseph's rulings for the ghouls in the Family Room,
Room 22)"""

import pytest

import ghouls.ghouls
import lib.engine
import lib.settings
import lib.testkit

pytestmark = [pytest.mark.ghoul, pytest.mark.room_22, pytest.mark.present]


def fight(
    over: lib.settings.JsonObject | None = None, count: int = 5
) -> tuple[ghouls.ghouls.GhoulFight, dict[str, lib.engine.Unit]]:
    """A ghouls fight set up as it starts, with count plain characters, ready for single turns."""
    cfg, tactics = ghouls.ghouls.setup(over)
    us, room = ghouls.ghouls.units(cfg, lib.testkit.party(count))
    battle = ghouls.ghouls.GhoulFight(us, room, tactics, seed=1, log=True)
    battle.order = list(us)
    return battle, {unit.name: unit for unit in us}


def ghoul_entry(**changes: lib.settings.JsonValue) -> lib.settings.JsonObject:
    """A fight's monster entry for a plain ghoul, with changes to the entry."""
    entry: lib.settings.JsonObject = {
        "monster": {"inherits": "monsters/ghoul"},
        "goes_for": "",
        "wakes": 1,
    }
    entry.update(changes)
    return entry


class TestGhoul:  # Joseph, Dec 22
    """The ghoul itself: full HP, and claws that poison or frighten, never paralyze."""
    def test_it_has_full_hp_and_fights_with_its_claws(self) -> None:
        ghoul = ghouls.ghouls.ghoul_unit(ghoul_entry())
        assert ghoul.hp == 40
        assert ghoul.data["weapon"]["name"] == "Claws"

    def test_its_claws_never_paralyze(self) -> None:
        with pytest.raises(lib.settings.SettingError, match="claw_effect"):
            ghouls.ghouls.ghoul_unit(
                ghoul_entry(monster={"inherits": "monsters/ghoul", "claw_effect": "paralyzed"})
            )

    @pytest.mark.parametrize(
        "effect, save, kept", [("poisoned", "con", "poison_dc"), ("frightened", "wis", "fear_dc")]
    )
    def test_a_hit_and_a_failed_save_gives_its_effect(
        self, monkeypatch: pytest.MonkeyPatch, effect: str, save: str, kept: str
    ) -> None:
        """A failed save (Con against poison, Wis against fear, DC 10) gives the claws' effect."""
        battle, by = fight()
        ghoul = by["Ghoul 1"]
        ghoul.data["claw_effect"] = effect
        target = by["Character 1"]
        saves: list[tuple[str, int]] = []

        def failed_save(_target: lib.engine.Unit, ability: str, dc: int, _adv: int = 0) -> bool:
            saves.append((ability, dc))
            return False
        monkeypatch.setattr(battle, "save", failed_save)
        battle.claw_effect(ghoul, target)
        assert effect in target.fx and target.data[kept] == 10
        assert saves == [(save, 10)]

    def test_a_poisoned_attacker_has_disadvantage(self) -> None:
        battle, by = fight()
        ghoul = by["Ghoul 1"]
        ghoul.fx.add("poisoned")
        seen = lib.testkit.d20s(battle, 1)
        battle.attack(ghoul, by["Character 1"], ghoul.data["weapon"])
        assert seen[0] == -1

    def test_the_poison_ends_on_a_con_save_at_the_end_of_its_turn(self) -> None:
        battle, by = fight()
        target = by["Character 1"]
        target.fx.add("poisoned")
        target.data["poison_dc"] = 10
        lib.testkit.d20s(battle, 20)
        battle.turn(target)
        assert "poisoned" not in target.fx

    def test_a_monster_that_isnt_a_ghoul_is_refused(self) -> None:
        with pytest.raises(ValueError, match="no brain"):
            ghouls.ghouls.ghoul_unit(ghoul_entry(monster={"inherits": "monsters/scarecrow"}))

    def test_a_ghoul_that_wakes_late_is_refused(self) -> None:
        with pytest.raises(lib.settings.SettingError, match="next_group"):
            ghouls.ghouls.ghoul_unit(ghoul_entry(wakes=3))


class TestScene:
    """Where everyone starts, for any party size."""
    @pytest.mark.parametrize("count", [3, 4, 5, 6])
    def test_everyone_starts_on_their_own_square(self, count: int) -> None:
        battle, _ = fight(count=count)
        squares = [unit.pos for unit in battle.units]
        assert len(set(squares)) == len(squares) == count + 2
        assert all(square in battle.grid.cells for square in squares)

    def test_only_the_first_pair_starts_in_the_room(self) -> None:
        battle, by = fight()
        assert {"Ghoul 1", "Ghoul 2"} <= set(by) and "Ghoul 3" not in by
        assert [unit.name for unit in battle.reserves] == ["Ghoul 3", "Ghoul 4"]

    def test_a_surprise_is_refused(self) -> None:
        with pytest.raises(lib.settings.SettingError, match="surprise"):
            fight({"surprise": "2014"})


class TestComingIn:  # Joseph, Dec 22: two at a time
    """When the rest of the ghouls come in."""
    def test_the_second_pair_waits_until_both_of_the_first_are_down(self) -> None:
        """The second pair comes in once both of the first are down, each acting right after the
        ghoul it replaces, and the fight goes on."""
        battle, by = fight()
        by["Ghoul 1"].hp = 0
        battle.check()
        assert len(battle.reserves) == 2
        by["Ghoul 2"].hp = 0
        battle.check()
        assert not battle.reserves and battle.result is None
        names = [unit.name for unit in battle.order]
        assert names.index("Ghoul 3") == names.index("Ghoul 1") + 1
        assert names.index("Ghoul 4") == names.index("Ghoul 2") + 1

    def test_one_for_each_that_drops(self) -> None:
        """With one for each that drops, the first to drop brings in only the next ghoul."""
        battle, by = fight({"next_group": ghouls.ghouls.ONE_FOR_ONE})
        by["Ghoul 1"].hp = 0
        battle.check()
        assert [unit.name for unit in battle.reserves] == ["Ghoul 4"]

    def test_a_newcomer_whose_square_is_taken_comes_in_beside_it(self) -> None:
        battle, by = fight()
        want = battle.reserves[0].data["enters_at"]
        by["Character 1"].pos = want
        by["Ghoul 1"].hp = by["Ghoul 2"].hp = 0
        battle.check()
        newcomer = next(unit for unit in battle.units if unit.name == "Ghoul 3")
        assert newcomer.pos != want and newcomer.pos in battle.grid.cells

    def test_the_party_wins_only_once_the_last_ghoul_is_down(self) -> None:
        battle, by = fight()
        by["Ghoul 1"].hp = by["Ghoul 2"].hp = 0
        battle.check()
        for unit in battle.units:
            if not unit.pc:
                unit.hp = 0
        battle.check()
        assert battle.result == "win"

"""python3 -m pytest ghouls/test_ghouls.py  (Joseph's rulings for the ghouls in the Family Room,
Room 22)"""

import pytest

import ghouls.ghouls
import lib.engine
import lib.settings
import lib.testkit

pytestmark = [pytest.mark.ghoul, pytest.mark.room_22, pytest.mark.present]


def two_pairs(effect: str = "poisoned") -> list[lib.settings.JsonObject]:
    """Groups for a test fight, whatever the fight's own settings hold: two pairs of plain ghouls
    whose claws give effect, the second pair coming in by next_group."""
    def entry(number: int, square: list[int]) -> lib.settings.JsonObject:
        return {
            "monster": {
                "inherits": "monsters/ghoul",
                "name": f"Ghoul {number}",
                "claw_effect": effect,
            },
            "position": {"from": "room", "offset": [*square, 0]},
            "goes_for": "",
            "wakes": 1,
        }
    return [
        {"name": "first pair", "monsters": [entry(1, [11, 5]), entry(2, [11, 6])]},
        {"name": "second pair", "monsters": [entry(3, [11, 5]), entry(4, [11, 6])]},
    ]


def fight(
    over: lib.settings.JsonObject | None = None, count: int = 5
) -> tuple[ghouls.ghouls.GhoulFight, dict[str, lib.engine.Unit]]:
    """A ghouls fight set up as it starts, with count plain characters, ready for single turns:
    two pairs of poisoning ghouls and no tactics, with over on top."""
    plain: lib.settings.JsonObject = {
        "groups": two_pairs(),
        "next_group": ghouls.ghouls.WHOLE_GROUP,
        "avoid_elves": False,
        "painting": {"at": [11, 6], "shove": False},
    }
    cfg, tactics = ghouls.ghouls.setup({**plain, **(over or {})})
    us, room = ghouls.ghouls.units(cfg, lib.testkit.party(count))
    battle = ghouls.ghouls.GhoulFight(us, room, tactics, seed=1, log=True)
    battle.order = list(us)
    return battle, {unit.name: unit for unit in us}


def paralyzing(over: lib.settings.JsonObject | None = None) -> lib.settings.JsonObject:
    """Fight changes: every ghoul's claws paralyze, with over on top."""
    return {"groups": two_pairs("paralyzed"), **(over or {})}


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
    """The ghoul itself: full HP, and what its claws do."""
    def test_it_has_full_hp_and_fights_with_its_claws(self) -> None:
        ghoul = ghouls.ghouls.ghoul_unit(ghoul_entry())
        assert ghoul.hp == 40
        assert ghoul.data["weapon"]["name"] == "Claws"

    def test_an_effect_it_has_no_rule_for_is_refused(self) -> None:
        with pytest.raises(lib.settings.SettingError, match="claw_effect"):
            ghouls.ghouls.ghoul_unit(
                ghoul_entry(monster={"inherits": "monsters/ghoul", "claw_effect": "stunned"})
            )

    @pytest.mark.parametrize(
        "effect, save, kept", [("poisoned", "con", "claw_dc"), ("frightened", "wis", "fear_dc")]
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
        target.data["claw_dc"] = 10
        lib.testkit.d20s(battle, 20)
        battle.turn(target)
        assert "poisoned" not in target.fx

    def test_a_monster_that_isnt_a_ghoul_is_refused(self) -> None:
        with pytest.raises(ValueError, match="no brain"):
            ghouls.ghouls.ghoul_unit(ghoul_entry(monster={"inherits": "monsters/scarecrow"}))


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

    def test_a_later_group_comes_in_on_its_round_and_the_fight_waits_for_it(self) -> None:
        """A group that wakes on round 2 comes in at its start, whatever next_group says, and the
        fight doesn't end before it does (Joseph, Dec 25: groups of three, the second on round
        2)."""
        groups = two_pairs()
        for entry in groups[1]["monsters"]:
            entry["wakes"] = 2
        battle, by = fight({"groups": groups})
        by["Ghoul 1"].hp = by["Ghoul 2"].hp = 0
        battle.round = 1
        battle.check()
        assert battle.result is None and len(battle.reserves) == 2
        battle.round = 2
        battle.lair()
        assert not battle.reserves


class TestParalysis:  # Joseph, Dec 25: try claws that paralyze
    """Claws that paralyze, and what paralysis does."""
    def test_elves_are_immune(self) -> None:
        battle, by = fight(paralyzing())
        target = by["Character 1"]
        target.data["elf"] = True
        lib.testkit.d20s(battle, 1)
        battle.claw_effect(by["Ghoul 1"], target)
        assert "paralyzed" not in target.fx

    def test_a_paralyzed_character_loses_its_turn_and_saves_at_its_end(self) -> None:
        battle, by = fight(paralyzing())
        target = by["Character 1"]
        target.fx.add("paralyzed")
        target.data["claw_dc"] = 10
        pos = target.pos
        lib.testkit.d20s(battle, 20)
        battle.turn(target)
        assert target.pos == pos and "paralyzed" not in target.fx

    def test_a_hit_from_beside_it_is_a_critical_with_advantage(self) -> None:
        battle, by = fight(paralyzing())
        ghoul, target = by["Ghoul 1"], by["Character 1"]
        target.fx.add("paralyzed")
        ghoul.pos = (target.pos[0] + 1, target.pos[1])
        seen = lib.testkit.d20s(battle, 15)
        lib.testkit.damage(battle, 3)
        battle.attack(ghoul, target, ghoul.data["weapon"])
        assert seen[0] == 1 and target.hp == target.max - 6

    def test_it_fails_dex_saves(self) -> None:
        battle, by = fight()
        by["Character 1"].fx.add("paralyzed")
        lib.testkit.d20s(battle, 20)
        assert not battle.save(by["Character 1"], "dex", 5)


class TestTactics:  # Joseph, Dec 25
    """Avoiding elves, going for casters, and the painting."""
    def test_with_avoid_elves_it_leaves_an_elf_alone(self) -> None:
        battle, by = fight({"avoid_elves": True})
        ghoul = by["Ghoul 1"]
        for unit in battle.units:
            if unit.pc and unit is not by["Character 5"]:
                unit.data["elf"] = True
        assert battle.ghoul_target(ghoul) is by["Character 5"]

    def test_going_for_casters_it_picks_a_caster(self) -> None:
        battle, by = fight()
        ghoul = by["Ghoul 1"]
        ghoul.data["goes_for"] = "casters"
        by["Character 4"].data["class"] = "wizard"
        assert battle.ghoul_target(ghoul) is by["Character 4"]

    def test_it_grabs_a_helpless_character_drags_them_and_shoves_them_through(self) -> None:
        """A ghoul beside a character at 0 HP grabs them; on its next turn it drags them to the
        painting's square and shoves them through, lost to the fight."""
        battle, by = fight({"painting": {"shove": True, "at": [10, 5]}})
        ghoul, victim = by["Ghoul 1"], by["Character 1"]
        for unit in battle.units:
            if unit.pc and unit is not victim:
                unit.pos = (0, 0)  # out of the way
        ghoul.pos, victim.pos, victim.hp = (11, 6), (11, 5), 0
        battle.turn(ghoul)
        assert battle.holds[id(ghoul)] is victim
        battle.turn(ghoul)
        assert victim.dead and victim.data["in_painting"] and battle.in_painting == 1

    @pytest.mark.parametrize("rolls, free", [((10, 10), True), ((9, 10), False)])
    def test_a_character_up_again_spends_its_turn_trying_to_break_free(
        self, rolls: tuple[int, int], free: bool
    ) -> None:
        """Up again, a held character spends its turn on its Athletics against the ghoul's Str,
        winning ties (Joseph, Dec 25)."""
        battle, by = fight({"painting": {"shove": True}})
        ghoul, victim = by["Ghoul 1"], by["Character 1"]
        victim.data["athletics"] = 1  # +1, against the ghoul's +1
        battle.holds[id(ghoul)] = victim
        pos = victim.pos
        lib.testkit.d20s(battle, *rolls)
        battle.turn(victim)
        assert (id(ghoul) not in battle.holds) == free and victim.pos == pos

    def test_a_ghoul_that_drops_lets_go(self) -> None:
        battle, by = fight({"painting": {"shove": True}})
        battle.holds[id(by["Ghoul 1"])] = by["Character 1"]
        by["Ghoul 1"].hp = 0
        battle.check()
        assert not battle.holds

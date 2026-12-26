"""python3 -m pytest peryton/test_peryton.py  (core rules)"""

import random
import typing

import pytest

import lib.settings
import lib.testkit
import peryton.peryton

pytestmark = [pytest.mark.peryton, pytest.mark.room_2, pytest.mark.room_5a, pytest.mark.present]


def fight(**stats: typing.Any) -> peryton.peryton.Fight:
    random.seed(0)
    battle = peryton.peryton.Fight({"peryton": stats})
    battle.p_turns = 1
    return battle


class TestRules:
    """The peryton's core rules: its breath, its plumage, fleeing at half HP, falling prone and
    diving."""
    def test_breath_used_when_ready_then_recharges(self) -> None:
        """The peryton breathes on its first turn while the breath is ready, then it recharges on a
        5 or 6."""
        battle = fight()
        battle.peryton_turn()
        assert not battle.breath_ready  # breathed on turn 1
        back = 0
        battle.logon = True
        for _ in range(3000):
            battle.breath_ready = False
            battle.hp = battle.peryton["hp"]
            battle.lines = []
            for pc in battle.pcs:
                pc.hp = pc.max
            battle.peryton_turn()
            back += any("breathes" in line for line in battle.lines)  # recharged on 5-6
        assert abs(back / 3000 - 1 / 3) <= 0.04

    def test_plumage_lasts_two_turns(self) -> None:
        battle = fight(breath=None)
        battle.plumage_ready = True
        battle.peryton_turn()
        assert battle.plumage_left == 1
        battle.peryton_turn()
        assert battle.plumage_left == 0

    def test_at_half_hp_it_flees_hits_the_parlor_ward_and_falls_prone_then_escapes(self) -> None:
        battle = fight(fall=None)
        battle.hp = 75
        battle.peryton_turn()
        assert battle.phase == "fallen"
        battle.peryton_turn()
        assert battle.result == "escaped"

    def test_prone_drops_dex_from_ac(self) -> None:
        battle = fight()
        battle.phase = "fallen"
        pc = battle.pcs[0]
        battle.ff = False
        staff = ("+0", "0", True, "bludgeoning")
        hit = sum(battle.pc_attack(pc, staff) for _ in range(4000) if not battle.result)
        assert hit > 0  # AC 14 while prone: a +0 attack hits about 35%

    def test_stair_fall_feather_fall(self) -> None:
        """A character pushed off the tower stairs drops back to the first floor, and Iver spends a
        slot on Feather Fall."""
        battle = fight()
        battle.phase = "tower"
        for pc in battle.pcs:
            pc.floor = 2
            pc.checked = False
        thun = next(pc for pc in battle.pcs if pc.name == "Thun")
        thun.data = {**thun.data, "ath": -99}
        battle.tower_pc(thun)
        assert thun.floor == 1
        iver = next(pc for pc in battle.pcs if pc.name == "Iver")
        assert iver.res["slots"] == 2

    def test_a_hit_on_a_character_is_published_then_its_damage(self) -> None:
        battle = fight(gore="4", talons="0", plumage=None, heat_metal=None)
        pc = battle.pcs[0]
        pc.ac = -99
        heard = lib.testkit.listen(pc, "hit", "damage")
        battle.p_attack(pc)
        # the gore hits for 4, then the talons hit for 0, which deals no damage
        assert [message for message, _data in heard] == ["hit", "damage", "hit"]
        assert heard[0][1]["damage"] == heard[1][1]["amount"] == 4

    def test_a_fall_down_the_tower_stairs_is_published_then_the_move_to_the_bottom(self) -> None:
        battle = fight()
        battle.phase = "tower"
        thun = next(pc for pc in battle.pcs if pc.name == "Thun")
        thun.floor = 2
        thun.checked = False
        thun.data = {**thun.data, "ath": -99}
        heard = lib.testkit.listen(thun, "fall", "moved")
        battle.tower_pc(thun)
        assert heard == [
            ("moved", {"from": 2, "to": 3}),
            ("fall", {"why": "pushed off the stairs"}),
            ("moved", {"from": 3, "to": 1}),
        ]

    def test_dive_adds_damage_once(self) -> None:
        battle = fight(gore="0", talons="0", plumage=None, dive="1d8", heat_metal=None)
        pc = battle.pcs[0]
        pc.ac = -99
        pc.hp = pc.max = 999
        battle.p_attack(pc, battle.peryton["dive"])
        assert 1 <= 999 - pc.hp <= 8


class TestHealing:  # Joseph, 2026-12-13: healing magic before potions (spells come back)
    """Healing magic comes before potions."""
    def setup_method(self) -> None:
        self.fight = peryton.peryton.Fight({})
        self.by = {pc.name: pc for pc in self.fight.pcs}

    def test_no_potion_while_a_healer_has_magic(self) -> None:
        thun = self.by["Thun"]
        thun.hp = 3
        self.fight.pc_turn(thun)
        assert thun.res["potion"] == 1

    def test_potion_once_the_magic_is_gone(self) -> None:
        thun = self.by["Thun"]
        thun.hp = 3
        self.by["Blaze"].res["loh"] = 0
        self.by["G'Norma"].res["slots"] = 0
        self.by["Nokka"].res["slots"] = 0
        self.fight.pc_turn(thun)
        assert thun.res["potion"] == 0

    def test_healer_cures_a_badly_hurt_ally(self) -> None:
        thun = self.by["Thun"]
        thun.hp = 3
        gnorma = self.by["G'Norma"]
        slots = gnorma.res["slots"]
        self.fight.pc_turn(gnorma)
        assert gnorma.res["slots"] == slots - 1
        assert thun.hp > 3

    def test_lay_on_hands_takes_blazes_action(self) -> None:
        thun = self.by["Thun"]
        thun.hp = 3
        hp = self.fight.hp
        self.fight.pc_turn(self.by["Blaze"])
        assert thun.hp > 3
        assert self.fight.hp == hp


class TestControlFlame:  # Joseph, 2026-12-13: Iver can snuff the Searing Plumage
    """Iver's Control Flame snuffing the Searing Plumage, and how the plumage recharges."""
    def test_iver_snuffs_glowing_plumage_with_his_action(self) -> None:
        battle = peryton.peryton.Fight({"tactics": {"iver_snuff": True}})
        battle.plumage_left = 2
        iver = next(pc for pc in battle.pcs if pc.name == "Iver")
        slots = iver.res["slots"]
        hp = battle.hp
        battle.pc_turn(iver)
        assert battle.plumage_left == 0
        assert (iver.res["slots"], battle.hp) == (slots, hp)  # that was his whole action

    def test_recharges_on_a_5_or_6(self) -> None:
        """The Searing Plumage recharges on a 5 or 6."""
        random.seed(5)
        battle = peryton.peryton.Fight({})
        back = 0
        for _ in range(3000):
            battle.plumage_ready = False
            battle.plumage_left = 0
            battle.peryton_turn()
            back += battle.plumage_left > 0
            battle.hp = battle.peryton["hp"]
            battle.result = None
            battle.phase = "air"
            for pc in battle.pcs:
                pc.hp = pc.max
                pc.dead = False
        assert abs(back / 3000 - 1 / 3) <= 0.04


class TestBarrier:  # Joseph, Dec 12: it can't leave the house; the barrier drops it prone, unhurt
    """The barrier that keeps the peryton in the house: it drops the peryton prone, unhurt."""
    def test_two_tries_then_the_guest_room(self) -> None:
        battle = peryton.peryton.Fight({"tactics": {"flee_to": "14-west"}})
        battle.p_turns = 2
        battle.hp = 70
        battle.peryton_turn()
        assert (battle.phase, battle.hp, battle.result) == ("fallen", 70, None)
        battle.peryton_turn()
        assert (battle.phase, battle.hp, battle.result) == ("fallen", 70, None)
        battle.peryton_turn()
        assert battle.result == "escaped"

    def test_laughter_in_the_foyer_does_no_fall_damage(self) -> None:
        battle = peryton.peryton.Fight({"tactics": {"gnorma_table": True}})
        gnorma = next(pc for pc in battle.pcs if pc.name == "G'Norma")
        gnorma.data = {**gnorma.data, "bane_dc": 99}
        battle.pc_turn(gnorma)
        assert battle.laugh
        assert battle.hp == battle.peryton["hp"]


# Accepted until Joseph's refactor (PR #14): one test in this class
# pylint: disable-next=too-few-public-methods
class TestRooms:  # the fight's terrain comes from lib/rooms (Joseph's map)
    def test_scenes(self) -> None:
        assert (peryton.peryton.scene("2")["airborne"], peryton.peryton.scene("2")["refuge"]) == (
            True,
            "Parlor",
        )
        assert (
            peryton.peryton.scene("5a")["height"],
            peryton.peryton.scene("14-west")["airborne"],
            peryton.peryton.scene("14-west")["refuge"],
        ) == (40, False, None)


# the real fight: it fled into the large guest room (14-west) and was cornered
class TestGuestRoom:
    """The real fight: the peryton flees into the large guest room (14-west) and is cornered."""
    def room(self, **stats: typing.Any) -> peryton.peryton.Fight:
        battle = peryton.peryton.Fight(
            {"peryton": stats, "tactics": {"flee_to": "14-west", "barrier_tries": 0}}
        )
        battle.p_turns = 2
        return battle

    def test_flees_into_the_guest_room_not_the_ward(self) -> None:
        battle = self.room()
        battle.hp = 75
        battle.peryton_turn()
        assert battle.result == "escaped"
        assert battle.phase == "air"  # no slam into the Parlor ward

    def test_no_dive_and_stays_in_reach_under_a_10_ft_ceiling(self) -> None:
        """Under the guest room's 10 ft ceiling, the peryton doesn't dive and doesn't fly back up
        out of reach."""
        battle = self.room(gore="0", talons="0", dive="1d8", plumage=None, breath=None)
        battle.phase = "room"
        battle.logon = True
        pc = battle.pcs[0]
        pc.ac = -99
        pc.hp = pc.max = 999
        battle.melee_on_it = {pc.name}
        battle.p_turn()
        assert pc.hp == 999
        assert not any("flies back up" in line for line in battle.lines)

    def test_cornered_while_thun_or_blaze_stands(self) -> None:
        """In the guest room the peryton stays cornered while Thun or Blaze stands, and escapes once
        both are down."""
        battle = self.room(breath=None)
        battle.phase = "room"
        battle.hp = 10
        battle.p_turn()
        # the balcony doesn't count: it can't leave the house
        assert battle.result is None
        for pc in battle.pcs:
            if pc.name in ("Thun", "Blaze"):
                pc.hp = 0
        battle.p_turn()
        assert battle.result == "escaped"

    def test_laughter_drops_it_no_distance(self) -> None:
        battle = self.room()
        battle.phase = "room"
        gnorma = next(pc for pc in battle.pcs if pc.name == "G'Norma")
        battle.tactics["gnorma_table"] = True
        gnorma.data = {**gnorma.data, "bane_dc": 99}
        hp = battle.hp
        battle.pc_turn(gnorma)
        assert battle.laugh
        assert battle.hp == hp

    def test_whole_fight_moves_to_the_room(self) -> None:
        random.seed(3)
        battle = peryton.peryton.Fight(
            {"tactics": {"flee_to": "14-west", "barrier_tries": 0}}, log=True
        ).run()
        assert any("== The West guest bedroom" in line for line in battle.lines)
        assert not any("tower" in line.lower() for line in battle.lines if line.startswith("=="))


class TestTwoFights:  # Joseph, Dec 23: a Foyer fight and a tower fight, none in the Gallery
    """The Foyer fight and the tower fight, each run on its own."""
    def test_the_tower_fight_starts_in_the_tower_at_full_hp(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        battle = peryton.peryton.Fight({"tactics": {"start": "tower"}}, log=True)
        random.seed(1)
        monkeypatch.setattr(battle, "loop", lambda order: None)
        battle.run()
        assert (battle.phase, battle.hp) == ("tower", battle.peryton["hp"])
        assert battle.lines == ["== The tower"]
        assert all(pc.floor == 1 and not pc.away for pc in battle.pcs)

    def test_the_tower_fight_ends_in_the_tower(self) -> None:
        random.seed(2)
        battle = peryton.peryton.Fight({"tactics": {"start": "tower"}}, log=True).run()
        assert battle.result in ("win", "loss", "timeout")
        assert battle.foyer_rounds is None
        assert not any("Foyer" in line or "flees" in line for line in battle.lines)

    def test_the_foyer_fight_ends_when_it_flees(self) -> None:
        for seed in range(1, 6):
            random.seed(seed)
            battle = peryton.peryton.Fight({"tactics": {"tower": False}}, log=True).run()
            assert "== The tower" not in " ".join(battle.lines)
            assert battle.result in ("win", "escaped", "loss", "timeout")


SCARECROW_GROUP = {
    "groups": [
        {
            "name": "wrong",
            "monsters": [
                {
                    "monster": {"inherits": "monsters/scarecrow"},
                    "position": {"from": "room", "offset": [7, 5, 0]},
                    "goes_for": "",
                    "wakes": 1,
                }
            ],
        }
    ]
}


@pytest.mark.parametrize(
    "changes, setting",
    [
        ({"room": "5a"}, "room"),
        (SCARECROW_GROUP, "groups[0].monsters[0].monster"),
    ],
)
def test_a_fight_that_isnt_the_peryton_in_its_start_room_stops_with_an_error(
    changes: peryton.peryton.JsonObject, setting: str
) -> None:
    """A peryton fight's settings are checked when they're read: the fight is the brass peryton,
    in the room where its start says it is."""
    with pytest.raises(lib.settings.SettingError) as error:
        peryton.peryton.settings_of("peryton_foyer", changes)
    assert error.value.setting == setting

"""python3 -m pytest gallery/test_gallery.py  (Joseph's rulings for the Gallery fight, Room 4)"""

import pytest
import gallery.gallery
import lib.engine
import lib.haunts
import lib.settings
import lib.testkit

pytestmark = [pytest.mark.warden, pytest.mark.deaths_head, pytest.mark.room_4, pytest.mark.present]


def fight(
    over: lib.settings.JsonObject | None = None, seed: int = 1
) -> tuple[gallery.gallery.GalleryFight, dict[str, lib.engine.Unit]]:
    """A Gallery fight set up as it starts, ready for single turns: round 2, the harp already
    checked."""
    cfg, tactics = gallery.gallery.setup(over)
    us, room = gallery.gallery.units(cfg)
    battle = gallery.gallery.GalleryFight(us, room, tactics, seed=seed, log=True)
    battle.order = list(us)
    battle.round = 2
    battle.harp_checked = True
    return battle, {unit.name: unit for unit in us}


class TestScene:  # Joseph, Dec 22 and 23
    """How the Gallery fight starts: where everyone stands, the warden's numbers, hiding and
    surprise."""
    def test_three_heads_in_the_corners_and_the_warden_at_the_tower_door(self) -> None:
        battle, by = fight()
        heads = [unit for unit in battle.units if unit.name.startswith("Death's head")]
        assert len(heads) == 3
        assert all(
            list(head.pos) in gallery.gallery.SCENE["heads_at"] and head.hp == 25 for head in heads
        )
        # at the harp, beside it
        assert by["the warden"].pos == (3, 4)
        assert by["G'Norma"].pos == (3, 5)

    def test_warden_seals_and_crystal_are_12_12_17(self) -> None:
        warden = fight()[1]["the warden"]
        assert (
            [(part["name"], part["hp"], part["ac"]) for part in warden.data["parts_left"]]
            == [("palm", 12, 13), ("forehead", 12, 13), ("crystal", 17, 12)]
        )
        assert warden.hp == 41

    def test_warden_sword_and_ray(self) -> None:
        warden = fight()[1]["the warden"]
        assert (
            (warden.data["weapon"]["hit"], warden.data["weapon"]["dmg"], warden.data["two_handed"])
            == (3, "1d8+3", "1d10+3")
        )
        assert (warden.data["ray"]["hit"], warden.data["ray"]["dmg"]) == (2, "1d6")

    def test_everyone_on_their_side_passes_for_a_statue_or_bust(self) -> None:
        battle, by = fight()
        assert all(unit.data.get("hidden") for unit in battle.units if not unit.pc)
        assert battle.foes_of(by["Thun"]) == []  # the party targets none of them until they move

    def test_hidden_ones_roll_initiative_with_advantage(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The hidden death's heads roll initiative with advantage; the characters roll plainly."""
        cfg, tactics = gallery.gallery.setup()
        us, room = gallery.gallery.units(cfg)
        battle = gallery.gallery.GalleryFight(us, room, tactics, seed=1)
        seen = lib.testkit.d20s(battle, 10)
        monkeypatch.setattr(battle, "run_sorted", lambda: battle)
        want = [0 if unit.pc else 1 for unit in us]
        battle.run()
        assert seen == want

    def test_party_is_surprised_on_round_1(self) -> None:
        battle, by = fight()
        battle.round = 1
        thun = by["Thun"]
        pos = thun.pos
        battle.turn(thun)
        assert "   Thun is surprised" in battle.lines
        assert thun.reacted  # no reactions either
        assert (thun.pos, thun.turns) == (pos, 0)


class TestFirstHit:  # Joseph, Dec 22 and 23
    """The first hit on the warden goes to its body; after that the party aims at the seals."""
    def test_first_swing_is_at_the_body(self) -> None:
        assert fight()[1]["the warden"].ac == 11

    # not turned aside (Dec 23)
    def test_first_hit_lands_on_the_body_and_does_nothing_then_they_aim_at_the_seals(self) -> None:
        """The first hit lands on the warden's body and harms no seal; after it, hits go to the
        seals at their AC."""
        battle, by = fight()
        warden = by["the warden"]
        battle.acting = by["Thun"]
        battle.hurt(warden, 6, "Thun's quarterstaff")
        assert [part["hp"] for part in warden.data["parts_left"]] == [12, 12, 17]
        assert warden.data["body"] == (2, 6)
        assert warden.ac == 13  # the seals' AC from now on
        battle.hurt(warden, 5, "Thun's quarterstaff")
        assert warden.data["parts_left"][0]["hp"] == 7
        assert warden.data["body"] == (2, 6)

    def test_smite_on_the_first_hit_goes_into_the_body(self) -> None:
        """A smite on the first hit uses up a slot or free smite and goes into the warden's body,
        not a seal."""
        battle, by = fight()
        warden = by["the warden"]
        blaze = by["Blaze"]
        warden.data["hidden"] = False
        lib.testkit.d20s(battle, 15)  # hits AC 11
        slots = blaze.res["slots"] + blaze.res["free_smite"]
        battle.turn(blaze)
        assert blaze.res["slots"] + blaze.res["free_smite"] == slots - 1
        assert [part["hp"] for part in warden.data["parts_left"]] == [12, 12, 17]
        assert any(
            "Blaze's smite deals" in line and "warden's body" in line for line in battle.lines
        )


class TestStagger:  # Joseph, Dec 23 (The Golem: 10 to its body in a round)
    """The warden's stagger: 10 damage to its body in one round staggers it."""
    def setup_method(self) -> None:
        self.fight, self.by = fight()
        self.warden = self.by["the warden"]
        self.warden.data["hidden"] = False
        self.fight.acting = self.by["Blaze"]

    def test_10_to_the_body_in_a_round_staggers_it(self) -> None:
        self.fight.hurt(self.warden, 5, "Blaze's longsword")
        assert not self.warden.data.get("staggered")
        self.fight.hurt(self.warden, 5, "Blaze's smite")
        assert self.warden.data["staggered"]

    def test_9_doesnt(self) -> None:
        self.fight.hurt(self.warden, 4, "Blaze's longsword")
        self.fight.hurt(self.warden, 5, "Blaze's smite")
        assert not self.warden.data.get("staggered")

    def test_only_damage_from_the_same_round_counts(self) -> None:
        self.fight.body(self.warden, 6, "x")
        self.fight.round = 3
        self.fight.body(self.warden, 6, "x")
        assert not self.warden.data.get("staggered")
        assert self.warden.data["body"] == (3, 6)

    def test_staggered_seals_and_crystal_take_double(self) -> None:
        self.warden.data.pop("aiming_body")
        self.warden.data["staggered"] = True
        self.fight.hurt(self.warden, 3, "Thun's quarterstaff")
        assert self.warden.data["parts_left"][0]["hp"] == 6

    def test_staggered_it_loses_its_next_attack_and_then_it_ends(self) -> None:
        """A staggered warden skips its next attack, and then the stagger and its double damage
        end."""
        warden = self.warden
        warden.data.pop("aiming_body")
        warden.data["staggered"] = True
        lib.testkit.d20s(self.fight, 20)
        hp = {unit.name: unit.hp for unit in self.fight.units if unit.pc}
        self.fight.turn(warden)
        assert "   the warden is staggered and doesn't attack" in self.fight.lines
        assert hp == {unit.name: unit.hp for unit in self.fight.units if unit.pc}
        assert not warden.data.get("staggered")
        # no more double damage
        self.fight.hurt(warden, 3, "Thun's quarterstaff")
        assert warden.data["parts_left"][0]["hp"] == 9

    def test_off_with_stagger_false(self) -> None:
        battle, by = fight({"stagger": False})
        warden = by["the warden"]
        battle.acting = by["Blaze"]
        battle.body(warden, 20, "x")
        assert not warden.data.get("staggered")

    def test_crystal_only_after_both_seals(self) -> None:
        """The crystal can be hit only after both seals are broken, and breaking it drops the
        warden."""
        battle, by = fight()
        warden = by["the warden"]
        battle.acting = by["Blaze"]
        warden.data.pop("aiming_body")
        battle.hurt(warden, 12, "x")
        assert warden.data["parts_left"][0]["name"] == "forehead"
        battle.acting = by["Thun"]
        battle.hurt(warden, 12, "x")
        assert warden.data["parts_left"][0]["name"] == "crystal"
        assert warden.ac == 12
        battle.acting = by["Nokka"]
        battle.hurt(warden, 17, "x")
        assert not warden.up


# Joseph, Dec 22: the warden if beside it, else whatever last attacked them
class TestPartyTargets:
    """Whom the party attacks: the warden if beside it, otherwise whatever last attacked them."""
    def test_beside_the_warden_they_go_for_it(self) -> None:
        battle, by = fight()
        by["the warden"].data["hidden"] = False
        assert battle.threat(by["Blaze"]) == "the warden"

    def test_otherwise_whatever_last_attacked_them(self) -> None:
        battle, by = fight()
        for unit in battle.units:
            unit.data["hidden"] = False
        iver = by["Iver"]
        iver.data["attacked_by"] = "Death's head 1"
        assert battle.threat(iver) == "Death's head 1"


class TestHeads:  # Joseph, Dec 22
    """Whom a death's head bites."""
    def setup_method(self) -> None:
        """Everyone in view, bites set to miss, the other heads and characters moved aside, and
        Death's head 1 in Thun's square with Iver beside it."""
        self.fight, self.by = fight()
        for unit in self.fight.units:
            unit.data["hidden"] = False
        # every bite misses: we only want whom it picks
        head = self.head = self.by["Death's head 1"]
        lib.testkit.d20s(self.fight, 1)
        self.by["Death's head 2"].pos = self.by["Death's head 3"].pos = (4, 11)
        for unit in self.fight.units:
            if unit.pc:
                unit.pos = (4, 10)  # out of the way
        self.thun, self.iver = self.by["Thun"], self.by["Iver"]
        head.pos = self.thun.pos = (4, 4)
        self.iver.pos = (4, 5)

    def test_heads_can_stop_in_a_characters_square(self) -> None:
        assert self.thun.pos not in self.fight.taken(self.head)

    def test_bites_whoever_shares_its_square_before_a_caster_beside_it(self) -> None:
        self.fight.casters = {"Iver"}
        lib.haunts.head(self.fight, self.head)
        assert self.head.target is self.thun

    def test_casters_first_among_equals(self) -> None:
        self.fight.casters = {"Iver"}
        self.head.pos = (3, 4)  # both beside it now, neither in its square
        self.thun.pos = (4, 4)
        self.iver.pos = (4, 5)
        lib.haunts.head(self.fight, self.head)
        assert self.head.target is self.iver

    def test_caster_in_its_own_square_first(self) -> None:
        self.fight.casters = {"Iver"}
        self.iver.pos = self.head.pos
        self.thun.pos = (4, 5)
        lib.haunts.head(self.fight, self.head)
        assert self.head.target is self.iver


class TestHarp:  # Joseph, Dec 22 and 23 (Items, the cursed harp)
    """G'Norma and the cursed harp: the save to resist it, the song, the cuts, and being pulled
    off."""
    def setup_method(self) -> None:
        self.fight, self.by = fight()
        self.gnorma = self.by["G'Norma"]

    def harp(
        self, monkeypatch: pytest.MonkeyPatch, saved: bool, perform: int
    ) -> tuple[list[tuple[str, str, int, int]], list[int]]:
        """The harp's pull, with every save coming out as saved and the Performance d20 rolling
        perform (fixed with the test's monkeypatch) -> the saves made (who, ability, DC, advantage)
        and each d20's advantage."""
        calls: list[tuple[str, str, int, int]] = []

        def save(target: lib.engine.Unit, ab: str, dc: int, adv: int = 0) -> bool:
            calls.append((target.name, ab, dc, adv))
            return saved
        monkeypatch.setattr(self.fight, "save", save)
        seen = lib.testkit.d20s(self.fight, perform)
        self.fight.harp_start()
        return calls, seen

    # the pull is magical: Gnome Cunning
    def test_wis_save_dc_14_with_advantage(self, monkeypatch: pytest.MonkeyPatch) -> None:
        calls, _ = self.harp(monkeypatch, True, 20)
        assert calls == [("G'Norma", "wis", 14, 1)]
        assert not self.gnorma.data.get("harping")

    def test_stuck_for_10_rounds_with_a_dc_16_performance_check_at_advantage(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _, seen = self.harp(monkeypatch, False, 9)  # 9 + 7 = 16: she has the song
        assert self.gnorma.data["harping"] == 10
        assert not self.gnorma.data["cut"]
        assert seen == [1]
        _, _ = self.harp(monkeypatch, False, 8)  # 8 + 7 = 15: the strings bite
        assert self.gnorma.data["cut"]

    def test_cut_1d2_a_round_until_the_minute_is_up(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.harp(monkeypatch, False, 1)
        hp = self.gnorma.hp
        for _ in range(10):
            assert self.fight.harp_turn(self.gnorma)
        assert 10 <= hp - self.gnorma.hp <= 20
        assert self.gnorma.data["harping"] == 0
        assert not self.fight.harp_turn(self.gnorma)  # free again

    def test_no_cut_if_she_has_the_song(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.harp(monkeypatch, False, 20)
        hp = self.gnorma.hp
        self.fight.turn(self.gnorma)
        assert self.gnorma.hp == hp

    def test_playing_isnt_casting_a_spell(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.harp(monkeypatch, False, 20)
        self.fight.turn(self.gnorma)
        assert "G'Norma" not in getattr(self.fight, "casters", set())

    def test_pulled_off_only_if_the_strings_cut_her(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """The strongest character beside G'Norma tries to pull her off the harp only once the
        strings are cutting her, with a DC 12 Str check."""
        blaze = self.by["Blaze"]  # beside her, and the strongest there
        self.harp(monkeypatch, False, 20)
        assert not self.fight.harp_turn(blaze)  # she has the song: he fights instead
        self.harp(monkeypatch, False, 1)
        lib.testkit.d20s(self.fight, 8)  # 8 + 3 = 11: not enough
        assert self.fight.harp_turn(blaze)
        assert self.gnorma.data["harping"]
        lib.testkit.d20s(self.fight, 9)  # 9 + 3 = 12: DC 12 Str
        assert self.fight.harp_turn(blaze)
        assert self.gnorma.data["harping"] == 0

    # Joseph, Dec 23 (someone finishing the song isn't simulated)
    def test_the_song_stops_when_she_drops(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.harp(monkeypatch, False, 20)
        self.fight.acting = self.by["Death's head 1"]
        self.fight.hurt(self.gnorma, self.gnorma.hp, "Death's head 1's bite")
        assert not self.gnorma.up
        assert self.gnorma.data["harping"] == 0
        assert not self.fight.harp_turn(self.by["Blaze"])

    def test_only_the_strongest_beside_her_tries(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.harp(monkeypatch, False, 1)
        thun = self.by["Thun"]  # also beside her, but Str 10
        assert not self.fight.harp_turn(thun)


# Joseph, Dec 23 (the standard itself is checked in ../test_fights.py, STANDARDS)
# Accepted until Joseph's refactor (PR #14): one test in this class
@pytest.mark.end_to_end  # pylint: disable-next=too-few-public-methods
class TestStandard:
    def test_four_heads_is_much_deadlier(self) -> None:
        assert gallery.gallery.batch({"heads": 4}, runs=500, seed=11)["win"] < 450

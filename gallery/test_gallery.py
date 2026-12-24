"""python3 -m pytest test_gallery.py  (Joseph's rulings for the Gallery fight, Room 4)"""

import pytest
import gallery
import haunts
from testkit import d20s

pytestmark = [pytest.mark.warden, pytest.mark.deaths_head, pytest.mark.room_4, pytest.mark.present]


def fight(over=None, seed=1):
    """A Gallery fight set up as it starts, ready for single turns: round 2, the harp already
    checked."""
    cfg, t = gallery.setup(over)
    us, g = gallery.units(cfg)
    f = gallery.GalleryFight(us, g, t, seed=seed, log=True)
    f.order = list(us)
    f.round = 2
    f.harp_checked = True
    return f, {u.name: u for u in us}


class TestScene:  # Joseph, Dec 22 and 23
    """How the Gallery fight starts: where everyone stands, the warden's numbers, hiding and
    surprise."""
    def test_three_heads_in_the_corners_and_the_warden_at_the_tower_door(self):
        f, by = fight()
        heads = [u for u in f.units if u.name.startswith("Death's head")]
        assert len(heads) == 3
        assert all(list(h.pos) in gallery.SCENE["heads_at"] and h.hp == 25 for h in heads)
        # at the harp, beside it
        assert by["the warden"].pos == (3, 4)
        assert by["G'Norma"].pos == (3, 5)

    def test_warden_seals_and_crystal_are_12_12_17(self):
        w = fight()[1]["the warden"]
        assert (
            [(p["name"], p["hp"], p["ac"]) for p in w.d["parts_left"]]
            == [("palm", 12, 13), ("forehead", 12, 13), ("crystal", 17, 12)]
        )
        assert w.hp == 41

    def test_warden_sword_and_ray(self):
        w = fight()[1]["the warden"]
        assert (
            (w.d["weapon"]["hit"], w.d["weapon"]["dmg"], w.d["two_handed"])
            == (3, "1d8+3", "1d10+3")
        )
        assert (w.d["ray"]["hit"], w.d["ray"]["dmg"]) == (2, "1d6")

    def test_everyone_on_their_side_passes_for_a_statue_or_bust(self):
        f, by = fight()
        assert all(u.d.get("hidden") for u in f.units if not u.pc)
        assert f.foes_of(by["Thun"]) == []  # the party targets none of them until they move

    def test_hidden_ones_roll_initiative_with_advantage(self):
        cfg, t = gallery.setup()
        us, g = gallery.units(cfg)
        f = gallery.GalleryFight(us, g, t, seed=1)
        seen = d20s(f, 10)
        f.run_sorted = lambda: f
        want = [0 if u.pc else 1 for u in us]
        f.run()
        assert seen == want

    def test_party_is_surprised_on_round_1(self):
        f, by = fight()
        f.round = 1
        thun = by["Thun"]
        pos = thun.pos
        f.turn(thun)
        assert "   Thun is surprised" in f.lines
        assert thun.reacted  # no reactions either
        assert (thun.pos, thun.turns) == (pos, 0)


class TestFirstHit:  # Joseph, Dec 22 and 23
    """The first hit on the warden goes to its body; after that the party aims at the seals."""
    def test_first_swing_is_at_the_body(self):
        assert fight()[1]["the warden"].ac == 11

    # not turned aside (Dec 23)
    def test_first_hit_lands_on_the_body_and_does_nothing_then_they_aim_at_the_seals(self):
        """The first hit lands on the warden's body and harms no seal; after it, hits go to the
        seals at their AC."""
        f, by = fight()
        w = by["the warden"]
        f.acting = by["Thun"]
        f.hurt(w, 6, "Thun's quarterstaff")
        assert [p["hp"] for p in w.d["parts_left"]] == [12, 12, 17]
        assert w.d["body"] == (2, 6)
        assert w.ac == 13  # the seals' AC from now on
        f.hurt(w, 5, "Thun's quarterstaff")
        assert w.d["parts_left"][0]["hp"] == 7
        assert w.d["body"] == (2, 6)

    def test_smite_on_the_first_hit_goes_into_the_body(self):
        """A smite on the first hit uses up a slot or free smite and goes into the warden's body,
        not a seal."""
        f, by = fight()
        w = by["the warden"]
        blaze = by["Blaze"]
        w.d["hidden"] = False
        d20s(f, 15)  # hits AC 11
        slots = blaze.res["slots"] + blaze.res["free_smite"]
        f.turn(blaze)
        assert blaze.res["slots"] + blaze.res["free_smite"] == slots - 1
        assert [p["hp"] for p in w.d["parts_left"]] == [12, 12, 17]
        assert any("Blaze's smite deals" in line and "warden's body" in line for line in f.lines)


class TestStagger:  # Joseph, Dec 23 (The Golem: 10 to its body in a round)
    """The warden's stagger: 10 damage to its body in one round staggers it."""
    def setup_method(self):
        self.f, self.by = fight()
        self.w = self.by["the warden"]
        self.w.d["hidden"] = False
        self.f.acting = self.by["Blaze"]

    def test_10_to_the_body_in_a_round_staggers_it(self):
        self.f.hurt(self.w, 5, "Blaze's longsword")
        assert not self.w.d.get("staggered")
        self.f.hurt(self.w, 5, "Blaze's smite")
        assert self.w.d["staggered"]

    def test_9_doesnt(self):
        self.f.hurt(self.w, 4, "Blaze's longsword")
        self.f.hurt(self.w, 5, "Blaze's smite")
        assert not self.w.d.get("staggered")

    def test_only_damage_from_the_same_round_counts(self):
        self.f.body(self.w, 6, "x")
        self.f.round = 3
        self.f.body(self.w, 6, "x")
        assert not self.w.d.get("staggered")
        assert self.w.d["body"] == (3, 6)

    def test_staggered_seals_and_crystal_take_double(self):
        self.w.d.pop("aiming_body")
        self.w.d["staggered"] = True
        self.f.hurt(self.w, 3, "Thun's quarterstaff")
        assert self.w.d["parts_left"][0]["hp"] == 6

    def test_staggered_it_loses_its_next_attack_and_then_it_ends(self):
        """A staggered warden skips its next attack, and then the stagger and its double damage
        end."""
        w = self.w
        w.d.pop("aiming_body")
        w.d["staggered"] = True
        d20s(self.f, 20)
        hp = {u.name: u.hp for u in self.f.units if u.pc}
        self.f.turn(w)
        assert "   the warden is staggered and doesn't attack" in self.f.lines
        assert hp == {u.name: u.hp for u in self.f.units if u.pc}
        assert not w.d.get("staggered")
        # no more double damage
        self.f.hurt(w, 3, "Thun's quarterstaff")
        assert w.d["parts_left"][0]["hp"] == 9

    def test_off_with_stagger_false(self):
        f, by = fight({"stagger": False})
        w = by["the warden"]
        f.acting = by["Blaze"]
        f.body(w, 20, "x")
        assert not w.d.get("staggered")

    def test_crystal_only_after_both_seals(self):
        """The crystal can be hit only after both seals are broken, and breaking it drops the
        warden."""
        f, by = fight()
        w = by["the warden"]
        f.acting = by["Blaze"]
        w.d.pop("aiming_body")
        f.hurt(w, 12, "x")
        assert w.d["parts_left"][0]["name"] == "forehead"
        f.acting = by["Thun"]
        f.hurt(w, 12, "x")
        assert w.d["parts_left"][0]["name"] == "crystal"
        assert w.ac == 12
        f.acting = by["Nokka"]
        f.hurt(w, 17, "x")
        assert not w.up


# Joseph, Dec 22: the warden if beside it, else whatever last attacked them
class TestPartyTargets:
    """Whom the party attacks: the warden if beside it, otherwise whatever last attacked them."""
    def test_beside_the_warden_they_go_for_it(self):
        f, by = fight()
        by["the warden"].d["hidden"] = False
        assert f.threat(by["Blaze"]) == "the warden"

    def test_otherwise_whatever_last_attacked_them(self):
        f, by = fight()
        for u in f.units:
            u.d["hidden"] = False
        iver = by["Iver"]
        iver.d["attacked_by"] = "Death's head 1"
        assert f.threat(iver) == "Death's head 1"


class TestHeads:  # Joseph, Dec 22
    """Whom a death's head bites."""
    def setup_method(self):
        """Everyone in view, bites set to miss, the other heads and characters moved aside, and
        Death's head 1 in Thun's square with Iver beside it."""
        self.f, self.by = fight()
        for u in self.f.units:
            u.d["hidden"] = False
        # every bite misses: we only want whom it picks
        h = self.h = self.by["Death's head 1"]
        d20s(self.f, 1)
        self.by["Death's head 2"].pos = self.by["Death's head 3"].pos = (4, 11)
        for u in self.f.units:
            if u.pc:
                u.pos = (4, 10)  # out of the way
        self.thun, self.iver = self.by["Thun"], self.by["Iver"]
        h.pos = self.thun.pos = (4, 4)
        self.iver.pos = (4, 5)

    def test_heads_can_stop_in_a_characters_square(self):
        assert self.thun.pos not in self.f.taken(self.h)

    def test_bites_whoever_shares_its_square_before_a_caster_beside_it(self):
        self.f.casters = {"Iver"}
        haunts.head(self.f, self.h)
        assert self.h.target is self.thun

    def test_casters_first_among_equals(self):
        self.f.casters = {"Iver"}
        self.h.pos = (3, 4)  # both beside it now, neither in its square
        self.thun.pos = (4, 4)
        self.iver.pos = (4, 5)
        haunts.head(self.f, self.h)
        assert self.h.target is self.iver

    def test_caster_in_its_own_square_first(self):
        self.f.casters = {"Iver"}
        self.iver.pos = self.h.pos
        self.thun.pos = (4, 5)
        haunts.head(self.f, self.h)
        assert self.h.target is self.iver


class TestHarp:  # Joseph, Dec 22 and 23 (Items, the cursed harp)
    """G'Norma and the cursed harp: the save to resist it, the song, the cuts, and being pulled
    off."""
    def setup_method(self):
        self.f, self.by = fight()
        self.g = self.by["G'Norma"]

    def harp(self, saved, perform):
        calls = []
        self.f.save = lambda t, ab, dc, adv=0: calls.append((t.name, ab, dc, adv)) or saved
        seen = d20s(self.f, perform)
        self.f.harp_start()
        return calls, seen

    def test_wis_save_dc_14_with_advantage(self):  # the pull is magical: Gnome Cunning
        calls, _ = self.harp(True, 20)
        assert calls == [("G'Norma", "wis", 14, 1)]
        assert not self.g.d.get("harping")

    def test_stuck_for_10_rounds_with_a_dc_16_performance_check_at_advantage(self):
        _, seen = self.harp(False, 9)  # 9 + 7 = 16: she has the song
        assert self.g.d["harping"] == 10
        assert not self.g.d["cut"]
        assert seen == [1]
        _, _ = self.harp(False, 8)  # 8 + 7 = 15: the strings bite
        assert self.g.d["cut"]

    def test_cut_1d2_a_round_until_the_minute_is_up(self):
        self.harp(False, 1)
        hp = self.g.hp
        for _ in range(10):
            assert self.f.harp_turn(self.g)
        assert 10 <= hp - self.g.hp <= 20
        assert self.g.d["harping"] == 0
        assert not self.f.harp_turn(self.g)  # free again

    def test_no_cut_if_she_has_the_song(self):
        self.harp(False, 20)
        hp = self.g.hp
        self.f.turn(self.g)
        assert self.g.hp == hp

    def test_playing_isnt_casting_a_spell(self):
        self.harp(False, 20)
        self.f.turn(self.g)
        assert "G'Norma" not in getattr(self.f, "casters", set())

    def test_pulled_off_only_if_the_strings_cut_her(self):
        """The strongest character beside G'Norma tries to pull her off the harp only once the
        strings are cutting her, with a DC 12 Str check."""
        blaze = self.by["Blaze"]  # beside her, and the strongest there
        self.harp(False, 20)
        assert not self.f.harp_turn(blaze)  # she has the song: he fights instead
        self.harp(False, 1)
        d20s(self.f, 8)  # 8 + 3 = 11: not enough
        assert self.f.harp_turn(blaze)
        assert self.g.d["harping"]
        d20s(self.f, 9)  # 9 + 3 = 12: DC 12 Str
        assert self.f.harp_turn(blaze)
        assert self.g.d["harping"] == 0

    # Joseph, Dec 23 (someone finishing the song isn't simulated)
    def test_the_song_stops_when_she_drops(self):
        self.harp(False, 20)
        self.f.acting = self.by["Death's head 1"]
        self.f.hurt(self.g, self.g.hp, "Death's head 1's bite")
        assert not self.g.up
        assert self.g.d["harping"] == 0
        assert not self.f.harp_turn(self.by["Blaze"])

    def test_only_the_strongest_beside_her_tries(self):
        self.harp(False, 1)
        thun = self.by["Thun"]  # also beside her, but Str 10
        assert not self.f.harp_turn(thun)


# Joseph, Dec 23 (the standard itself is checked in ../test_fights.py, STANDARDS)
class TestStandard:
    def test_four_heads_is_much_deadlier(self):
        assert gallery.batch({"heads": 4}, n=500, seed=11)["win"] < 450

"""python3 -m pytest gallery/test_gallery.py  (Joseph's rulings for the Gallery fight, Room 4)"""

import pytest

import gallery.gallery
import lib.engine
import lib.haunts
import lib.settings
import lib.testkit
import party.load

pytestmark = [pytest.mark.warden, pytest.mark.deaths_head, pytest.mark.room_4, pytest.mark.present]

HARPER = "Character 3"  # the harper: third in marching order
STRONG = "Character 2"  # beside the harper at the start, and the strongest there


def plain_party(count: int = 5) -> list[lib.engine.Unit]:
    """count plain characters in marching order, with ability scores: Character 2 has Str 16, and
    Character 3 has advantage on Wis saves (Gnome Cunning)."""
    pcs = lib.testkit.party(count)
    for index, unit in enumerate(pcs):
        unit.data["abilities"] = {**lib.testkit.ZERO, "str": 16 if index == 1 else 10}
    if count >= 3:
        pcs[2].data["save_adv"] = ["wis"]
    return pcs


def fight(
    over: lib.settings.JsonObject | None = None,
    pcs: list[lib.engine.Unit] | None = None,
    seed: int = 1,
) -> tuple[gallery.gallery.GalleryFight, dict[str, lib.engine.Unit]]:
    """A Gallery fight set up as it starts, ready for single turns: round 2, the harp already
    checked."""
    cfg, tactics = gallery.gallery.setup(over)
    us, room = gallery.gallery.units(cfg, plain_party() if pcs is None else pcs)
    battle = gallery.gallery.GalleryFight(us, room, tactics, seed=seed, log=True)
    battle.order = list(us)
    battle.round = 2
    battle.harp_checked = True
    return battle, {unit.name: unit for unit in us}


class TestScene:  # Joseph, Dec 22 and 23
    """How the Gallery fight starts: where everyone stands, hiding and surprise."""
    def test_the_harper_starts_at_the_harp_and_the_rest_in_formation(self) -> None:
        cfg, _ = gallery.gallery.setup()
        us, _ = gallery.gallery.units(cfg, plain_party())
        assert [unit.pos for unit in us if unit.pc] == [(4, 4), (4, 5), (3, 5), (5, 5), (5, 6)]

    def test_the_harper_is_at_the_harps_place_in_marching_order(self) -> None:
        pcs = plain_party()
        assert gallery.gallery.harper_of(pcs, {"harper": 2}) is pcs[1]

    @pytest.mark.parametrize("place, count", [(0, 5), (3, 2)])
    def test_with_no_one_at_that_place_nobody_plays(self, place: int, count: int) -> None:
        battle, by = fight({"harp": {"harper": place}}, pcs=plain_party(count))
        assert battle.harper() is None
        battle.harp_start()
        assert not any(unit.data.get("harping") for unit in by.values())

    def test_nobody_else_starts_on_the_harps_square(self) -> None:
        """A character the formation would put on the harp's square starts on the nearest open
        one."""
        cfg, _ = gallery.gallery.setup({"party_formation": {"front": [3, 5]}})
        us, _ = gallery.gallery.units(cfg, plain_party())
        squares = [unit.pos for unit in us if unit.pc]
        assert squares.count((3, 5)) == 1 and len(set(squares)) == 5

    def test_a_monster_it_has_no_brain_for_is_refused(self) -> None:
        entry = {"monster": {"inherits": "monsters/scarecrow"}}
        with pytest.raises(ValueError, match="no brain"):
            gallery.gallery.foe_unit(entry, True)

    def test_a_warden_with_no_ray_is_refused(self) -> None:
        """The warden always has its Crystal Ray (Joseph, Dec 25)."""
        swords = lib.settings.monster("first_warden").actions[:2]
        entry = {"monster": {"inherits": "monsters/first_warden", "actions": swords}}
        with pytest.raises(ValueError, match="Crystal Ray"):
            gallery.gallery.foe_unit(entry, True)

    def test_everyone_on_their_side_passes_for_a_statue_or_bust(self) -> None:
        battle, by = fight()
        assert all(unit.data.get("hidden") for unit in battle.units if not unit.pc)
        assert battle.foes_of(by["Character 1"]) == []  # the party targets none until they move

    def test_hidden_ones_roll_initiative_with_advantage(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The hidden warden and death's heads roll initiative with advantage; the characters roll
        plainly."""
        cfg, tactics = gallery.gallery.setup()
        us, room = gallery.gallery.units(cfg, plain_party())
        battle = gallery.gallery.GalleryFight(us, room, tactics, seed=1)
        seen = lib.testkit.d20s(battle, 10)
        monkeypatch.setattr(battle, "run_sorted", lambda: battle)
        want = [0 if unit.pc else 1 for unit in us]  # run() sorts us into initiative order
        battle.run()
        assert seen == want

    def test_party_is_surprised_on_round_1(self) -> None:
        battle, by = fight()
        battle.round = 1
        first = by["Character 1"]
        pos = first.pos
        battle.turn(first)
        assert "   Character 1 is surprised" in battle.lines
        assert first.reacted  # no reactions either
        assert (first.pos, first.turns) == (pos, 0)


class TestFirstHit:  # Joseph, Dec 22 and 23
    """The first hit on the warden goes to its body; after that the party aims at the seals."""
    def setup_method(self) -> None:
        self.fight, self.by = fight()
        self.warden = self.by["the warden"]
        self.fight.acting = self.by["Character 1"]

    def test_first_swing_is_at_the_body(self) -> None:
        assert self.warden.ac == self.warden.data["ac"]

    # not turned aside (Dec 23)
    def test_first_hit_lands_on_the_body_and_does_nothing_then_they_aim_at_the_seals(self) -> None:
        """The first hit lands on the warden's body and harms no seal; after it, hits go to the
        seals at their AC."""
        seals = [part["hp"] for part in self.warden.data["parts_left"]]
        self.fight.hurt(self.warden, 6, "Character 1's sword")
        assert [part["hp"] for part in self.warden.data["parts_left"]] == seals
        assert self.warden.data["body"] == (2, 6)
        assert self.warden.ac == self.warden.data["parts_left"][0]["ac"]
        self.fight.hurt(self.warden, 5, "Character 1's sword")
        assert self.warden.data["parts_left"][0]["hp"] == seals[0] - 5
        assert self.warden.data["body"] == (2, 6)

    def test_a_smite_on_the_first_hit_goes_into_the_body(self) -> None:
        """A smite on the first hit harms no seal; it goes into the body, where it can stagger the
        warden."""
        seals = [part["hp"] for part in self.warden.data["parts_left"]]
        self.fight.hurt(self.warden, 6, "Character 1's sword")
        self.fight.hurt(self.warden, 5, "Character 1's smite")
        assert [part["hp"] for part in self.warden.data["parts_left"]] == seals
        assert self.warden.data["staggered"]


class TestStagger:  # Joseph, Dec 23 (The Golem: 10 to its body in a round)
    """The warden's stagger: 10 damage to its body in one round staggers it."""
    def setup_method(self) -> None:
        self.fight, self.by = fight()
        self.warden = self.by["the warden"]
        self.warden.data["hidden"] = False
        self.fight.acting = self.by["Character 1"]

    @pytest.mark.parametrize("smite, staggered", [(5, True), (4, False)])
    def test_10_to_the_body_in_a_round_staggers_it(self, smite: int, staggered: bool) -> None:
        self.fight.hurt(self.warden, 5, "Character 1's sword")
        self.fight.hurt(self.warden, smite, "Character 1's smite")
        assert bool(self.warden.data.get("staggered")) is staggered

    def test_only_damage_from_the_same_round_counts(self) -> None:
        self.fight.body(self.warden, 6, "x")
        self.fight.round = 3
        self.fight.body(self.warden, 6, "x")
        assert not self.warden.data.get("staggered")
        assert self.warden.data["body"] == (3, 6)

    def test_staggered_seals_and_crystal_take_double(self) -> None:
        self.warden.data.pop("aiming_body")
        self.warden.data["staggered"] = True
        seal = self.warden.data["parts_left"][0]["hp"]
        self.fight.hurt(self.warden, 3, "Character 1's sword")
        assert self.warden.data["parts_left"][0]["hp"] == seal - 6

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
        seal = warden.data["parts_left"][0]["hp"]
        self.fight.hurt(warden, 3, "Character 1's sword")  # no more double damage
        assert warden.data["parts_left"][0]["hp"] == seal - 3

    def test_a_stagger_of_0_never_staggers_it(self) -> None:
        self.warden.data["stagger"] = 0
        self.fight.body(self.warden, 20, "x")
        assert not self.warden.data.get("staggered")

    def test_crystal_only_after_both_seals(self) -> None:
        """The crystal can be hit only after both seals are broken, and breaking it drops the
        warden."""
        warden = self.warden
        warden.data.pop("aiming_body")
        for name in ("palm", "forehead", "crystal"):
            part = warden.data["parts_left"][0]
            assert part["name"] == name
            self.fight.hurt(warden, part["hp"], "x")
            if warden.up:
                assert warden.ac == warden.data["parts_left"][0]["ac"]
        assert not warden.up


# Joseph, Dec 22: the warden if beside it, else whatever last attacked them
class TestPartyTargets:
    """Whom the party attacks: the warden if beside it, otherwise whatever last attacked them."""
    def test_beside_the_warden_they_go_for_it(self) -> None:
        battle, by = fight()
        by["the warden"].data["hidden"] = False
        assert battle.threat(by["Character 1"]) == "the warden"

    def test_otherwise_whatever_last_attacked_them(self) -> None:
        battle, by = fight()
        for unit in battle.units:
            unit.data["hidden"] = False
        last = by["Character 5"]  # in the hallway, beside no warden
        last.data["attacked_by"] = "Death's head 1"
        assert battle.threat(last) == "Death's head 1"


class TestHeads:  # Joseph, Dec 22
    """Whom a death's head bites."""
    def setup_method(self) -> None:
        """Everyone in view, bites set to miss, the other heads and characters moved aside, and
        Death's head 1 in Character 1's square with a caster beside it."""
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
        self.near, self.caster = self.by["Character 1"], self.by["Character 5"]
        head.pos = self.near.pos = (4, 4)
        self.caster.pos = (4, 5)
        self.fight.casters = {"Character 5"}

    def test_heads_can_stop_in_a_characters_square(self) -> None:
        assert self.near.pos not in self.fight.taken(self.head)

    def test_bites_whoever_shares_its_square_before_a_caster_beside_it(self) -> None:
        lib.haunts.head(self.fight, self.head)
        assert self.head.target is self.near

    def test_casters_first_among_equals(self) -> None:
        self.head.pos = (3, 4)  # both beside it now, neither in its square
        lib.haunts.head(self.fight, self.head)
        assert self.head.target is self.caster

    def test_caster_in_its_own_square_first(self) -> None:
        self.caster.pos = self.head.pos
        self.near.pos = (4, 5)
        lib.haunts.head(self.fight, self.head)
        assert self.head.target is self.caster


class TestHarp:  # Joseph, Dec 22 and 23 (Items, the cursed harp)
    """The harper and the cursed harp: the save to resist it, the song, the cuts, and being pulled
    off."""
    def setup_method(self) -> None:
        self.fight, self.by = fight()
        self.harper = self.by[HARPER]
        self.harp_settings = self.fight.tactics["harp"]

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
    def test_a_wis_save_with_advantage_for_gnome_cunning(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        calls, _ = self.harp(monkeypatch, True, 20)
        assert calls == [(HARPER, "wis", self.harp_settings["save_dc"], 1)]
        assert not self.harper.data.get("harping")

    def test_stuck_for_10_rounds_with_a_performance_check_at_advantage(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Failing the save, they play for 10 rounds and roll Performance with advantage: meeting
        the DC, they have the song; one short, the strings bite."""
        needed = self.harp_settings["perform_dc"] - self.harp_settings["perform_bonus"]
        _, seen = self.harp(monkeypatch, False, needed)
        assert self.harper.data["harping"] == 10
        assert not self.harper.data["cut"]
        assert seen == [1]
        self.harp(monkeypatch, False, needed - 1)
        assert self.harper.data["cut"]

    def test_no_advantage_on_the_performance_check_if_never_played_before(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self.harp_settings["played_before"] = False
        _, seen = self.harp(monkeypatch, False, 20)
        assert seen == [0]

    def test_cut_1d2_a_round_until_the_minute_is_up(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.harp(monkeypatch, False, 1)
        hp = self.harper.hp
        for _ in range(10):
            assert self.fight.harp_turn(self.harper)
        assert 10 <= hp - self.harper.hp <= 20
        assert self.harper.data["harping"] == 0
        assert not self.fight.harp_turn(self.harper)  # free again

    def test_no_cut_and_no_spell_with_the_song(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.harp(monkeypatch, False, 20)
        hp = self.harper.hp
        self.fight.turn(self.harper)
        assert self.harper.hp == hp
        assert HARPER not in self.fight.casters  # playing isn't casting a spell

    def test_pulled_off_only_if_the_strings_cut(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """The strongest character beside the harper tries to pull them off the harp only once the
        strings are cutting them, with a Str check against the pull DC."""
        strong = self.by[STRONG]
        needed = self.harp_settings["pull_dc"] - 3  # Str 16
        self.harp(monkeypatch, False, 20)
        assert not self.fight.harp_turn(strong)  # the harper has the song: they fight instead
        self.harp(monkeypatch, False, 1)
        lib.testkit.d20s(self.fight, needed - 1)
        assert self.fight.harp_turn(strong)
        assert self.harper.data["harping"]
        lib.testkit.d20s(self.fight, needed)
        assert self.fight.harp_turn(strong)
        assert self.harper.data["harping"] == 0

    @pytest.mark.parametrize("pull, tries", [("always", True), ("never", False)])
    def test_pull_harper_always_or_never(self, pull: str, tries: bool) -> None:
        battle, by = fight({"harp": {"pull_harper": pull}})
        harper = by[HARPER]
        harper.data.update(harping=10, cut=False)
        lib.testkit.d20s(battle, 20)
        assert battle.harp_turn(by[STRONG]) is tries

    # Joseph, Dec 23 (someone finishing the song isn't simulated)
    def test_the_song_stops_when_the_harper_drops(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.harp(monkeypatch, False, 20)
        self.fight.acting = self.by["Death's head 1"]
        self.fight.hurt(self.harper, self.harper.hp, "Death's head 1's bite")
        assert not self.harper.up
        assert self.harper.data["harping"] == 0
        assert not self.fight.harp_turn(self.by[STRONG])

    def test_only_the_strongest_beside_them_tries(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.harp(monkeypatch, False, 1)
        assert not self.fight.harp_turn(self.by["Character 1"])  # also beside them, but Str 10


# Joseph, Dec 23 (the standard itself is checked in ../test_fights.py, STANDARDS)
# Accepted until Joseph's refactor (PR #14): one test in this class
@pytest.mark.end_to_end  # pylint: disable-next=too-few-public-methods
class TestStandard:
    """How the fight's numbers move with its settings."""
    def test_four_heads_is_much_deadlier(self) -> None:
        """A fourth death's head, in the last corner, wins well under 90% of fights."""
        cfg = lib.settings.fight(gallery.gallery.FIGHT).as_dict()
        heads = cfg["groups"][1]
        fourth = {
            **heads["monsters"][0],
            "monster": {"inherits": "monsters/gnashing_deaths_head", "name": "Death's head 4"},
            "position": {"from": "room", "offset": [4, 5, 0]},
        }
        groups = [cfg["groups"][0], {**heads, "monsters": heads["monsters"] + [fourth]}]
        counts = gallery.gallery.batch(party.load.PARTY, 2, {"groups": groups}, runs=500, seed=11)
        assert counts["win"] < 450

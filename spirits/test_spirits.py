"""python3 -m pytest test_spirits.py  (Joseph's rulings for the angry spirits in the Children's
                                      Bedroom, Room 23)
The party here is plain test characters (testkit.party), "Character 1" at the front of the marching
order, so no test depends on who is in Joseph's party."""

import pytest
import spirits
import haunts
import testkit
from testkit import d20s

pytestmark = [
    pytest.mark.carrionette,
    pytest.mark.scarecrow,
    pytest.mark.room_23,
    pytest.mark.present,
]


def monsters(kind, **changes):
    """The fight's groups, with changes to the settings of every monster of one kind (a
    carrionette's soul_swap...)."""
    cfg, _ = spirits.setup()
    return [
        dict(
            g,
            monsters=[
                (
                    dict(m, monster={**m["monster"], **changes})
                    if m["monster"]["inherits"] == f"monsters/{kind}"
                    else m
                )
                for m in g["monsters"]
            ],
        )
        for g in cfg["groups"]
    ]


def crow(by, team):
    """The scarecrow on a team ("front" or "back"), whatever this fight names it."""
    return next(u for u in by.values() if u.d.get("scarecrow") and u.d.get("team") == team)


def toy(by, team):
    """The carrionette on a team ("front" or "back"), whatever this fight names it."""
    return next(u for u in by.values() if u.d.get("needle") and u.d.get("team") == team)


def party(n=5):
    return testkit.party(n)  # the fight puts them in its formation


def fight(over=None, seed=1, n=5):
    """A bedroom fight set up as it starts, with n test characters, ready for single turns (round 1,
    nobody has acted yet)."""
    cfg, t = spirits.setup(over)
    us, g = spirits.units(cfg, party(n))
    f = spirits.BedroomFight(us, g, t, seed=seed, log=True)
    f.order = list(us)
    f.round = 1
    return f, {u.name: u for u in us}


def logs(over=None, seeds=range(1, 31)):
    cfg, _ = spirits.setup(over)
    fights = (spirits.one_fight(party(), over, seed=s) for s in seeds)
    return "\n".join(line for result in fights for line in result["log"])


class TestScene:  # Joseph, Dec 22
    """How the bedroom fight starts: the monsters' numbers, where everyone stands, hiding and
    surprise."""
    def test_two_carrionettes_at_full_hp_and_two_scarecrows_at_ac_13_and_75_percent(self):
        _, by = fight()
        for t in ("front", "back"):
            assert (toy(by, t).hp, toy(by, t).ac, toy(by, t).d["speed_sq"]) == (42, 15, 5)
        for t in ("front", "back"):
            assert (crow(by, t).hp, crow(by, t).ac) == (48, 13)

    @pytest.mark.parametrize("n", [3, 4, 5, 6, 8])
    # Joseph, Dec 23: a team at each end of the party, all four awake at once
    def test_a_pincer_for_any_party_size(self, n):
        """Whatever the party's size, a scarecrow and carrionette team waits beside each end of the
        party, with everyone on their own floor square."""
        f, by = fight(n=n)
        first, last = by["Character 1"], by[f"Character {n}"]
        assert f.grid.late == []
        for team, end in (("front", first), ("back", last)):
            sc, c = crow(by, team), toy(by, team)
            assert f.grid.dist(sc.pos, c.pos) <= 2, team
            assert f.grid.dist(c.pos, end.pos) <= 3, team  # beside its end of the party
        squares = [u.pos for u in f.units]
        # everyone on the floor, one to a square
        assert len(set(squares)) == len(squares) and all(sq in f.grid.cells for sq in squares)

    def test_all_hidden_as_toys(self):  # False Object, and False Appearance run the same way
        f, by = fight()
        assert all(u.d.get("hidden") for u in f.units if not u.pc)
        assert f.foes_of(by["Character 1"]) == []

    def test_hidden_ones_roll_initiative_with_advantage(self, monkeypatch):
        cfg, t = spirits.setup()
        us, g = spirits.units(cfg, party())
        f = spirits.BedroomFight(us, g, t, seed=1)
        seen = d20s(f, 10)
        want = [0 if u.pc else 1 for u in us]
        monkeypatch.setattr(haunts.HauntFight, "run_sorted", lambda s: s)
        f.run()
        assert seen == want

    def test_party_is_surprised_under_2014_rules(self):
        f, by = fight()
        front = by["Character 1"]
        pos = front.pos
        f.turn(front)
        assert "   Character 1 is surprised" in f.lines
        assert front.reacted
        assert (front.pos, front.turns) == (pos, 0)


class TestCarrionettes:  # Joseph, Dec 22: scary little debuffers
    """The carrionettes: whom they go for, their needle, and falling back out of reach."""
    def setup_method(self):
        self.f, self.by = fight()
        self.c = toy(self.by, "back")
        self.front = self.by["Character 1"]
        self.c.move = 5

    def test_never_soul_swap_in_a_fight(self):  # "That would be a major plot point"
        assert "SOUL SWAP" not in logs({"start_cursed": True})
        # so the test can see one
        assert "SOUL SWAP" in logs(
            {"start_cursed": True, "groups": monsters("carrionette", soul_swap=True)}
        )

    @pytest.mark.parametrize("n", [4, 5, 6])
    # Joseph, Dec 23: one team on the first, one on the last
    def test_each_team_goes_for_its_end_of_the_party(self, n):
        f, by = fight(n=n)
        for team, want in (("front", "Character 1"), ("back", f"Character {n}")):
            c = toy(by, team)
            c.move = 5
            d20s(f, 1)
            spirits.carrionette(f, c)
            assert c.claim == want, team

    # the back team moves up when the last one drops
    def test_the_last_character_is_the_last_one_standing(self):
        f, by = fight()
        by["Character 5"].hp = 0
        assert spirits.goes_for(f, crow(by, "back")) is by["Character 4"]

    def test_needles_then_falls_back_out_of_reach(self):
        self.front.pos = (11, 9)
        d20s(self.f, 15)
        spirits.carrionette(self.f, self.c)
        assert any(f"{self.c.name}'s Silver Needle" in line for line in self.f.lines)
        pcs = [x for x in self.f.units if x.pc]
        assert all(self.f.dist(self.c, x) >= 2 for x in pcs)  # never left on the front line

    def test_free_disengage_draws_no_opportunity_attack(self):
        self.front.pos = (11, 9)
        self.c.pos = (12, 9)
        self.c.d["hidden"] = False
        self.c.move = 5
        spirits.fall_back(self.f, self.c)
        assert not self.front.reacted
        assert not any("opportunity attack" in line for line in self.f.lines)

    def test_without_it_falling_back_draws_one(self):
        """Without Nimble Escape, a carrionette falling back draws an opportunity attack."""
        f, by = fight({"groups": monsters("carrionette", nimble_escape=False)})
        c = toy(by, "back")
        front = by["Character 1"]
        front.pos = (11, 9)
        c.pos = (12, 9)
        c.d["hidden"] = False
        c.move = 5
        d20s(f, 1)
        spirits.fall_back(f, c)
        assert any("Character 1: opportunity attack" in line for line in f.lines)

    def test_carrionette_goes_for_whoever_its_scarecrow_scared(self):
        # the front team's
        back = self.by["Character 5"]
        self.f.scare(back, crow(self.by, "front"), "Terrifying Glare")
        assert toy(self.by, "front").d["mark"] == "Character 5"
        assert self.c.d.get("mark") != "Character 5"


# Joseph, Dec 22: the needle alone: -10 ft speed, -1d4 on attack and ability rolls, DC 15 Cha
class TestCurse:
    """The carrionette's needle curse: a DC 15 Cha save, then -10 ft speed and -1d4 on attacks and
    saves."""
    def setup_method(self):
        self.f, self.by = fight()
        self.c = toy(self.by, "back")
        self.front = self.by["Character 1"]
        self.c.move = 5
        self.front.pos = (11, 9)
        self.c.pos = (12, 9)

    def needle(self, saved):
        calls = []
        self.f.save = lambda t, ab, dc, adv=0: calls.append((ab, dc)) or saved
        d20s(self.f, 15)
        self.f.attack(self.c, self.front, self.c.d["weapon"])
        return calls

    def test_dc_15_cha_save_on_a_hit(self):
        assert self.needle(False) == [("cha", 15)]
        assert "cursed" in self.front.fx

    def test_a_made_save_keeps_them_clear(self):
        self.needle(True)
        assert "cursed" not in self.front.fx

    def test_speed_drops_10_ft(self):
        speed = self.front.d.get("speed_sq", 6)
        self.needle(False)
        assert self.front.d["speed_sq"] == speed - 2

    def test_cursed_attacks_lose_a_d4(self, monkeypatch):
        """A cursed character's attack rolls lose 1d4."""
        self.front.fx.add("cursed")
        scarecrow = crow(self.by, "back")
        hits = []

        def rec(_fight, _attacker, _target, w, *_more, **_named):
            return hits.append(w["hit"]) or False
        monkeypatch.setattr(haunts.HauntFight, "attack", rec)
        for _ in range(200):
            self.f.attack(
                self.front,
                scarecrow,
                {"name": "fist", "hit": 6, "dmg": "1", "melee": True, "magic": False, "reach": 5},
            )
        assert set(hits) == {2, 3, 4, 5}

    def test_cursed_saves_lose_a_d4(self):  # the sim's stand-in for ability checks
        self.front.saves["wis"] = 3
        d20s(self.f, 12)  # 12 + 3 = 15 against DC 15
        assert self.f.save(self.front, "wis", 15)
        self.front.fx.add("cursed")
        assert not any(self.f.save(self.front, "wis", 15) for _ in range(100))


class TestScarecrows:  # Joseph, Dec 22
    """The scarecrows: when they glare or claw, and how long their fright lasts."""
    def setup_method(self):
        self.f, self.by = fight()
        self.s = crow(self.by, "back")
        self.front = self.by["Character 1"]
        self.front.pos = (11, 8)  # beside it
        # these are its own rules; the pincer's choice of target is tested below
        self.s.d["goes_for"] = ""

    def test_glares_if_it_acts_before_every_character(self):
        self.f.save = lambda t, ab, dc, adv=0: False
        spirits.scarecrow(self.f, self.s)
        scared = [x for x in self.f.units if x.d.get("scared_until") == self.s.name]
        assert len(scared) == 1
        assert "paralyzed" in scared[0].fx
        assert not self.s.d["hidden"]

    def test_claws_once_a_character_has_acted(self, monkeypatch):
        """Once any character has acted, the scarecrow claws twice at the one beside it instead of
        glaring."""
        self.by["Character 5"].turns = 1
        self.f.save = lambda t, ab, dc, adv=0: True
        swings = []
        monkeypatch.setattr(
            spirits.SpiritFight,
            "attack",
            lambda s, a, t, w, adv=0, extra=None: swings.append(t.name),
        )
        spirits.scarecrow(self.f, self.s)
        assert swings == ["Character 1", "Character 1"]

    def test_fright_lasts_to_the_end_of_its_next_turn(self):
        self.s.brain = lambda f, me: None
        self.f.scare(self.front, self.s, "Terrifying Glare", paralyze=True)
        self.f.turn(self.s)
        assert "paralyzed" in self.front.fx  # the same turn: still scared
        self.f.round = 2
        self.f.turn(self.s)
        assert "paralyzed" not in self.front.fx
        assert self.front.d["scared_until"] is None

    def test_paralyzed_character_loses_their_turn_and_is_hit_with_advantage(self, monkeypatch):
        """A paralyzed character loses their turn, and attacks against them have advantage."""
        self.f.scare(self.front, self.s, "Terrifying Glare", paralyze=True)
        self.f.round = 2
        self.f.turn(self.front)
        assert self.front.turns == 1
        assert "  Character 1 is paralyzed" in self.f.lines
        advs = []
        monkeypatch.setattr(
            haunts.HauntFight,
            "attack",
            lambda s, a, t, w, adv=0, extra=None: advs.append(adv) or False,
        )
        self.f.attack(self.s, self.front, self.s.d["weapon"])
        assert advs == [1]


# each setting of the scarecrow's, as this fight plays it (lib/configs/monsters/scarecrow.*)
class TestScarecrowSettings:
    """Each of the scarecrow's settings, as this fight plays it."""
    def scarecrow(self, **changes):
        # its own rules alone
        f, by = fight({"groups": monsters("scarecrow", **changes)})
        s = crow(by, "back")
        s.d["goes_for"] = ""
        f.save = lambda t, ab, dc, adv=0: False
        swings = []
        f.attack = lambda a, t, w, adv=0, extra=None: swings.append(t.name)
        return f, by, s, swings

    @pytest.mark.parametrize(
        "glare, first_turn, beside, glares",
        [
            ("first turn and out of reach", True, True, True),
            ("first turn and out of reach", False, True, False),
            ("first turn and out of reach", False, False, True),
            ("first turn only", True, True, True),
            ("first turn only", False, False, False),
            ("out of reach only", True, True, False),
            ("out of reach only", False, False, True),
            ("every turn", False, True, True),
            ("never", True, True, False),
            ("never", False, False, False),
        ],
    )
    def test_glare_when(self, glare, first_turn, beside, glares):
        """The glare setting picks when the scarecrow glares (first turn, nobody in reach, every
        turn or never); when it doesn't glare at someone beside it, it claws them twice."""
        f, by, s, swings = self.scarecrow(glare=glare)
        if not first_turn:
            by["Character 5"].turns = 1
        by["Character 1"].pos = (11, 8) if beside else (11, 15)
        if not beside:
            s.move = 0  # it can't get to anyone this turn
        spirits.scarecrow(f, s)
        assert any(x.d.get("scared_until") == s.name for x in f.units) == glares
        if beside and not glares:
            assert swings == ["Character 1", "Character 1"]

    def test_glare_paralyzes_or_only_frightens(self):
        for paralyzes in (True, False):
            f, _, s, _ = self.scarecrow(glare_paralyzes=paralyzes)
            spirits.scarecrow(f, s)
            scared = [x for x in f.units if x.d.get("scared_until") == s.name]
            assert len(scared) == 1 and ("paralyzed" in scared[0].fx) == paralyzes

    def test_claw_dc(self):
        f, by = fight({"groups": monsters("scarecrow", claw_dc=17)})
        s = crow(by, "back")
        t = by["Character 1"]
        t.pos = (11, 8)
        calls = []
        f.save = lambda u, ab, dc, adv=0: calls.append((ab, dc)) or True
        d20s(f, 20)
        f.attack(s, t, s.d["weapon"])
        assert calls == [("wis", 17)]

    def test_claw_target_nearest_not_yet_frightened(self):
        f, by, s, swings = self.scarecrow(glare="never", claw_target="nearest not yet frightened")
        a, b = by["Character 1"], by["Character 2"]
        a.pos, b.pos = (11, 8), (10, 7)
        # the lowest AC in reach, but already frightened
        a.d = dict(a.d, scared_until=crow(by, "front").name)
        a.ac = 1
        spirits.scarecrow(f, s)
        assert swings == ["Character 2", "Character 2"]


# Joseph, Dec 23: the pincer
def test_a_scarecrow_claws_its_end_of_the_party_over_a_closer_one(monkeypatch):
    """The back team's scarecrow claws the last character in the marching order, even with a lower
    AC character beside it."""
    # not its first turn: it claws
    f, by = fight()
    s = crow(by, "back")
    by["Character 5"].turns = 1
    # both beside it; the first has the lower AC
    by["Character 1"].pos = (11, 8)
    by["Character 5"].pos = (12, 7)
    by["Character 1"].ac = 1
    f.save = lambda t, ab, dc, adv=0: True
    swings = []
    monkeypatch.setattr(
        spirits.SpiritFight, "attack", lambda s_, a, t, w, adv=0, extra=None: swings.append(t.name)
    )
    spirits.scarecrow(f, s)
    # the back team's scarecrow goes for the last character
    assert swings == ["Character 5", "Character 5"]


# a name and a description in the fiction (Joseph, Dec 23)
def test_the_fights_changes_reach_its_monsters():
    cfg, _ = spirits.setup()
    _, by = fight()
    for g in cfg["groups"]:
        for m in g["monsters"]:
            u = by[m["monster"]["name"]]
            for k, v in m["monster"].items():
                if k != "inherits":
                    assert u.d[k] == v, (m["monster"]["name"], k)

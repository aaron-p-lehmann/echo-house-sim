"""python3 -m pytest spirits/test_spirits.py  (Joseph's rulings for the angry spirits in the
Children's Bedroom, Room 23)
The party here is plain test characters (testkit.party), "Character 1" at the front of the marching
order, so no test depends on who is in Joseph's party."""

import collections.abc

import pytest
import spirits.spirits
import lib.engine
import lib.haunts
import lib.settings
import lib.testkit

pytestmark = [
    pytest.mark.carrionette,
    pytest.mark.scarecrow,
    pytest.mark.room_23,
    pytest.mark.present,
]


def monsters(kind: str, **changes: object) -> list[lib.settings.JsonObject]:
    """The fight's groups, with changes to the settings of every monster of one kind (a
    carrionette's soul_swap...)."""
    cfg, _ = spirits.spirits.setup()
    return [
        dict(
            group,
            monsters=[
                (
                    dict(entry, monster={**entry["monster"], **changes})
                    if entry["monster"]["inherits"] == f"monsters/{kind}"
                    else entry
                )
                for entry in group["monsters"]
            ],
        )
        for group in cfg["groups"]
    ]


def crow(by: dict[str, lib.engine.Unit], team: str) -> lib.engine.Unit:
    """The scarecrow on a team ("front" or "back"), whatever this fight names it."""
    return next(
        unit for unit in by.values() if unit.data.get("scarecrow") and unit.data.get("team") == team
    )


def toy(by: dict[str, lib.engine.Unit], team: str) -> lib.engine.Unit:
    """The carrionette on a team ("front" or "back"), whatever this fight names it."""
    return next(
        unit for unit in by.values() if unit.data.get("needle") and unit.data.get("team") == team
    )


def party(count: int = 5) -> list[lib.engine.Unit]:
    return lib.testkit.party(count)  # the fight puts them in its formation


def fight(
    over: lib.settings.JsonObject | None = None, seed: int = 1, count: int = 5
) -> tuple[spirits.spirits.BedroomFight, dict[str, lib.engine.Unit]]:
    """A bedroom fight set up as it starts, with count test characters, ready for single turns
    (round 1, nobody has acted yet)."""
    cfg, tactics = spirits.spirits.setup(over)
    us, room = spirits.spirits.units(cfg, party(count))
    battle = spirits.spirits.BedroomFight(us, room, tactics, seed=seed, log=True)
    battle.order = list(us)
    battle.round = 1
    return battle, {unit.name: unit for unit in us}


def logs(
    over: lib.settings.JsonObject | None = None,
    seeds: collections.abc.Iterable[int] = range(1, 31),
) -> str:
    spirits.spirits.setup(over)  # checks the settings
    fights = (spirits.spirits.one_fight(party(), over, seed=seed) for seed in seeds)
    return "\n".join(line for result in fights for line in result["log"])


class TestScene:  # Joseph, Dec 22
    """How the bedroom fight starts: the monsters' numbers, where everyone stands, hiding and
    surprise."""
    def test_two_carrionettes_at_full_hp_and_two_scarecrows_at_ac_13_and_75_percent(self) -> None:
        _, by = fight()
        for team in ("front", "back"):
            assert (
                toy(by, team).hp,
                toy(by, team).ac,
                toy(by, team).data["speed_sq"],
            ) == (42, 15, 5)
        for team in ("front", "back"):
            assert (crow(by, team).hp, crow(by, team).ac) == (48, 13)

    @pytest.mark.parametrize("count", [3, 4, 5, 6, 8])
    # Joseph, Dec 23: a team at each end of the party, all four awake at once
    def test_a_pincer_for_any_party_size(self, count: int) -> None:
        """Whatever the party's size, a scarecrow and carrionette team waits beside each end of the
        party, with everyone on their own floor square."""
        battle, by = fight(count=count)
        first, last = by["Character 1"], by[f"Character {count}"]
        assert battle.grid.late == []
        for team, end in (("front", first), ("back", last)):
            sc, doll = crow(by, team), toy(by, team)
            assert battle.grid.dist(sc.pos, doll.pos) <= 2, team
            assert battle.grid.dist(doll.pos, end.pos) <= 3, team  # beside its end of the party
        squares = [unit.pos for unit in battle.units]
        # everyone on the floor, one to a square
        assert len(set(squares)) == len(squares) and all(sq in battle.grid.cells for sq in squares)

    # False Object, and False Appearance run the same way
    def test_all_hidden_as_toys(self) -> None:
        battle, by = fight()
        assert all(unit.data.get("hidden") for unit in battle.units if not unit.pc)
        assert battle.foes_of(by["Character 1"]) == []

    def test_hidden_ones_roll_initiative_with_advantage(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The hidden spirits roll initiative with advantage; the characters roll plainly."""
        cfg, tactics = spirits.spirits.setup()
        us, room = spirits.spirits.units(cfg, party())
        battle = spirits.spirits.BedroomFight(us, room, tactics, seed=1)
        seen = lib.testkit.d20s(battle, 10)
        want = [0 if unit.pc else 1 for unit in us]
        monkeypatch.setattr(lib.haunts.HauntFight, "run_sorted", lambda self: self)
        battle.run()
        assert seen == want

    def test_party_is_surprised_under_2014_rules(self) -> None:
        battle, by = fight()
        front = by["Character 1"]
        pos = front.pos
        battle.turn(front)
        assert "   Character 1 is surprised" in battle.lines
        assert front.reacted
        assert (front.pos, front.turns) == (pos, 0)


class TestCarrionettes:  # Joseph, Dec 22: scary little debuffers
    """The carrionettes: whom they go for, their needle, and falling back out of reach."""
    def setup_method(self) -> None:
        self.fight, self.by = fight()
        self.carrionette = toy(self.by, "back")
        self.front = self.by["Character 1"]
        self.carrionette.move = 5

    def test_never_soul_swap_in_a_fight(self) -> None:  # "That would be a major plot point"
        assert "SOUL SWAP" not in logs({"start_cursed": True})
        # so the test can see one
        assert "SOUL SWAP" in logs(
            {"start_cursed": True, "groups": monsters("carrionette", soul_swap=True)}
        )

    @pytest.mark.parametrize("count", [4, 5, 6])
    # Joseph, Dec 23: one team on the first, one on the last
    def test_each_team_goes_for_its_end_of_the_party(self, count: int) -> None:
        battle, by = fight(count=count)
        for team, want in (("front", "Character 1"), ("back", f"Character {count}")):
            doll = toy(by, team)
            doll.move = 5
            lib.testkit.d20s(battle, 1)
            spirits.spirits.carrionette(battle, doll)
            assert doll.data["claim"] == want, team

    # the back team moves up when the last one drops
    def test_the_last_character_is_the_last_one_standing(self) -> None:
        battle, by = fight()
        by["Character 5"].hp = 0
        assert lib.engine.goes_for(battle, crow(by, "back")) is by["Character 4"]

    def test_needles_then_falls_back_out_of_reach(self) -> None:
        self.front.pos = (11, 9)
        lib.testkit.d20s(self.fight, 15)
        spirits.spirits.carrionette(self.fight, self.carrionette)
        assert any(f"{self.carrionette.name}'s Silver Needle" in line for line in self.fight.lines)
        pcs = [pc for pc in self.fight.units if pc.pc]
        # never left on the front line
        assert all(self.fight.dist(self.carrionette, pc) >= 2 for pc in pcs)

    def test_free_disengage_draws_no_opportunity_attack(self) -> None:
        self.front.pos = (11, 9)
        self.carrionette.pos = (12, 9)
        self.carrionette.data["hidden"] = False
        self.carrionette.move = 5
        spirits.spirits.fall_back(self.fight, self.carrionette)
        assert not self.front.reacted
        assert not any("opportunity attack" in line for line in self.fight.lines)

    def test_without_it_falling_back_draws_one(self) -> None:
        """Without Nimble Escape, a carrionette falling back draws an opportunity attack."""
        battle, by = fight({"groups": monsters("carrionette", nimble_escape=False)})
        doll = toy(by, "back")
        front = by["Character 1"]
        front.pos = (11, 9)
        doll.pos = (12, 9)
        doll.data["hidden"] = False
        doll.move = 5
        lib.testkit.d20s(battle, 1)
        spirits.spirits.fall_back(battle, doll)
        assert any("Character 1: opportunity attack" in line for line in battle.lines)

    def test_carrionette_goes_for_whoever_its_scarecrow_scared(self) -> None:
        # the front team's
        back = self.by["Character 5"]
        self.fight.scare(back, crow(self.by, "front"), "Terrifying Glare")
        assert toy(self.by, "front").data["mark"] == "Character 5"
        assert self.carrionette.data.get("mark") != "Character 5"


# Joseph, Dec 22: the needle alone: -10 ft speed, -1d4 on attack and ability rolls, DC 15 Cha
class TestCurse:
    """The carrionette's needle curse: a DC 15 Cha save, then -10 ft speed and -1d4 on attacks and
    saves."""
    def setup_method(self) -> None:
        self.fight, self.by = fight()
        self.carrionette = toy(self.by, "back")
        self.front = self.by["Character 1"]
        self.carrionette.move = 5
        self.front.pos = (11, 9)
        self.carrionette.pos = (12, 9)

    def needle(self, monkeypatch: pytest.MonkeyPatch, saved: bool) -> list[tuple[str, int]]:
        """The carrionette's needle hits the front character, with every save coming out as saved
        (fixed with the test's monkeypatch) -> the saves made (ability, DC)."""
        calls: list[tuple[str, int]] = []

        def save(_target: lib.engine.Unit, ab: str, dc: int, _adv: int = 0) -> bool:
            calls.append((ab, dc))
            return saved
        monkeypatch.setattr(self.fight, "save", save)
        lib.testkit.d20s(self.fight, 15)
        self.fight.attack(self.carrionette, self.front, self.carrionette.data["weapon"])
        return calls

    def test_dc_15_cha_save_on_a_hit(self, monkeypatch: pytest.MonkeyPatch) -> None:
        assert self.needle(monkeypatch, False) == [("cha", 15)]
        assert "cursed" in self.front.fx

    def test_a_made_save_keeps_them_clear(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.needle(monkeypatch, True)
        assert "cursed" not in self.front.fx

    def test_speed_drops_10_ft(self, monkeypatch: pytest.MonkeyPatch) -> None:
        speed = self.front.data.get("speed_sq", 6)
        self.needle(monkeypatch, False)
        assert self.front.data["speed_sq"] == speed - 2

    def test_cursed_attacks_lose_a_d4(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """A cursed character's attack rolls lose 1d4."""
        self.front.fx.add("cursed")
        scarecrow = crow(self.by, "back")
        hits: list[int] = []

        def rec(
            _fight: lib.haunts.HauntFight,
            _attacker: lib.engine.Unit,
            _target: lib.engine.Unit,
            weapon: lib.engine.Weapon,
            *_more: object,
            **_named: object,
        ) -> bool:
            hits.append(weapon["hit"])
            return False
        monkeypatch.setattr(lib.haunts.HauntFight, "attack", rec)
        for _ in range(200):
            self.fight.attack(
                self.front,
                scarecrow,
                {
                    "name": "fist",
                    "hit": 6,
                    "dmg": "1",
                    "type": "bludgeoning",
                    "melee": True,
                    "magic": False,
                    "reach": 5,
                },
            )
        assert set(hits) == {2, 3, 4, 5}

    def test_cursed_saves_lose_a_d4(self) -> None:  # the sim's stand-in for ability checks
        self.front.saves["wis"] = 3
        lib.testkit.d20s(self.fight, 12)  # 12 + 3 = 15 against DC 15
        assert self.fight.save(self.front, "wis", 15)
        self.front.fx.add("cursed")
        assert not any(self.fight.save(self.front, "wis", 15) for _ in range(100))


class TestScarecrows:  # Joseph, Dec 22
    """The scarecrows: when they glare or claw, and how long their fright lasts."""
    def setup_method(self) -> None:
        self.fight, self.by = fight()
        self.scarecrow = crow(self.by, "back")
        self.front = self.by["Character 1"]
        self.front.pos = (11, 8)  # beside it
        # these are its own rules; the pincer's choice of target is tested below
        self.scarecrow.data["goes_for"] = ""

    def test_glares_if_it_acts_before_every_character(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A scarecrow that acts before every character glares: one character is paralyzed, and the
        scarecrow is no longer hidden."""
        monkeypatch.setattr(self.fight, "save", lambda target, ab, dc, adv=0: False)
        spirits.spirits.scarecrow(self.fight, self.scarecrow)
        scared = [
            unit
            for unit in self.fight.units
            if unit.data.get("scared_until") == self.scarecrow.name
        ]
        assert len(scared) == 1
        assert "paralyzed" in scared[0].fx
        assert not self.scarecrow.data["hidden"]

    def test_claws_once_a_character_has_acted(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Once any character has acted, the scarecrow claws twice at the one beside it instead of
        glaring."""
        self.by["Character 5"].turns = 1
        monkeypatch.setattr(self.fight, "save", lambda target, ab, dc, adv=0: True)
        swings: list[str] = []
        monkeypatch.setattr(
            spirits.spirits.SpiritFight,
            "attack",
            lambda fight, attacker, target, weapon, adv=0, extra=None: swings.append(target.name),
        )
        spirits.spirits.scarecrow(self.fight, self.scarecrow)
        assert swings == ["Character 1", "Character 1"]

    def test_fright_lasts_to_the_end_of_its_next_turn(self) -> None:
        self.scarecrow.brain = lambda fight, me: None
        self.fight.scare(self.front, self.scarecrow, "Terrifying Glare", paralyze=True)
        self.fight.turn(self.scarecrow)
        assert "paralyzed" in self.front.fx  # the same turn: still scared
        self.fight.round = 2
        self.fight.turn(self.scarecrow)
        assert "paralyzed" not in self.front.fx
        assert self.front.data["scared_until"] is None

    def test_paralyzed_character_loses_their_turn_and_is_hit_with_advantage(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A paralyzed character loses their turn, and attacks against them have advantage."""
        self.fight.scare(self.front, self.scarecrow, "Terrifying Glare", paralyze=True)
        self.fight.round = 2
        self.fight.turn(self.front)
        assert self.front.turns == 1
        assert "  Character 1 is paralyzed" in self.fight.lines
        advs: list[int] = []

        def attack(
            _fight: lib.haunts.HauntFight,
            _attacker: lib.engine.Unit,
            _target: lib.engine.Unit,
            _weapon: lib.engine.Weapon,
            adv: int = 0,
            _extra: str | None = None,
        ) -> bool:
            advs.append(adv)
            return False
        monkeypatch.setattr(lib.haunts.HauntFight, "attack", attack)
        self.fight.attack(self.scarecrow, self.front, self.scarecrow.data["weapon"])
        assert advs == [1]


# each setting of the scarecrow's, as this fight plays it (lib/configs/monsters/scarecrow.*)
class TestScarecrowSettings:
    """Each of the scarecrow's settings, as this fight plays it."""
    def scarecrow(
        self, monkeypatch: pytest.MonkeyPatch, **changes: object
    ) -> tuple[
        spirits.spirits.BedroomFight, dict[str, lib.engine.Unit], lib.engine.Unit, list[str]
    ]:
        """A fight with one scarecrow and its own rules alone (changes on top), where every save
        fails and attacks only note whom they swing at (fixed with the test's monkeypatch) -> the
        fight, its units by name, the scarecrow and the list of swings."""
        battle, by = fight({"groups": monsters("scarecrow", **changes)})
        scarecrow = crow(by, "back")
        scarecrow.data["goes_for"] = ""
        monkeypatch.setattr(battle, "save", lambda target, ab, dc, adv=0: False)
        swings: list[str] = []
        monkeypatch.setattr(
            battle,
            "attack",
            lambda attacker, target, weapon, adv=0, extra=None: swings.append(target.name),
        )
        return battle, by, scarecrow, swings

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
    # pylint: disable-next=too-many-arguments,too-many-positional-arguments
    def test_glare_when(
        self,
        monkeypatch: pytest.MonkeyPatch,
        glare: str,
        first_turn: bool,
        beside: bool,
        glares: bool,
    ) -> None:
        """The glare setting picks when the scarecrow glares (first turn, nobody in reach, every
        turn or never); when it doesn't glare at someone beside it, it claws them twice."""
        battle, by, scarecrow, swings = self.scarecrow(monkeypatch, glare=glare)
        if not first_turn:
            by["Character 5"].turns = 1
        by["Character 1"].pos = (11, 8) if beside else (11, 15)
        if not beside:
            scarecrow.move = 0  # it can't get to anyone this turn
        spirits.spirits.scarecrow(battle, scarecrow)
        assert (
            any(unit.data.get("scared_until") == scarecrow.name for unit in battle.units) == glares
        )
        if beside and not glares:
            assert swings == ["Character 1", "Character 1"]

    def test_glare_paralyzes_or_only_frightens(self, monkeypatch: pytest.MonkeyPatch) -> None:
        for paralyzes in (True, False):
            battle, _, scarecrow, _ = self.scarecrow(monkeypatch, glare_paralyzes=paralyzes)
            spirits.spirits.scarecrow(battle, scarecrow)
            scared = [
                unit for unit in battle.units if unit.data.get("scared_until") == scarecrow.name
            ]
            assert len(scared) == 1 and ("paralyzed" in scared[0].fx) == paralyzes

    def test_claw_dc(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """The scarecrow's claw calls for a Wis save at the claw_dc setting."""
        battle, by = fight({"groups": monsters("scarecrow", claw_dc=17)})
        scarecrow = crow(by, "back")
        target = by["Character 1"]
        target.pos = (11, 8)
        calls: list[tuple[str, int]] = []

        def save(_target: lib.engine.Unit, ab: str, dc: int, _adv: int = 0) -> bool:
            calls.append((ab, dc))
            return True
        monkeypatch.setattr(battle, "save", save)
        lib.testkit.d20s(battle, 20)
        battle.attack(scarecrow, target, scarecrow.data["weapon"])
        assert calls == [("wis", 17)]

    def test_claw_target_nearest_not_yet_frightened(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """With claw_target "nearest not yet frightened", the scarecrow claws the nearest character
        who isn't frightened yet, even past one with a lower AC."""
        battle, by, scarecrow, swings = self.scarecrow(
            monkeypatch, glare="never", claw_target="nearest not yet frightened"
        )
        first, second = by["Character 1"], by["Character 2"]
        first.pos, second.pos = (11, 8), (10, 7)
        # the lowest AC in reach, but already frightened
        first.data = dict(first.data, scared_until=crow(by, "front").name)
        first.ac = 1
        spirits.spirits.scarecrow(battle, scarecrow)
        assert swings == ["Character 2", "Character 2"]


# Joseph, Dec 23: the pincer
def test_a_scarecrow_claws_its_end_of_the_party_over_a_closer_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The back team's scarecrow claws the last character in the marching order, even with a lower
    AC character beside it."""
    # not its first turn: it claws
    battle, by = fight()
    scarecrow = crow(by, "back")
    by["Character 5"].turns = 1
    # both beside it; the first has the lower AC
    by["Character 1"].pos = (11, 8)
    by["Character 5"].pos = (12, 7)
    by["Character 1"].ac = 1
    monkeypatch.setattr(battle, "save", lambda target, ab, dc, adv=0: True)
    swings: list[str] = []
    monkeypatch.setattr(
        spirits.spirits.SpiritFight,
        "attack",
        lambda fight, attacker, target, weapon, adv=0, extra=None: swings.append(target.name),
    )
    spirits.spirits.scarecrow(battle, scarecrow)
    # the back team's scarecrow goes for the last character
    assert swings == ["Character 5", "Character 5"]


# a name and a description in the fiction (Joseph, Dec 23)
def test_the_fights_changes_reach_its_monsters() -> None:
    cfg, _ = spirits.spirits.setup()
    _, by = fight()
    for group in cfg["groups"]:
        for entry in group["monsters"]:
            unit = by[entry["monster"]["name"]]
            for key, value in entry["monster"].items():
                if key != "inherits":
                    assert unit.data[key] == value, (entry["monster"]["name"], key)

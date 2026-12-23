"""python3 -m pytest test_spirits.py  (Joseph's rulings for the angry spirits in the Children's Bedroom, Room 23)"""
import pytest
import spirits, haunts
from testkit import d20s

pytestmark = [pytest.mark.spirits, pytest.mark.carrionette, pytest.mark.scarecrow, pytest.mark.room_23, pytest.mark.present]

def fight(over=None, seed=1):
    """A bedroom fight set up as it starts, ready for single turns (round 1, nobody has acted yet)."""
    cfg, t = spirits.setup(over); us, g = spirits.units(cfg)
    f = spirits._Fight(us, g, t, seed=seed, log=True); f.order = list(us); f.round = 1
    return f, {u.name: u for u in us}

def logs(over=None, seeds=range(1, 31)):
    return "\n".join(l for s in seeds for l in spirits.one_fight(over, seed=s)["log"])

class TestScene:   # Joseph, Dec 22
    def test_two_carrionettes_at_full_hp_and_two_scarecrows_at_ac_13_and_75_percent(self):
        f, by = fight()
        for n in ("Carrionette 1", "Carrionette 2"): assert (by[n].hp, by[n].ac, by[n].d["speed_sq"]) == (42, 15, 5)
        for n in ("Scarecrow 1", "Scarecrow 2"): assert (by[n].hp, by[n].ac) == (48, 13)
    def test_all_four_awake_at_once_one_pair_at_each_end(self):
        f, by = fight()
        assert f.grid.late == []
        assert f.grid.dist(by["Carrionette 1"].pos, by["Scarecrow 1"].pos) <= 1
        assert f.grid.dist(by["Carrionette 2"].pos, by["Scarecrow 2"].pos) <= 1
        assert f.grid.dist(by["Scarecrow 1"].pos, by["Scarecrow 2"].pos) >= 5
    def test_all_hidden_as_toys(self):   # False Object, and False Appearance run the same way
        f, by = fight()
        assert all(u.d.get("hidden") for u in f.units if not u.pc); assert f.foes_of(by["Thun"]) == []
    def test_hidden_ones_roll_initiative_with_advantage(self, monkeypatch):
        cfg, t = spirits.setup(); us, g = spirits.units(cfg); f = spirits._Fight(us, g, t, seed=1)
        seen = d20s(f, 10)
        want = [0 if u.pc else 1 for u in us]
        monkeypatch.setattr(haunts.HauntFight, "run_sorted", lambda s: s); f.run()
        assert seen == want
    def test_party_is_surprised_under_2014_rules(self):
        f, by = fight(); thun = by["Thun"]; pos = thun.pos
        f.turn(thun)
        assert "   Thun is surprised" in f.lines; assert thun.reacted; assert (thun.pos, thun.turns) == (pos, 0)

class TestCarrionettes:   # Joseph, Dec 22: scary little debuffers
    def setup_method(self):
        self.f, self.by = fight(); self.c = self.by["Carrionette 1"]; self.thun = self.by["Thun"]; self.c.move = 5
    def test_never_soul_swap_in_a_fight(self):   # "That would be a major plot point"
        assert "SOUL SWAP" not in logs({"start_cursed": True})
        assert "SOUL SWAP" in logs({"start_cursed": True, "soul_swap": True})   # so the test can see one
    def test_first_one_goes_for_thun(self):
        self.thun.pos = (11, 9); d20s(self.f, 1); spirits.carrionette(self.f, self.c)
        assert self.c.claim == "Thun"
    def test_needles_then_falls_back_out_of_reach(self):
        self.thun.pos = (11, 9); d20s(self.f, 15); spirits.carrionette(self.f, self.c)
        assert any("Carrionette 1's Silver Needle" in l for l in self.f.lines)
        pcs = [x for x in self.f.units if x.pc]
        assert all(self.f.dist(self.c, x) >= 2 for x in pcs)   # never left on the front line
    def test_free_disengage_draws_no_opportunity_attack(self):
        self.thun.pos = (11, 9); self.c.pos = (12, 9); self.c.d["hidden"] = False; self.c.move = 5
        spirits.fall_back(self.f, self.c)
        assert not self.thun.reacted; assert not any("opportunity attack" in l for l in self.f.lines)
    def test_without_it_falling_back_draws_one(self):
        f, by = fight({"nimble_escape": False}); c = by["Carrionette 1"]; thun = by["Thun"]
        thun.pos = (11, 9); c.pos = (12, 9); c.d["hidden"] = False; c.move = 5; d20s(f, 1)
        spirits.fall_back(f, c)
        assert any("Thun: opportunity attack" in l for l in f.lines)
    def test_carrionette_goes_for_whoever_its_scarecrow_scared(self):
        iver = self.by["Iver"]; self.f.scare(iver, self.by["Scarecrow 2"], "Terrifying Glare")
        assert self.by["Carrionette 2"].d["mark"] == "Iver"; assert self.c.d.get("mark") != "Iver"

class TestCurse:   # Joseph, Dec 22: the needle alone: -10 ft speed, -1d4 on attack and ability rolls, DC 15 Cha
    def setup_method(self):
        self.f, self.by = fight(); self.c = self.by["Carrionette 1"]; self.thun = self.by["Thun"]; self.c.move = 5
        self.thun.pos = (11, 9); self.c.pos = (12, 9)
    def needle(self, saved):
        calls = []; self.f.save = lambda t, ab, dc, adv=0: calls.append((ab, dc)) or saved
        d20s(self.f, 15); self.f.attack(self.c, self.thun, self.c.d["weapon"]); return calls
    def test_dc_15_cha_save_on_a_hit(self):
        assert self.needle(False) == [("cha", 15)]; assert "cursed" in self.thun.fx
    def test_a_made_save_keeps_them_clear(self):
        self.needle(True); assert "cursed" not in self.thun.fx
    def test_speed_drops_10_ft(self):
        speed = self.thun.d.get("speed_sq", 6); self.needle(False)
        assert self.thun.d["speed_sq"] == speed - 2
    def test_cursed_attacks_lose_a_d4(self, monkeypatch):
        self.thun.fx.add("cursed"); crow = self.by["Scarecrow 1"]; hits = []
        rec = lambda s, a, t, w, adv=0, extra=None: hits.append(w["hit"]) or False
        monkeypatch.setattr(haunts.HauntFight, "attack", rec)
        for _ in range(200): self.f.attack(self.thun, crow, dict(name="fist", hit=6, dmg="1", melee=True, magic=False, reach=5))
        assert set(hits) == {2, 3, 4, 5}
    def test_cursed_saves_lose_a_d4(self):   # the sim's stand-in for ability checks
        d20s(self.f, 12)   # 12 + 3 = 15 against DC 15
        assert self.f.save(self.thun, "wis", 15)
        self.thun.fx.add("cursed"); assert not any(self.f.save(self.thun, "wis", 15) for _ in range(100))

class TestScarecrows:   # Joseph, Dec 22
    def setup_method(self):
        self.f, self.by = fight(); self.s = self.by["Scarecrow 1"]; self.thun = self.by["Thun"]
        self.thun.pos = (11, 8)   # beside it
    def test_glares_if_it_acts_before_every_character(self):
        self.f.save = lambda t, ab, dc, adv=0: False; spirits.scarecrow(self.f, self.s)
        scared = [x for x in self.f.units if x.d.get("scared_until") == "Scarecrow 1"]
        assert len(scared) == 1; assert "paralyzed" in scared[0].fx
        assert not self.s.d["hidden"]
    def test_claws_once_a_character_has_acted(self, monkeypatch):
        self.by["Iver"].turns = 1; self.f.save = lambda t, ab, dc, adv=0: True; swings = []
        monkeypatch.setattr(spirits.SpiritFight, "attack", lambda s, a, t, w, adv=0, extra=None: swings.append(t.name))
        spirits.scarecrow(self.f, self.s)
        assert swings == ["Thun", "Thun"]
    def test_fright_lasts_to_the_end_of_its_next_turn(self):
        self.s.brain = lambda f, me: None
        self.f.scare(self.thun, self.s, "Terrifying Glare", paralyze=True)
        self.f.turn(self.s); assert "paralyzed" in self.thun.fx   # the same turn: still scared
        self.f.round = 2; self.f.turn(self.s)
        assert "paralyzed" not in self.thun.fx; assert self.thun.d["scared_until"] is None
    def test_paralyzed_character_loses_their_turn_and_is_hit_with_advantage(self, monkeypatch):
        self.f.scare(self.thun, self.s, "Terrifying Glare", paralyze=True); self.f.round = 2
        self.f.turn(self.thun); assert self.thun.turns == 1; assert "  Thun is paralyzed" in self.f.lines
        advs = []
        monkeypatch.setattr(haunts.HauntFight, "attack", lambda s, a, t, w, adv=0, extra=None: advs.append(adv) or False)
        self.f.attack(self.s, self.thun, self.s.d["weapon"])
        assert advs == [1]

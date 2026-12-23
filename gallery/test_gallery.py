"""python3 -m unittest test_gallery  (Joseph's rulings for the Gallery fight, Room 4)"""
import unittest
import gallery, haunts

def fight(over=None, seed=1):
    """A Gallery fight set up as it starts, ready for single turns: round 2, the harp already checked."""
    cfg, t = gallery.setup(over); us, g = gallery.units(cfg)
    f = gallery.GalleryFight(us, g, t, seed=seed, log=True); f.order = list(us); f.round = 2; f.harp_checked = True
    return f, {u.name: u for u in us}

def dice(f, *rolls):
    """Every d20 from now on comes from rolls, in order (the last one repeats); returns the advantage each was rolled with."""
    seen = []; left = list(rolls)
    def d20(adv=0): seen.append(adv); return left.pop(0) if len(left) > 1 else left[0]
    f.d20 = d20; return seen

class Smoke(unittest.TestCase):
    def test_batch_runs_and_repeats(self):
        a = gallery.batch(n=50, seed=3); b = gallery.batch(n=50, seed=3)
        self.assertEqual(a, b); self.assertEqual(a["fights"], 50)
    def test_log(self):
        r = gallery.one_fight(seed=2); self.assertIn(r["result"], ("win", "loss", "timeout", "escaped", "fled")); self.assertTrue(r["log"])

class Scene(unittest.TestCase):   # Joseph, Dec 22 and 23
    def test_three_heads_in_the_corners_and_the_warden_at_the_tower_door(self):
        f, by = fight()
        heads = [u for u in f.units if u.name.startswith("Death's head")]
        self.assertEqual(len(heads), 3)
        self.assertTrue(all(list(h.pos) in gallery.SCENE["heads_at"] and h.hp == 25 for h in heads))
        self.assertEqual(by["the warden"].pos, (3, 4)); self.assertEqual(by["G'Norma"].pos, (3, 5))   # at the harp, beside it
    def test_warden_seals_and_crystal_are_12_12_17(self):
        w = fight()[1]["the warden"]
        self.assertEqual([(p["name"], p["hp"], p["ac"]) for p in w.d["parts_left"]], [("palm", 12, 13), ("forehead", 12, 13), ("crystal", 17, 12)])
        self.assertEqual(w.hp, 41)
    def test_warden_sword_and_ray(self):
        w = fight()[1]["the warden"]
        self.assertEqual((w.d["weapon"]["hit"], w.d["weapon"]["dmg"], w.d["two_handed"]), (3, "1d8+3", "1d10+3"))
        self.assertEqual((w.d["ray"]["hit"], w.d["ray"]["dmg"]), (2, "1d6"))
    def test_everyone_on_their_side_passes_for_a_statue_or_bust(self):
        f, by = fight()
        self.assertTrue(all(u.d.get("hidden") for u in f.units if not u.pc))
        self.assertEqual(f.foes_of(by["Thun"]), [])   # the party targets none of them until they move
    def test_hidden_ones_roll_initiative_with_advantage(self):
        cfg, t = gallery.setup(); us, g = gallery.units(cfg); f = gallery.GalleryFight(us, g, t, seed=1)
        seen = dice(f, 10); f.run_sorted = lambda: f
        want = [0 if u.pc else 1 for u in us]
        f.run()
        self.assertEqual(seen, want)
    def test_party_is_surprised_on_round_1(self):
        f, by = fight(); f.round = 1; thun = by["Thun"]; pos = thun.pos
        f.turn(thun)
        self.assertIn("   Thun is surprised", f.lines); self.assertTrue(thun.reacted)   # no reactions either
        self.assertEqual((thun.pos, thun.turns), (pos, 0))

class FirstHit(unittest.TestCase):   # Joseph, Dec 22 and 23
    def test_first_swing_is_at_the_body(self):
        self.assertEqual(fight()[1]["the warden"].ac, 11)
    def test_first_hit_lands_on_the_body_and_does_nothing_then_they_aim_at_the_seals(self):   # not turned aside (Dec 23)
        f, by = fight(); w = by["the warden"]; f.acting = by["Thun"]
        f.hurt(w, 6, "Thun's quarterstaff")
        self.assertEqual([p["hp"] for p in w.d["parts_left"]], [12, 12, 17]); self.assertEqual(w.d["body"], (2, 6))
        self.assertEqual(w.ac, 13)   # the seals' AC from now on
        f.hurt(w, 5, "Thun's quarterstaff")
        self.assertEqual(w.d["parts_left"][0]["hp"], 7); self.assertEqual(w.d["body"], (2, 6))
    def test_smite_on_the_first_hit_goes_into_the_body(self):
        f, by = fight(); w = by["the warden"]; blaze = by["Blaze"]; w.d["hidden"] = False
        dice(f, 15)   # hits AC 11
        slots = blaze.res["slots"] + blaze.res["free_smite"]
        f.turn(blaze)
        self.assertEqual(blaze.res["slots"] + blaze.res["free_smite"], slots - 1)
        self.assertEqual([p["hp"] for p in w.d["parts_left"]], [12, 12, 17])
        self.assertTrue(any("Blaze's smite deals" in l and "warden's body" in l for l in f.lines))

class Stagger(unittest.TestCase):   # Joseph, Dec 23 (The Golem: 10 to its body in a round)
    def setUp(self):
        self.f, self.by = fight(); self.w = self.by["the warden"]; self.w.d["hidden"] = False; self.f.acting = self.by["Blaze"]
    def test_10_to_the_body_in_a_round_staggers_it(self):
        self.f.hurt(self.w, 5, "Blaze's longsword"); self.assertFalse(self.w.d.get("staggered"))
        self.f.hurt(self.w, 5, "Blaze's smite"); self.assertTrue(self.w.d["staggered"])
    def test_9_doesnt(self):
        self.f.hurt(self.w, 4, "Blaze's longsword"); self.f.hurt(self.w, 5, "Blaze's smite")
        self.assertFalse(self.w.d.get("staggered"))
    def test_only_damage_from_the_same_round_counts(self):
        self.f.body(self.w, 6, "x"); self.f.round = 3; self.f.body(self.w, 6, "x")
        self.assertFalse(self.w.d.get("staggered")); self.assertEqual(self.w.d["body"], (3, 6))
    def test_staggered_seals_and_crystal_take_double(self):
        self.w.d.pop("aiming_body"); self.w.d["staggered"] = True
        self.f.hurt(self.w, 3, "Thun's quarterstaff"); self.assertEqual(self.w.d["parts_left"][0]["hp"], 6)
    def test_staggered_it_loses_its_next_attack_and_then_it_ends(self):
        w = self.w; w.d.pop("aiming_body"); w.d["staggered"] = True; dice(self.f, 20)
        hp = {u.name: u.hp for u in self.f.units if u.pc}
        self.f.turn(w)
        self.assertIn("   the warden is staggered and doesn't attack", self.f.lines)
        self.assertEqual(hp, {u.name: u.hp for u in self.f.units if u.pc}); self.assertFalse(w.d.get("staggered"))
        self.f.hurt(w, 3, "Thun's quarterstaff"); self.assertEqual(w.d["parts_left"][0]["hp"], 9)   # no more double damage
    def test_off_with_stagger_false(self):
        f, by = fight({"stagger": False}); w = by["the warden"]; f.acting = by["Blaze"]
        f.body(w, 20, "x"); self.assertFalse(w.d.get("staggered"))
    def test_crystal_only_after_both_seals(self):
        f, by = fight(); w = by["the warden"]; f.acting = by["Blaze"]; w.d.pop("aiming_body")
        f.hurt(w, 12, "x"); self.assertEqual(w.d["parts_left"][0]["name"], "forehead")
        f.acting = by["Thun"]; f.hurt(w, 12, "x"); self.assertEqual(w.d["parts_left"][0]["name"], "crystal"); self.assertEqual(w.ac, 12)
        f.acting = by["Nokka"]; f.hurt(w, 17, "x"); self.assertFalse(w.up)

class PartyTargets(unittest.TestCase):   # Joseph, Dec 22: the warden if beside it, else whatever last attacked them
    def test_beside_the_warden_they_go_for_it(self):
        f, by = fight(); by["the warden"].d["hidden"] = False
        self.assertEqual(f.threat(by["Blaze"]), "the warden")
    def test_otherwise_whatever_last_attacked_them(self):
        f, by = fight()
        for u in f.units: u.d["hidden"] = False
        iver = by["Iver"]; iver.d["attacked_by"] = "Death's head 1"
        self.assertEqual(f.threat(iver), "Death's head 1")

class Heads(unittest.TestCase):   # Joseph, Dec 22
    def setUp(self):
        self.f, self.by = fight()
        for u in self.f.units: u.d["hidden"] = False
        h = self.h = self.by["Death's head 1"]; dice(self.f, 1)   # every bite misses: we only want whom it picks
        self.by["Death's head 2"].pos = self.by["Death's head 3"].pos = (4, 11)
        for u in self.f.units:
            if u.pc: u.pos = (4, 10)   # out of the way
        self.thun, self.iver = self.by["Thun"], self.by["Iver"]
        h.pos = self.thun.pos = (4, 4); self.iver.pos = (4, 5)
    def test_heads_can_stop_in_a_characters_square(self):
        self.assertNotIn(self.thun.pos, self.f.taken(self.h))
    def test_bites_whoever_shares_its_square_before_a_caster_beside_it(self):
        self.f.casters = {"Iver"}; haunts.head(self.f, self.h)
        self.assertIs(self.h.target, self.thun)
    def test_casters_first_among_equals(self):
        self.f.casters = {"Iver"}; self.h.pos = (3, 4)   # both beside it now, neither in its square
        self.thun.pos = (4, 4); self.iver.pos = (4, 5); haunts.head(self.f, self.h)
        self.assertIs(self.h.target, self.iver)
    def test_caster_in_its_own_square_first(self):
        self.f.casters = {"Iver"}; self.iver.pos = self.h.pos; self.thun.pos = (4, 5); haunts.head(self.f, self.h)
        self.assertIs(self.h.target, self.iver)

class Harp(unittest.TestCase):   # Joseph, Dec 22 and 23 (Items, the cursed harp)
    def setUp(self):
        self.f, self.by = fight(); self.g = self.by["G'Norma"]
    def harp(self, saved, perform):
        calls = []
        self.f.save = lambda t, ab, dc, adv=0: calls.append((t.name, ab, dc, adv)) or saved
        seen = dice(self.f, perform); self.f.harp_start(); return calls, seen
    def test_wis_save_dc_14_with_advantage(self):   # the pull is magical: Gnome Cunning
        calls, _ = self.harp(True, 20)
        self.assertEqual(calls, [("G'Norma", "wis", 14, 1)]); self.assertFalse(self.g.d.get("harping"))
    def test_stuck_for_10_rounds_with_a_dc_16_performance_check_at_advantage(self):
        _, seen = self.harp(False, 9)   # 9 + 7 = 16: she has the song
        self.assertEqual(self.g.d["harping"], 10); self.assertFalse(self.g.d["cut"]); self.assertEqual(seen, [1])
        _, _ = self.harp(False, 8)   # 8 + 7 = 15: the strings bite
        self.assertTrue(self.g.d["cut"])
    def test_cut_1d2_a_round_until_the_minute_is_up(self):
        self.harp(False, 1); hp = self.g.hp
        for _ in range(10): self.assertTrue(self.f.harp_turn(self.g))
        self.assertTrue(10 <= hp - self.g.hp <= 20); self.assertEqual(self.g.d["harping"], 0)
        self.assertFalse(self.f.harp_turn(self.g))   # free again
    def test_no_cut_if_she_has_the_song(self):
        self.harp(False, 20); hp = self.g.hp
        self.f.turn(self.g); self.assertEqual(self.g.hp, hp)
    def test_playing_isnt_casting_a_spell(self):
        self.harp(False, 20); self.f.turn(self.g)
        self.assertNotIn("G'Norma", getattr(self.f, "casters", set()))
    def test_pulled_off_only_if_the_strings_cut_her(self):
        blaze = self.by["Blaze"]   # beside her, and the strongest there
        self.harp(False, 20)
        self.assertFalse(self.f.harp_turn(blaze))   # she has the song: he fights instead
        self.harp(False, 1); dice(self.f, 8)   # 8 + 3 = 11: not enough
        self.assertTrue(self.f.harp_turn(blaze)); self.assertTrue(self.g.d["harping"])
        dice(self.f, 9)   # 9 + 3 = 12: DC 12 Str
        self.assertTrue(self.f.harp_turn(blaze)); self.assertEqual(self.g.d["harping"], 0)
    def test_the_song_stops_when_she_drops(self):   # Joseph, Dec 23 (someone finishing the song isn't simulated)
        self.harp(False, 20); self.f.acting = self.by["Death's head 1"]
        self.f.hurt(self.g, self.g.hp, "Death's head 1's bite")
        self.assertFalse(self.g.up); self.assertEqual(self.g.d["harping"], 0)
        self.assertFalse(self.f.harp_turn(self.by["Blaze"]))
    def test_only_the_strongest_beside_her_tries(self):
        self.harp(False, 1); thun = self.by["Thun"]   # also beside her, but Str 10
        self.assertFalse(self.f.harp_turn(thun))

class Standard(unittest.TestCase):   # Joseph, Dec 23: 97.5% wins, 0.15 deaths a fight (4 heads would be 76%); with staggering, about 97.8% and 0.13
    def test_close_to_the_standard(self):
        r = gallery.batch(n=1000, seed=11)
        self.assertGreaterEqual(r["win"], 950); self.assertLessEqual(r["pc_deaths"], 250)
    def test_four_heads_is_much_deadlier(self):
        self.assertLess(gallery.batch({"heads": 4}, n=500, seed=11)["win"], 450)

if __name__ == "__main__": unittest.main()

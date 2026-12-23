"""python3 -m unittest test_engine   (the rules lib/engine.py says it plays by, one at a time, with the dice fixed)"""
import unittest
import engine, grid, haunts

LABELS = ("engine",)
ZERO = dict(str=0, dex=0, con=0, int=0, wis=0, cha=0)


def foe(name="Foe", hp=30, ac=12, at=(5, 5), hit=4, dmg="1d6+2", reach=5, melee=True, init=0, **d):
    """A plain monster with one weapon and +0 saves."""
    data = dict(weapon=dict(name="claw", hit=hit, dmg=dmg, melee=melee, reach=reach, magic=False), **d)
    u = engine.Unit(name, "foes", hp, ac, init, dict(ZERO), data, engine.brute, {}); u.pos = at; return u

def hero(name="Thun", at=(1, 1)):
    """A character from the level-2 party sheets."""
    u = engine.party(2, [name])[0]; u.pos = at; return u

def room(w=10, h=10, furniture=()):
    r = haunts.box(w, h); r["furniture"] = [dict(name=n, lo=lo, hi=hi) for n, lo, hi in furniture]
    return grid.Grid(r)

def fight(*units, furniture=(), cls=engine.Fight, **tactics):
    return cls(list(units), room(furniture=furniture), tactics, seed=1, log=True)

def d20s(f, *rolls):
    """Every d20 from now on comes from rolls, in order (the last one repeats). Returns the advantage each was rolled with
    (1 advantage, -1 disadvantage, 0 neither)."""
    seen, left = [], list(rolls)
    def d20(adv=0): seen.append(adv); return left.pop(0) if len(left) > 1 else left[0]
    f.d20 = d20; return seen

def damage(f, n):
    """Every damage roll comes out as n. Returns the (dice, crit) of each roll."""
    seen = []
    def roll(expr, crit=False): seen.append((expr, crit)); return n
    f.roll = roll; return seen


class Dice(unittest.TestCase):
    def test_dice_and_modifiers_add_up(self):
        f = fight(); f.rng.randint = lambda lo, hi: hi
        self.assertEqual(f.roll("2d6+3"), 15); self.assertEqual(f.roll("1d4-1"), 3); self.assertEqual(f.roll("7"), 7)
    def test_a_crit_doubles_the_dice_not_the_modifier(self):
        f = fight(); f.rng.randint = lambda lo, hi: hi
        self.assertEqual(f.roll("2d6+3", crit=True), 27)
    def test_advantage_takes_the_higher_d20_and_disadvantage_the_lower(self):
        f = fight(); rolls = iter([5, 17] * 3); f.rng.randint = lambda lo, hi: next(rolls)
        self.assertEqual([f.d20(1), f.d20(-1), f.d20(0)], [17, 5, 5])


class Attacks(unittest.TestCase):
    def setUp(self):
        self.thun = hero(at=(1, 1)); self.foe = foe(at=(2, 1), ac=15)
        self.f = fight(self.thun, self.foe); self.staff = engine.weapon(self.thun.d["melee"], True)   # +6
    def swing(self, roll, **kw):
        seen = d20s(self.f, roll); hit = self.f.attack(self.thun, self.foe, self.staff, **kw); return hit, seen[0]
    def test_meeting_the_ac_hits(self):
        self.assertTrue(self.swing(9)[0]); self.assertFalse(self.swing(8)[0])   # 9 + 6 = 15
    def test_a_natural_20_always_hits_and_crits(self):
        self.foe.ac = 40; rolls = damage(self.f, 3)
        self.assertTrue(self.swing(20)[0]); self.assertEqual(rolls[0], ("1d6+4", True))
    def test_a_natural_1_always_misses(self):
        self.foe.ac = 2; self.assertFalse(self.swing(1)[0])
    def test_hit_damage_comes_off_hp(self):
        damage(self.f, 7); self.swing(15); self.assertEqual(self.foe.hp, 23)
    def test_prone_target_gives_advantage_up_close(self):
        self.foe.fx.add("prone"); self.assertEqual(self.swing(10)[1], 1)
    def test_prone_target_gives_disadvantage_from_further_away(self):
        self.foe.fx.add("prone"); self.foe.pos = (5, 1); dart = engine.weapon(self.thun.d["ranged"], False)
        d20s(self.f, 10); seen = d20s(self.f, 10); self.f.attack(self.thun, self.foe, dart); self.assertEqual(seen[0], -1)
    def test_attacking_while_prone_has_disadvantage(self):
        self.thun.fx.add("prone"); self.assertEqual(self.swing(10)[1], -1)
    def test_advantage_and_disadvantage_cancel(self):
        self.thun.fx.add("prone"); self.foe.fx.add("faerie_fire"); self.assertEqual(self.swing(10)[1], 0)
    def test_faerie_fire_gives_advantage(self):
        self.foe.fx.add("faerie_fire"); self.assertEqual(self.swing(10)[1], 1)
    def test_vicious_mockery_gives_disadvantage_on_one_attack(self):
        self.thun.fx.add("mocked"); self.assertEqual(self.swing(10)[1], -1)
        self.assertNotIn("mocked", self.thun.fx); self.assertEqual(self.swing(10)[1], 0)
    def test_a_ranged_attack_with_an_enemy_beside_you_has_disadvantage(self):
        far = foe("Far", at=(6, 1)); self.f.units.append(far); dart = engine.weapon(self.thun.d["ranged"], False)
        seen = d20s(self.f, 10); self.f.attack(self.thun, far, dart); self.assertEqual(seen[0], -1)
        self.foe.hp = 0; seen = d20s(self.f, 10); self.f.attack(self.thun, far, dart); self.assertEqual(seen[0], 0)   # nobody beside him now
    def test_haste_adds_2_to_ac(self):
        self.foe.fx.add("hasted"); self.assertFalse(self.swing(10)[0]); self.assertTrue(self.swing(11)[0])   # 16 against 17
    def test_bane_takes_a_d4_off_the_roll(self):
        self.thun.fx.add("bane"); damage(self.f, 2); self.assertFalse(self.swing(10)[0])   # 10 + 6 - 2 = 14
    def test_bardic_inspiration_turns_a_close_miss_into_a_hit_and_is_used_up(self):
        self.thun.fx.add("inspired"); damage(self.f, 4); self.assertTrue(self.swing(7)[0])   # 13 + 4
        self.assertNotIn("inspired", self.thun.fx)
    def test_bardic_inspiration_is_kept_when_it_cant_help(self):
        self.thun.fx.add("inspired"); self.assertFalse(self.swing(2)[0]); self.assertIn("inspired", self.thun.fx)   # 8 + 6 < 15
    def test_nobody_attacks_or_is_attacked_while_down(self):
        self.foe.hp = 0; d20s(self.f, 20); self.assertFalse(self.f.attack(self.thun, self.foe, self.staff))
        self.foe.hp = 30; self.thun.hp = 0; self.assertFalse(self.f.attack(self.thun, self.foe, self.staff))


class DeathSaves(unittest.TestCase):
    def setUp(self):
        self.blaze = hero("Blaze"); self.f = fight(self.blaze, foe()); self.blaze.hp = 0
    def roll(self, *rolls):
        d20s(self.f, *rolls)
        for _ in rolls: self.f.turn(self.blaze)
    def test_10_or_more_is_a_success_under_10_a_failure(self):
        self.roll(10, 9); self.assertEqual(self.blaze.ds, [1, 1])
    def test_a_natural_1_is_two_failures(self):
        self.roll(1); self.assertEqual(self.blaze.ds, [0, 2])
    def test_a_natural_20_gets_them_up_at_1_hp(self):
        self.roll(5, 20); self.assertEqual((self.blaze.hp, self.blaze.ds), (1, [0, 0]))
    def test_three_failures_and_they_die(self):
        self.roll(2, 3, 4); self.assertTrue(self.blaze.dead)
    def test_three_successes_and_they_are_stable_and_stop_rolling(self):
        self.roll(15, 15, 15); self.assertIn("stable", self.blaze.fx); self.assertFalse(self.blaze.dead)
        self.roll(1); self.assertEqual(self.blaze.ds, [0, 0])
    def test_damage_while_down_is_a_failed_save_and_wakes_a_stable_character(self):
        self.blaze.fx.add("stable"); self.f.hurt(self.blaze, 5, "a claw")
        self.assertEqual(self.blaze.ds, [0, 1]); self.assertNotIn("stable", self.blaze.fx); self.assertEqual(self.blaze.hp, 0)
    def test_damage_at_or_over_their_maximum_past_0_kills_outright(self):
        b = self.blaze; b.hp = 10; self.f.hurt(b, 10 + b.max - 1, "a big hit"); self.assertFalse(b.dead)
        b.hp, b.ds = 10, [0, 0]; self.f.hurt(b, 10 + b.max, "a bigger hit"); self.assertTrue(b.dead)
    def test_monsters_make_no_death_saves(self):
        m = self.f.units[1]; m.hp = 0; d20s(self.f, 20); self.f.turn(m); self.assertEqual((m.hp, m.ds), (0, [0, 0]))


class Healing(unittest.TestCase):
    def setUp(self):
        self.thun, self.gn = hero("Thun", (1, 1)), hero("G'Norma", (2, 1)); self.foe = foe(at=(8, 8))
        self.f = fight(self.thun, self.gn, self.foe)
    def test_healing_stops_at_the_maximum(self):
        self.thun.hp = 15; self.f.heal(self.thun, 50, "a potion"); self.assertEqual(self.thun.hp, self.thun.max)
    def test_healing_a_downed_character_clears_their_death_saves(self):
        self.thun.hp, self.thun.ds = 0, [2, 2]; self.thun.fx.add("stable")
        self.f.heal(self.thun, 3, "Cure Wounds"); self.assertEqual((self.thun.hp, self.thun.ds), (3, [0, 0])); self.assertNotIn("stable", self.thun.fx)
    def test_the_dead_cant_be_healed(self):
        self.thun.hp = 0; self.thun.dead = True; self.f.heal(self.thun, 5, "Cure Wounds"); self.assertEqual(self.thun.hp, 0)
    def test_a_healer_with_a_slot_heals_a_downed_friend_by_touch(self):
        self.thun.hp = 0; slots = self.gn.res["slots"]; damage(self.f, 6)
        self.f.turn(self.gn)
        self.assertEqual(self.thun.hp, 6); self.assertEqual(self.gn.res["slots"], slots - 1); self.assertEqual(self.gn.res["potion"], 1)
    def test_magic_before_potions(self):   # Joseph, 2026-12-13: with a healer standing, nobody spends a potion on a fallen friend
        self.gn.res["slots"] = 0; self.thun.hp = 0; nokka = hero("Nokka", (1, 2)); self.f.units.append(nokka)
        d20s(self.f, 15); self.f.turn(self.gn)   # G'Norma has no slot left, but Nokka still has Cure Wounds
        self.assertEqual(self.gn.res["potion"], 1); self.assertEqual(self.thun.hp, 0)
    def test_with_no_healer_left_a_potion_goes_to_the_fallen(self):
        self.gn.res["slots"] = 0; self.thun.hp = 0; damage(self.f, 7)
        self.f.turn(self.gn); self.assertEqual((self.gn.res["potion"], self.thun.hp), (0, 7))
    def test_a_hurt_character_with_no_healer_drinks_their_potion(self):
        self.gn.res["slots"] = 0; self.thun.hp = 5; damage(self.f, 7)   # 5 is under 40% of 20
        self.f.turn(self.thun); self.assertEqual((self.thun.res["potion"], self.thun.hp), (0, 12))
    def test_lay_on_hands_gives_a_downed_friend_5(self):   # enough to get them up, keeping the rest of the pool
        blaze = hero("Blaze", (1, 2)); self.f.units.append(blaze); self.thun.hp = 0
        self.f.turn(blaze); self.assertEqual((self.thun.hp, blaze.res["loh"]), (5, 5))
    def test_lay_on_hands_gives_a_standing_friend_what_they_are_missing_from_the_pool(self):
        blaze = hero("Blaze", (1, 2)); self.f.units.append(blaze); self.thun.hp = 6   # 14 missing, a pool of 10
        self.f.turn(blaze); self.assertEqual((self.thun.hp, blaze.res["loh"]), (16, 0))


class Concentration(unittest.TestCase):
    def setUp(self):
        self.gn = hero("G'Norma"); self.foe = foe(at=(3, 3)); self.f = fight(self.gn, self.foe)
        self.f.concentrate(self.gn, "laughing", self.foe); self.foe.laughed_dc = 13
    def test_damage_calls_for_a_con_save_of_10_or_half_the_damage(self):
        seen = []
        self.f.save = lambda t, ab, dc, adv=0: seen.append((t.name, ab, dc)) or True
        self.gn.hp = self.gn.max = 60; self.f.hurt(self.gn, 6, "a claw"); self.f.hurt(self.gn, 30, "a claw")
        self.assertEqual(seen, [("G'Norma", "con", 10), ("G'Norma", "con", 15)])
    def test_a_failed_save_ends_the_spell_on_its_target(self):
        self.f.save = lambda *a, **k: False; self.f.hurt(self.gn, 3, "a claw")
        self.assertIsNone(self.gn.conc); self.assertNotIn("laughing", self.foe.fx)
    def test_dropping_to_0_ends_it(self):
        self.f.hurt(self.gn, 100, "a claw"); self.assertIsNone(self.gn.conc)
    def test_a_new_spell_ends_the_old_one(self):
        self.f.concentrate(self.gn, "bane", self.foe); self.assertNotIn("laughing", self.foe.fx); self.assertIn("bane", self.foe.fx)
    def test_losing_haste_leaves_its_target_unable_to_act_for_a_turn(self):
        f = self.f; f.concentrate(self.gn, "hasted", self.foe); f.drop_conc(self.gn)
        self.assertIn("lethargic", self.foe.fx); pos = self.foe.pos
        f.turn(self.foe); self.assertEqual(self.foe.pos, pos); self.assertNotIn("lethargic", self.foe.fx)


class Laughter(unittest.TestCase):
    def setUp(self):
        self.gn = hero("G'Norma"); self.foe = foe(at=(3, 3)); self.f = fight(self.gn, self.foe)
        self.f.concentrate(self.gn, "laughing", self.foe); self.foe.laughed_dc = 13
    def test_a_laughing_creature_loses_its_turn_and_saves_at_the_end(self):
        pos = self.foe.pos; d20s(self.f, 12); self.f.turn(self.foe)
        self.assertEqual(self.foe.pos, pos); self.assertIn("laughing", self.foe.fx)
        d20s(self.f, 13); self.f.turn(self.foe); self.assertNotIn("laughing", self.foe.fx); self.assertIsNone(self.gn.conc)
    def test_damage_gives_it_a_save_with_advantage(self):
        seen = d20s(self.f, 15); self.f.save = lambda t, ab, dc, adv=0: seen.append(("save", adv)) or True
        self.gn.saves["con"] = 99; self.f.hurt(self.foe, 2, "a dart")
        self.assertIn(("save", 1), seen); self.assertNotIn("laughing", self.foe.fx)


class OpportunityAttacks(unittest.TestCase):
    def setUp(self):
        self.thun = hero(at=(2, 2)); self.foe = foe(at=(3, 2)); self.f = fight(self.thun, self.foe)
        self.thun.move = 6; self.swings = []
        self.f.attack = lambda a, t, w, adv=0, extra=None: self.swings.append((a.name, t.name)) or False
    def walk(self, *squares): self.f.walk(self.thun, [self.thun.pos, *squares])
    def test_leaving_reach_draws_one(self):
        self.walk((1, 2), (0, 2)); self.assertEqual(self.swings, [("Foe", "Thun")]); self.assertTrue(self.foe.reacted)
    def test_moving_while_still_in_reach_draws_none(self):
        self.walk((2, 3)); self.assertEqual(self.swings, [])
    def test_only_one_reaction_a_round(self):
        self.foe.reacted = True; self.walk((1, 2)); self.assertEqual(self.swings, [])
    def test_a_creature_that_saves_its_reaction_lets_them_go(self):
        self.foe.d["saves_reaction"] = True; self.walk((1, 2)); self.assertEqual(self.swings, [])
    def test_no_attack_without_a_clear_line(self):
        f = fight(self.thun, self.foe, furniture=[("table", (2.6, 0), (2.9, 5))]); f.attack = self.f.attack
        f.walk(self.thun, [self.thun.pos, (1, 2)]); self.assertEqual(self.swings, [])
    def test_sentinel_stops_them_where_they_are(self):
        self.foe.d["sentinel"] = True; self.f.attack = lambda *a, **k: True
        self.walk((1, 2), (0, 2)); self.assertEqual(self.thun.pos, (2, 2))
    def test_booming_blade_hurts_the_marked_one_when_it_moves(self):
        self.f.attack = engine.Fight.attack.__get__(self.f); self.thun.fx.add("bb_mark"); damage(self.f, 5)
        self.thun.saves["con"] = 99; self.foe.reacted = True; self.walk((1, 2))
        self.assertEqual(self.thun.hp, 15); self.assertNotIn("bb_mark", self.thun.fx)


class Sight(unittest.TestCase):
    labels = ("grid",)
    WALL = [("screen", (3.2, 0), (3.8, 10))]   # a screen from wall to wall between x=3 and x=4
    def test_furniture_blocks_the_line(self):
        g = room(furniture=self.WALL)
        self.assertFalse(g.sees((2, 2), (5, 2))); self.assertTrue(g.sees((2, 2), (2, 7)))
    def test_a_caster_steps_out_to_where_they_can_see(self):
        iver = hero("Iver", (1, 1)); m = foe(at=(6, 1))
        f = fight(iver, m, furniture=[("pillar", (2.2, 0.6), (4.8, 1.8))]); iver.move = 6
        self.assertFalse(f.sees(iver, m)); self.assertTrue(f.step_to_see(iver, [m])); self.assertTrue(f.sees(iver, m))
    def test_within_needs_the_line_as_well_as_the_distance(self):
        a, b = hero(at=(2, 2)), foe(at=(4, 2)); f = fight(a, b, furniture=self.WALL)
        self.assertEqual(f.dist(a, b), 2); self.assertFalse(f.within(a, b, 2))


class Reactions(unittest.TestCase):
    def test_interception_takes_1d10_plus_proficiency_off_the_damage(self):
        thun, guard, mara = hero(at=(1, 1)), foe("Guard", at=(3, 1), interception=True, prof=2), foe("Mara", at=(2, 1), ac=5)
        f = fight(thun, guard, mara); d20s(f, 15); damage(f, 6)   # the hit is 6; the cut 6 too
        f.attack(thun, mara, engine.weapon(thun.d["melee"], True)); self.assertEqual(mara.hp, 30); self.assertTrue(guard.reacted)
    def test_riposte_answers_a_miss_with_a_superiority_die(self):
        thun = hero(at=(1, 1)); m = foe("Mara", at=(2, 1), ac=30, riposte=True); m.res["sup"] = 2
        f = fight(thun, m); d20s(f, 15); damage(f, 3); f.attack(thun, m, engine.weapon(thun.d["melee"], True))
        self.assertEqual(m.res["sup"], 1); self.assertTrue(m.reacted); self.assertLess(thun.hp, thun.max)


class Brute(unittest.TestCase):
    def test_walks_up_and_attacks(self):
        thun = hero(at=(1, 1)); m = foe(at=(6, 1)); f = fight(thun, m); m.move = 6; seen = d20s(f, 15)
        engine.brute(f, m); self.assertEqual(f.dist(m, thun), 1); self.assertEqual(len(seen), 1)
    def test_keeps_its_target_then_takes_the_lowest_ac_in_reach(self):
        thun, gn = hero(at=(1, 1)), hero("G'Norma", (3, 1)); m = foe(at=(2, 1)); f = fight(thun, gn, m)
        self.assertIs(engine.pick_target(f, m), gn)   # AC 14 before Thun's 17
        m.target = thun; self.assertIs(engine.pick_target(f, m), thun)
    def test_never_picks_a_downed_character(self):
        thun, gn = hero(at=(1, 1)), hero("G'Norma", (8, 8)); m = foe(at=(2, 1)); f = fight(thun, gn, m); thun.hp = 0
        self.assertIs(engine.pick_target(f, m), gn)


class Loading(unittest.TestCase):
    def test_a_monster_moves_at_its_fastest_speed(self):
        self.assertEqual(engine.monster("brass_peryton").d["speed_sq"], 12)   # flies 60 ft
        self.assertEqual(engine.monster("mara_guard").d["speed_sq"], 6)
    def test_its_listed_saves_replace_its_ability_modifiers(self):
        g = engine.monster("mara_guard"); self.assertEqual((g.saves["str"], g.saves["con"]), (5, 2))
    def test_its_first_attack_with_a_bonus_is_its_weapon(self):
        w = engine.monster("ghoul_poison").d["weapon"]; self.assertEqual((w["name"], w["hit"], w["dmg"], w["melee"]), ("Claws", 4, "2d4+2", True))


class Loop(unittest.TestCase):
    def test_the_party_wins_when_every_foe_is_down(self):
        f = fight(hero(), foe()); f.units[1].hp = 0; f.check(); self.assertEqual(f.result, "win")
    def test_the_party_loses_when_all_of_them_are_down(self):
        f = fight(hero(), foe()); f.units[0].hp = 0; f.check(); self.assertEqual(f.result, "loss")
    def test_her_guards_give_up_when_the_leader_falls(self):
        f = fight(hero(), foe("Mara", leader=True), foe("Guard")); f.units[1].hp = 0; f.check(); self.assertEqual(f.result, "win")
    def test_withdraw_when_enough_are_down(self):
        f = fight(hero(), hero("Blaze"), foe(), withdraw_at=1); f.units[0].hp = 0; f.check(); self.assertEqual(f.result, "withdrew")
    def test_a_fight_past_the_round_cap_is_a_timeout(self):
        m = foe(); m.brain = lambda f, me: None; t = hero(); t.brain = lambda f, me: None
        f = fight(t, m, max_rounds=3).run(); self.assertEqual((f.result, f.round), ("timeout", 4))
    def test_initiative_goes_highest_first(self):
        a, b = foe("Slow", init=0, at=(1, 1)), foe("Quick", init=5, at=(8, 8)); t = hero(); t.init = 2
        order = []
        for u in (a, b, t): u.brain = (lambda f, me: order.append(me.name))
        f = fight(t, a, b, max_rounds=1); d20s(f, 10); f.run(); self.assertEqual(order, ["Quick", "Thun", "Slow"])
    def test_batch_counts_every_fight_and_repeats(self):
        mk = lambda: ([hero(at=(1, 1)), foe(at=(4, 4), hp=12)], room())
        a, b = engine.batch(mk, n=25, seed=3), engine.batch(mk, n=25, seed=3)
        self.assertEqual(a, b); self.assertEqual(sum(a[k] for k in ("win", "loss", "escaped", "withdrew", "timeout")), 25)


if __name__ == "__main__": unittest.main()

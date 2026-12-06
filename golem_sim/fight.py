"""One fight against the crystal golem. Rules and their sources: RULES.md; settings: CONFIG.md.

Fight is assembled from topic mixins: characters.py, climbing.py, attacks.py, golem.py, feature_hooks.py.
Class and subclass features are plugins in features/; stage mechanics are plugins in mutations/.
"""
import copy
import random

from .dice import roll
from .mutations import MUTATIONS
from .settings import *  # noqa: F401,F403  (re-exported for run.py and tests)
from .settings import load_stage
from .pc import PC
from .characters import CharacterMixin
from .climbing import ClimbingMixin
from .attacks import AttackMixin
from .golem import GolemMixin
from .feature_hooks import FeatureMixin
from .spellcasting import SpellMixin
from .spellbook import loadout, ROLE_TACTICS
from .moves import run_moves, check_moves
from .healing import heal_low, rescue_possible, heals_left


class Fight(CharacterMixin, ClimbingMixin, AttackMixin, GolemMixin, FeatureMixin, SpellMixin):
    def __init__(self, party_data, scenario, seed, verbose=False, carry=None):
        self.rng = random.Random(seed)
        self.verbose = verbose
        self.log_lines = []
        stage = load_stage(scenario.get("stage"))     # golems/<stage>.json; the scenario overrides it
        own = lambda src, n: src.get("strategies", {}).get(n, {})   # a stage's default plan, then the scenario's
        self.pcs = [PC(n, party_data[n], {**own(stage, n), **own(scenario, n)}) for n in scenario["party"]]
        self.stage = stage.get("name", "built-in defaults")
        self.st = copy.deepcopy({**DEFAULT_STATS, **stage.get("stats", {}), **scenario.get("stats", {})})
        self.seal_steps = False              # heart: seals are coverings worked in fixed steps, not HP
        self.climb_factor = 1.0              # wicker: difficult terrain halves climbing (and maybe flying)
        self.fly_factor = 1.0
        self.climb_dc_bonus = 0              # wicker: difficult terrain makes climb checks harder
        self.melee_targets = set()           # mutation targets a ground character can hit in melee (poppets)
        self.golem_stunned = None            # the monk who stunned it (until the end of their next turn)
        self.stun_fresh = False
        self.countercharm_by = None          # a bard's Countercharm: advantage on saves against fear
        self.turn_id = 0                     # counts characters' turns (once-a-turn features)
        self.slowed = None                   # the caster whose Slow is on the golem
        self.g = {**DEFAULT_GOLEM, **stage.get("golem", {}), **scenario.get("golem", {})}
        self.rules = {**DEFAULT_RULES, **stage.get("rules", {}), **scenario.get("rules", {})}
        self.stake_on_ground = 0
        self.passed_round = None
        if self.rules["stake"]:                         # hand out the stakes
            first = [p for p in self.pcs if p.s["stake"]] + [p for p in self.pcs if p.s["role"] == "climb"]
            for p in list(dict.fromkeys(first))[:self.rules["stakes"]]:
                p.has_stake = True
        carry = carry or {}
        for p in self.pcs:
            p.potions = carry.get("potions", {}).get(p.name, self.rules["potions_each"])
            p.inspiration = bool(self.rules["inspiration"])
        self.cone = []
        seals = self.rules["seals"]
        if isinstance(seals, dict):                 # by party level: {"6": [...], "7": [...]}, the highest at or below it
            lvl = max(p.d.get("level", 0) for p in self.pcs)
            seals = seals[max((k for k in seals if int(k) <= lvl), key=int, default=min(seals, key=int))]
        self.seals = {s: self.rules["seal_hp"] for s in seals}
        self.crystal = self.rules["crystal_hp"]
        for seal in carry.get("broken", []):        # broken seals stay broken between attempts
            self.seals[seal] = 0
        self.pool = self.st["legendary_pool"]
        self.round = 0
        self.body_dmg = 0
        self.sweep_block = False
        self.skip_shake = False
        self.faerie_fire = None   # caster's name while active
        self.ff_target = None     # what it lights (one seal, the crystal or the body)
        self.bane = None
        self.swats = 0
        self.result = {"seal_broken": {}, "staggers": 0, "sweeps": 0, "sweeps_blocked": 0, "swats": 0}
        self.over = None          # "win", or a loss: "wipe", "retreat", "timeout"
        ms = lambda src, m: src.get("mutation_settings", {}).get(m, {})
        self.mutations = [MUTATIONS[m](self, {**ms(stage, m), **ms(scenario, m)}) for m in stage.get("mutations", [])]
        self.bonus_used = False   # current PC has used their bonus action
        self.blocked_logged = False
        self.check_areas()
        if self.rules["auto_loadout"]:                  # from level 3: spells from each caster's tactics
            for p in self.pcs:
                if p.d.get("level", 2) > 2 and p.d.get("spell_mod") is not None and not p.d.get("fixed_spells"):
                    p.d = {**p.d, "spells": loadout(p.d, p.s["tactics"] or ROLE_TACTICS.get(p.s["role"], []))}
        for p in self.pcs:
            check_moves(p)
        self.add_features()
        self.prebuff()

    def log(self, msg):
        if self.verbose:
            self.log_lines.append(f"R{self.round} {msg}")

    def climbers(self):
        return [p for p in self.pcs if p.up and p.zone is not None]

    def check_areas(self):
        # shares_area: each name another character in the fight, at most four, and in the same starting area
        for p in self.pcs:
            for n in p.s["shares_area"]:
                q = next((x for x in self.pcs if x.name == n), None)
                if q is None or q is p or len(p.s["shares_area"]) > 4:
                    raise ValueError(f"{p.name}'s shares_area {p.s['shares_area']}: up to four other characters in the fight")
                a, b = p.s["area"], q.s["area"]
                if "golem" not in (a, b) and a != b and "ceiling" in (a, b):
                    raise ValueError(f"{p.name} stands with {n}, but one is under the ceiling ('{a}', '{b}')")

    def spot(self, p):
        # where a ground character stands now (ducking for cover or being blown about changes it)
        return "golem" if p.zone is not None else "ceiling" if p.covered else "sword" if p.near else "open"

    def together(self, a, b):
        # are a and b standing together on the ground? (either one's shares_area lists the other, same area now)
        # the sword's reach and the open count as one stretch of floor (Joseph); the ceiling is apart
        sa, sb = self.spot(a), self.spot(b)
        return (a.zone is None and b.zone is None and not a.airborne and not b.airborne and (sa == sb or "ceiling" not in (sa, sb))
                and (b.name in a.s["shares_area"] or a.name in b.s["shares_area"]))

    def groups(self):
        # each conscious ground character with everyone standing with them (downed ones too), biggest first by
        # how many are conscious (Joseph: unconscious characters don't count toward drawing the Sweep)
        g = [[p] + [q for q in self.ground() if q is not p and self.together(p, q)] for p in self.ground() if p.up]
        return sorted(g, key=lambda x: (sum(p.up for p in x), sum(p.window_dmg for p in x)), reverse=True)

    def ground(self):
        return [p for p in self.pcs if not p.dead and p.zone is None]

    def end_check(self):
        if self.crystal <= 0:
            self.over = "win"
        elif not any(p.up for p in self.pcs):
            self.over = "wipe"
        return self.over

    def pc_turn(self, pc):
        if pc.dead:
            return
        if not pc.up:
            if not pc.stable:
                self.death_save(pc)
            return
        self.bonus_used = False
        self.turn_id += 1
        pc.bb_mark = None                                # Booming Blade lasts until the caster's next turn
        if pc.heroism:
            pc.temp = max(pc.temp, 2)
        self.log(f"{pc.name} ({pc.hp} HP, {pc.where}):")
        self.hook("pc_turn_start", pc)
        self.breathe(pc)
        if not pc.up:
            return
        if self.countercharm_by is pc:
            self.countercharm_by = None                    # ends at the start of her next turn (she may renew it)
        if pc.paralyzed:
            self.log(f"  {pc.name} is paralyzed")
            return
        if self.first(pc, "clear_condition"):            # e.g. Stillness of Mind: the action ends fear
            return
        if pc.restrained and pc.vine_held and any(m.s.get("vine_escape") == "bonus" for m in self.mutations
                                                   if hasattr(m, "post_break_fall")):
            bonus = max(pc.d["athletics"], pc.d["str_mod"], pc.d["acrobatics"])
            self.bonus_used = True                       # slipping out of the vines: a bonus action
            if self.check(pc, bonus, pc.restrain_dc, "slip free of the vines (bonus action)") >= 0:
                pc.restrained = pc.vine_held = False
                self.log(f"  {pc.name} slips free of the vines")
        if pc.restrained:                                # heal someone in reach, else the action to break free
            if self.hook("prisoner_turn", pc):              # e.g. smashing out of the wicker cage
                return
            if pc.palm_held and self.seals.get("palm", 0) > 0 and pc.has_stake:
                self.hit_target(pc, "palm", climber=True)    # held in the hand: smash the palm seal from inside it
                if self.seals.get("palm", 0) <= 0:
                    pc.restrained = pc.palm_held = False
                    self.log(f"  the hand opens as the palm seal breaks: {pc.name} is free")
                return
            if heal_low(self, pc):
                return
            bonus = max(pc.d["athletics"], pc.d["str_mod"], pc.d["acrobatics"] if (pc.vine_held or pc.poppet_hold) else -99)
            if self.check(pc, bonus, pc.restrain_dc, "check to break free") >= 0:
                pc.restrained = pc.vine_held = pc.poppet_hold = False
                self.log(f"  {pc.name} breaks free")
                if pc.prone:                             # free to move again: stand up (out of deep blood)
                    pc.prone = False
                    self.log(f"  {pc.name} stands up")
                if pc.palm_held:                         # out of the hand: climb off the palm with the movement
                    pc.palm_held = False
                    if self.climb_check(pc, "climb off the palm to the Shoulders") >= 0:
                        pc.zone = ZONES.index("Shoulders")
            return
        if pc.zone is not None and pc.s["role"] != "climb":   # a groundling left on the golem (out of the cage)
            self.climber_turn(pc, descend=True)
            return
        if self.first(pc, "turn_start"):                 # e.g. Sacred Weapon, building the cannon: the action
            self.features_turn_end(pc)
            return
        run_moves(self, pc)                              # the role's moves (moves.py)
        self.features_turn_end(pc)

    def features_turn_end(self, pc):
        # the bonus action's last chance: the cannon, the steel defender
        if pc.up and not self.over:
            for ft in pc.feats:
                ft.turn_end()

    def hook(self, name, *args):
        # call a mutation hook on every mutation -> True if any returned True
        return any([getattr(m, name)(*args) for m in self.mutations])

    def run(self):
        order = [(roll(self.rng, "1d20") + p.d["init"], self.rng.random(), p) for p in self.pcs]
        order.append((roll(self.rng, "1d20") + self.st["initiative"], self.rng.random(), "golem"))
        order.append((20, -1, "lair"))                     # initiative 20, loses ties
        for m in self.mutations:
            order += [(a.init, self.rng.random(), a) for a in m.actors()]
        order.sort(key=lambda t: (t[0], t[1]), reverse=True)
        self.log("Initiative: " + ", ".join(f"{a if isinstance(a, str) else a.name} {i}" for i, _, a in order))
        while not self.over:
            self.round += 1
            if self.round > self.rules["max_rounds"]:
                self.over = "timeout"
                self.log("Round limit reached: a loss (timeout)")
                break
            self.body_dmg = 0
            self.swats = 0
            self.blocked_logged = False
            self.hook("round_start")
            for _, _, actor in order:
                if actor == "lair":
                    if not self.hook("lair_action") and self.round % 2 == 1:
                        self.quake()
                elif actor == "golem":
                    self.golem_turn()
                    self.slow_save()
                elif not isinstance(actor, PC):                # a mutation's creature
                    actor.turn()
                    if not self.end_check():
                        self.legendary()
                else:
                    if self.should_retreat():
                        self.over = "retreat"
                        self.log("The party RETREATS, carrying the fallen")
                        break
                    self.pc_turn(actor)
                    self.pass_stake(actor, order)
                    if self.golem_stunned is actor:        # Stunning Strike lasts until the end of the monk's next turn
                        if self.stun_fresh:
                            self.stun_fresh = False
                        else:
                            self.golem_stunned = None
                            self.log("  the golem is no longer stunned")
                    if not self.end_check():
                        self.legendary()
                if actor != "lair" and not self.end_check():
                    self.hook("turn_end", actor)
                if self.end_check():
                    break
        self.log(f"FIGHT OVER: {self.over.upper()} after {self.round} rounds")
        return self.summary()

    def pass_stake(self, pc, order):
        # rule stake_pass (Joseph): a holder on the ground hands the stake on to the next ground ally to act
        if not (self.rules["stake_pass"] and self.rules["stake_ground_dice"] and pc.has_stake and pc.zone is None
                and pc.s["role"] != "climb"):
            return                                       # (a climber keeps it to climb back up)
        if self.rules["stake_pass"] == "once_a_round" and self.passed_round == self.round:
            return
        self.passed_round = self.round
        pcs = [a for _, _, a in order if isinstance(a, PC)]
        i = pcs.index(pc)
        for p in pcs[i + 1:] + pcs[:i]:
            if p.up and p.zone is None and not p.restrained and p.s["role"] != "climb":
                pc.has_stake, p.has_stake = False, True
                self.log(f"  {pc.name} passes the stake to {p.name}")
                return

    def should_retreat(self):
        n = self.rules["retreat_when_down"]
        # Joseph: only once nobody can bring the downed back (no potions, healing spells or Lay on Hands left)
        down = sum(not p.up for p in self.pcs)
        if n is None or down < n or not any(p.up for p in self.pcs):
            return False
        low = self.rules["retreat_heals_left"]
        if low == "fewer_than_down":                     # not enough heals left to bring every downed character back
            return heals_left(self) < down
        return not rescue_possible(self) if low is None else heals_left(self) <= low

    def summary(self):
        r = self.result
        r.update({
            "win": self.over == "win",
            "rounds": self.round,
            "dropped": [p.name for p in self.pcs if p.dropped],
            "dead": [p.name for p in self.pcs if p.dead],
            "damage_taken": {p.name: p.taken for p in self.pcs},
            "outcome": self.over,
            "broken": [s for s in self.seals if self.seals[s] <= 0],
            "potions": {p.name: p.potions for p in self.pcs},
        })
        return r


def campaign(party_data, scenario, seed, verbose=False):
    # one or more attempts at the golem (rules.attempts), with retreats -> (combined result, log lines)
    rules = {**DEFAULT_RULES, **load_stage(scenario.get("stage")).get("rules", {}), **scenario.get("rules", {})}
    carry, total, log, dead = {}, None, [], []
    for attempt in range(1, rules["attempts"] + 1):
        party = [n for n in scenario["party"] if n not in dead]
        fight = Fight(party_data, {**scenario, "party": party}, seed * 10 + attempt, verbose, carry)
        r = fight.run()
        log += [f"--- Attempt {attempt} ---"] + fight.log_lines
        dead += r["dead"]
        if total is None:
            total = {**r, "seal_broken": {}, "dropped": set(), "damage_taken": dict.fromkeys(scenario["party"], 0)}
        else:
            for k in ("staggers", "sweeps", "sweeps_blocked", "swats", "rounds"):
                total[k] += r[k]
        for seal, rnd in r["seal_broken"].items():
            total["seal_broken"][seal] = rnd if attempt == 1 else total["rounds"] - r["rounds"] + rnd
        total["dropped"] |= set(r["dropped"])
        for n, d in r["damage_taken"].items():
            total["damage_taken"][n] += d
        carry = {"broken": r["broken"], "potions": r["potions"]}
        if r["outcome"] != "retreat":
            break
    total.update({"win": r["win"], "dead": dead, "dropped": sorted(total["dropped"]), "attempts": attempt,
                  "outcome": r["outcome"]})
    for k in ("broken", "potions"):
        total.pop(k, None)
    return total, log


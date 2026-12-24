"""One fight against the crystal golem. Rules and their sources: RULES.md; settings: CONFIG.md.

Fight is assembled from topic mixins: characters.py, climbing.py, attacks.py, golem.py,
feature_hooks.py. Class and subclass features are plugins in features/; stage mechanics are plugins
in mutations/.
"""

import copy
import random

from .dice import roll
from .mutations import MUTATIONS
from .settings import DEFAULT_GOLEM, DEFAULT_RULES, DEFAULT_STATS, ZONES, load_stage, at_level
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

RESOURCES = {
    "ki": "ki",
    "sorcery_points": "sp",
    "lay_on_hands": "loh",
    "bardic_inspiration": "bi_uses",
    # scenario "start" key -> PC attribute
    "free_smite": "free_smite",
    "potions": "potions",
}


class Fight(CharacterMixin, ClimbingMixin, AttackMixin, GolemMixin, FeatureMixin, SpellMixin):
    """One fight against the crystal golem: party_data and scenario set up the party, stage and
    plans, seed makes the dice reproducible, and verbose keeps a log."""
    def __init__(self, party_data, scenario, seed, verbose=False):
        self.rng = random.Random(seed)
        self.verbose = verbose
        self.log_lines = []
        # golems/<stage>.json; the scenario overrides it
        stage = load_stage(scenario.get("stage"))
        stage = at_level(stage, max(party_data[n].get("level", 0) for n in scenario["party"]))

        # a stage's default plan, then the scenario's
        def own(src, n):
            return src.get("strategies", {}).get(n, {})
        self.pcs = [
            PC(n, party_data[n], {**own(stage, n), **own(scenario, n)}) for n in scenario["party"]
        ]
        self.stage = stage.get("name", "built-in defaults")
        self.st = copy.deepcopy(
            {**DEFAULT_STATS, **stage.get("stats", {}), **scenario.get("stats", {})}
        )
        # heart: the ground team can work coverings too (one step a turn)
        self.ground_steps = False
        # heart: seals are coverings worked in fixed steps, not HP
        self.seal_steps = False
        self.climb_dc_bonus = 0  # wicker: difficult terrain makes climb checks harder
        # mutation targets a ground character can hit in melee (poppets)
        self.melee_targets = set()
        # the monk who stunned it (until the end of their next turn)
        self.golem_stunned = None
        self.stun_fresh = False
        # a bard's Countercharm: advantage on saves against fear
        self.countercharm_by = None
        self.turn_id = 0  # counts characters' turns (once-a-turn features)
        self.slowed = None  # the caster whose Slow is on the golem
        self.g = {**DEFAULT_GOLEM, **stage.get("golem", {}), **scenario.get("golem", {})}
        self.rules = {**DEFAULT_RULES, **stage.get("rules", {}), **scenario.get("rules", {})}
        self.stake_on_ground = 0
        if self.rules["stake"]:  # hand out the stakes
            first = (
                [p for p in self.pcs if p.s["stake"]]
                + [p for p in self.pcs if p.s["role"] == "climb"]
            )
            for p in list(dict.fromkeys(first))[: self.rules["stakes"]]:
                p.has_stake = True
        for p in self.pcs:
            p.potions = self.rules["potions_each"]
            p.inspiration = bool(self.rules["inspiration"])
        self.cone = []
        seals = self.rules["seals"]
        # by party level: {"6": [...], "7": [...]}, the highest at or below it
        if isinstance(seals, dict):
            lvl = max(p.d.get("level", 0) for p in self.pcs)
            seals = seals[
                max((k for k in seals if int(k) <= lvl), key=int, default=min(seals, key=int))
            ]
        self.seals = {s: self.rules["seal_hp"] for s in seals}
        self.crystal = self.rules["crystal_hp"]
        self.pool = self.st["legendary_pool"]
        self.lr_left = self.st["legendary_resistance"]
        self.round = 0
        self.body_dmg = 0
        self.sweep_block = False
        self.skip_shake = False
        self.faerie_fire = None  # caster's name while active
        self.ff_target = None  # what it lights (one seal, the crystal or the body)
        self.bane = None
        self.swats = 0
        self.result = {
            "seal_broken": {},
            "staggers": 0,
            "sweeps": 0,
            "sweeps_blocked": 0,
            "swats": 0,
        }
        self.over = None  # "win", or a loss: "wipe", "retreat", "timeout"

        def ms(src, m):
            return src.get("mutation_settings", {}).get(m, {})
        self.mutations = [
            MUTATIONS[m](self, {**ms(stage, m), **ms(scenario, m)})
            for m in stage.get("mutations", [])
        ]
        self.bonus_used = False  # current PC has used their bonus action
        self.blocked_logged = False
        self.check_areas()
        # from level 3: spells from each caster's tactics
        if self.rules["auto_loadout"]:
            for p in self.pcs:
                if (
                    p.d.get("level", 2) > 2
                    and p.d.get("spell_mod") is not None
                    and not p.d.get("fixed_spells")
                ):
                    p.d = {
                        **p.d,
                        "spells": loadout(p.d, p.s["tactics"] or ROLE_TACTICS.get(p.s["role"], [])),
                    }
        for p in self.pcs:
            check_moves(p)
        self.add_features()
        self.set_start(scenario.get("start", {}))
        # before any pre-fight buffs
        self.start_left = {p.name: self.resources_left(p) for p in self.pcs}
        self.prebuff()

    def set_start(self, start):
        """Set what each character has left going in (scenario "start", by name): buffs, hit points,
        slots and other resources; anything not listed is full."""
        for p in self.pcs:
            got = start.get(p.name, {})
            # already up: {"aid": 5, "longstrider": true, "fire_resistance": true}
            for buff, v in got.get("buffs", {}).items():
                if v:
                    p.fx[buff] = p
                if buff == "aid" and v:
                    p.aid, p.max_hp, p.hp = v, p.max_hp + v, p.hp + v
            if "hp" in got:
                p.hp = min(p.max_hp, got["hp"])
            if "slots" in got:
                p.slot_levels = {int(k): v for k, v in got["slots"].items()}
                p.slots = sum(p.slot_levels.values())
            for key, attr in RESOURCES.items():
                if key in got:
                    setattr(p, attr, got[key])

    def resources_left(self, p):
        """What character p has left -> a dict of hit points, slots by level, the other resources
        and their lasting buffs."""
        out = {
            "hp": p.hp,
            **(
                {"slots": dict(sorted(p.slot_levels.items()))} if p.slot_levels else {}
            ),
        }
        out.update({key: getattr(p, attr) for key, attr in RESOURCES.items()})
        out["buffs"] = {
            b: p.aid if b == "aid" else True
            for b in ("aid", "longstrider", "fire_resistance")
            if b in p.fx
        }
        return out

    def log(self, msg):
        if self.verbose:
            self.log_lines.append(f"R{self.round} {msg}")

    def climbers(self):
        return [p for p in self.pcs if p.up and p.zone is not None]

    def check_areas(self):
        """Check every character's shares_area: each name another character in the fight, at most
        four, and in the same starting area; raises ValueError if not."""
        for p in self.pcs:
            for n in p.s["shares_area"]:
                q = next((x for x in self.pcs if x.name == n), None)
                if q is None or q is p or len(p.s["shares_area"]) > 4:
                    raise ValueError(
                        f"{p.name}'s shares_area {p.s['shares_area']}: up to four other characters"
                        " in the fight"
                    )
                a, b = p.s["area"], q.s["area"]
                if "golem" not in (a, b) and a != b and "ceiling" in (a, b):
                    raise ValueError(
                        f"{p.name} stands with {n}, but one is under the ceiling ('{a}', '{b}')"
                    )

    def spot(self, p):
        # where a ground character stands now (ducking for cover or being blown about changes it)
        return (
            "golem"
            if p.zone is not None
            else "ceiling" if p.covered else "sword" if p.near else "open"
        )

    def together(self, a, b):
        # are a and b standing together on the ground? (either one's shares_area lists the other,
        # same area now) the sword's reach and the open count as one stretch of floor (Joseph); the
        # ceiling is apart
        sa, sb = self.spot(a), self.spot(b)
        return (
            a.zone is None
            and b.zone is None
            and not a.airborne
            and not b.airborne
            and (sa == sb or "ceiling" not in (sa, sb))
            and (b.name in a.s["shares_area"] or a.name in b.s["shares_area"])
        )

    def groups(self):
        # each conscious ground character with everyone standing with them (downed ones too),
        # biggest first by how many are conscious (Joseph: unconscious characters don't count toward
        # drawing the Sweep)
        g = [
            [p] + [q for q in self.ground() if q is not p and self.together(p, q)]
            for p in self.ground()
            if p.up
        ]
        return sorted(
            g, key=lambda x: (sum(p.up for p in x), sum(p.window_dmg for p in x)), reverse=True
        )

    def ground(self):
        return [p for p in self.pcs if not p.dead and p.zone is None]

    def end_check(self):
        if self.crystal <= 0:
            self.over = "win"
        elif not any(p.up for p in self.pcs):
            self.over = "wipe"
        return self.over

    def pc_turn(self, pc):
        """Character pc's turn: a death save if down, else break free or fight from a hold, climb
        down, use a feature's action, or run their role's moves (moves.py)."""
        if pc.dead:
            return
        if not pc.up:
            if not pc.stable:
                self.death_save(pc)
            return
        self.bonus_used = False
        self.turn_id += 1
        # Booming Blade lasts until the caster's next turn
        pc.bb_mark = None
        if pc.heroism:
            pc.temp = max(pc.temp, 2)
        self.log(f"{pc.name} ({pc.hp} HP, {pc.where}):")
        self.hook("pc_turn_start", pc)
        self.breathe(pc)
        if not pc.up:
            return
        if self.countercharm_by is pc:
            # ends at the start of her next turn (she may renew it)
            self.countercharm_by = None
        if pc.paralyzed:
            self.log(f"  {pc.name} is paralyzed")
            return
        # e.g. Stillness of Mind: the action ends fear
        if self.first(pc, "clear_condition"):
            return
        # heal someone in reach, else the action to break free
        if pc.restrained:
            if self.hook("prisoner_turn", pc):  # e.g. smashing out of the wicker cage
                return
            if pc.palm_held and self.seals.get("palm", 0) > 0 and pc.has_stake:
                # held in the hand: smash the palm seal from inside it
                self.hit_target(pc, "palm", climber=True)
                if self.seals.get("palm", 0) <= 0:
                    pc.restrained = pc.palm_held = False
                    self.log(f"  the hand opens as the palm seal breaks: {pc.name} is free")
                return
            if heal_low(self, pc):
                return
            bonus = max(pc.d["athletics"], pc.d["str_mod"])
            if self.check(pc, bonus, pc.restrain_dc, "check to break free") >= 0:
                pc.restrained = False
                self.log(f"  {pc.name} breaks free")
                # free to move again: stand up (out of deep blood)
                if pc.prone:
                    pc.prone = False
                    self.log(f"  {pc.name} stands up")
                # out of the hand: climb off the palm with the movement
                if pc.palm_held:
                    pc.palm_held = False
                    if self.climb_check(pc, "climb off the palm to the Shoulders") >= 0:
                        pc.zone = ZONES.index("Shoulders")
            return
        # a groundling left on the golem (out of the cage)
        if pc.zone is not None and pc.s["role"] != "climb":
            self.climber_turn(pc, descend=True)
            return
        # e.g. Sacred Weapon, building the cannon: the action
        if self.first(pc, "turn_start"):
            self.features_turn_end(pc)
            return
        if (
            self.rules["melee_climb_to_crystal"]
            and not self.rules["stake"]
            and pc.s["role"] != "climb"
            and not any(v > 0 for v in self.seals.values())
            and self.avg_dmg(pc.d["melee"]) > self.avg_dmg(pc.d["ranged"])
        ):
            pc.s["role"], pc.near, pc.covered = "climb", True, False
            self.log(f"  {pc.name} heads up the golem for the crystal")
        run_moves(self, pc)  # the role's moves (moves.py)
        self.features_turn_end(pc)

    def features_turn_end(self, pc):
        # the bonus action's last chance: the cannon, the steel defender
        if pc.up and not self.over:
            for ft in pc.feats:
                ft.turn_end()

    def hook(self, name, *args):
        # call a mutation hook on every mutation -> True if any returned True
        # every mutation's hook runs
        answers = [getattr(m, name)(*args) for m in self.mutations]
        return any(answers)

    def run(self):
        """Roll initiative and run rounds (the lair, the golem, mutation creatures and the party)
        until the fight ends -> the summary dict."""
        order = [(roll(self.rng, "1d20") + p.d["init"], self.rng.random(), p) for p in self.pcs]
        order.append((roll(self.rng, "1d20") + self.st["initiative"], self.rng.random(), "golem"))
        order.append((20, -1, "lair"))  # initiative 20, loses ties
        for m in self.mutations:
            order += [(a.init, self.rng.random(), a) for a in m.actors()]
        order.sort(key=lambda t: (t[0], t[1]), reverse=True)
        self.log(
            "Initiative: "
            + ", ".join(f"{a if isinstance(a, str) else a.name} {i}" for i, _, a in order)
        )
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
                elif not isinstance(actor, PC):  # a mutation's creature
                    actor.turn()
                    if not self.end_check():
                        self.legendary()
                else:
                    if self.should_retreat():
                        self.over = "retreat"
                        self.log("The party RETREATS, carrying the fallen")
                        break
                    self.pc_turn(actor)
                    # Stunning Strike lasts until the end of the monk's next turn
                    if self.golem_stunned is actor:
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

    def should_retreat(self):
        """Should the party retreat, carrying the fallen? True once rules.retreat_when_down
        characters are down and there aren't enough heals left to bring them back."""
        n = self.rules["retreat_when_down"]
        # Joseph: only once nobody can bring the downed back (no potions, healing spells or Lay on
        # Hands left)
        down = sum(not p.up for p in self.pcs)
        if n is None or down < n or not any(p.up for p in self.pcs):
            return False
        low = self.rules["retreat_heals_left"]
        # not enough heals left to bring every downed character back
        if low == "fewer_than_down":
            return heals_left(self) < down
        return not rescue_possible(self) if low is None else heals_left(self) <= low

    def summary(self):
        """The fight's result dict: win, rounds, who dropped or died, damage taken, resources at the
        start and left, and the outcome."""
        r = self.result
        r.update({
            "win": self.over == "win",
            "rounds": self.round,
            "dropped": [p.name for p in self.pcs if p.dropped],
            "dead": [p.name for p in self.pcs if p.dead],
            "damage_taken": {p.name: p.taken for p in self.pcs},
            "left": {p.name: self.resources_left(p) for p in self.pcs},
            "start": self.start_left,
            "outcome": self.over,
        })
        return r


def campaign(party_data, scenario, seed, verbose=False):
    # one fight -> (result, log lines). (The seed formula is the old first attempt's, so results
    # stay the same.)
    fight = Fight(party_data, scenario, seed * 10 + 1, verbose)
    r = fight.run()
    r["dropped"] = sorted(r["dropped"])
    return r, fight.log_lines

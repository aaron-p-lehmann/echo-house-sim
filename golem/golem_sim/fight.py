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
        stage = at_level(stage, max(party_data[name].get("level", 0) for name in scenario["party"]))

        # a stage's default plan, then the scenario's
        def own(src, name):
            return src.get("strategies", {}).get(name, {})
        self.pcs = [
            PC(name, party_data[name], {**own(stage, name), **own(scenario, name)})
            for name in scenario["party"]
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
        self.golem = {**DEFAULT_GOLEM, **stage.get("golem", {}), **scenario.get("golem", {})}
        self.rules = {**DEFAULT_RULES, **stage.get("rules", {}), **scenario.get("rules", {})}
        self.stake_on_ground = 0
        if self.rules["stake"]:  # hand out the stakes
            first = (
                [pc for pc in self.pcs if pc.strategy["stake"]]
                + [pc for pc in self.pcs if pc.strategy["role"] == "climb"]
            )
            for pc in list(dict.fromkeys(first))[: self.rules["stakes"]]:
                pc.has_stake = True
        for pc in self.pcs:
            pc.potions = self.rules["potions_each"]
            pc.inspiration = bool(self.rules["inspiration"])
        self.cone = []
        seals = self.rules["seals"]
        # by party level: {"6": [...], "7": [...]}, the highest at or below it
        if isinstance(seals, dict):
            lvl = max(pc.data.get("level", 0) for pc in self.pcs)
            seals = seals[
                max((key for key in seals if int(key) <= lvl), key=int, default=min(seals, key=int))
            ]
        self.seals = {seal: self.rules["seal_hp"] for seal in seals}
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

        def ms(src, mutation):
            return src.get("mutation_settings", {}).get(mutation, {})
        self.mutations = [
            MUTATIONS[mutation](self, {**ms(stage, mutation), **ms(scenario, mutation)})
            for mutation in stage.get("mutations", [])
        ]
        self.bonus_used = False  # current PC has used their bonus action
        self.blocked_logged = False
        self.check_areas()
        # from level 3: spells from each caster's tactics
        if self.rules["auto_loadout"]:
            for pc in self.pcs:
                if (
                    pc.data.get("level", 2) > 2
                    and pc.data.get("spell_mod") is not None
                    and not pc.data.get("fixed_spells")
                ):
                    pc.data = {
                        **pc.data,
                        "spells": loadout(
                            pc.data,
                            pc.strategy["tactics"] or ROLE_TACTICS.get(pc.strategy["role"], []),
                        ),
                    }
        for pc in self.pcs:
            check_moves(pc)
        self.add_features()
        self.set_start(scenario.get("start", {}))
        # before any pre-fight buffs
        self.start_left = {pc.name: self.resources_left(pc) for pc in self.pcs}
        self.prebuff()

    def set_start(self, start):
        """Set what each character has left going in (scenario "start", by name): buffs, hit points,
        slots and other resources; anything not listed is full."""
        for pc in self.pcs:
            got = start.get(pc.name, {})
            # already up: {"aid": 5, "longstrider": true, "fire_resistance": true}
            for buff, value in got.get("buffs", {}).items():
                if value:
                    pc.fx[buff] = pc
                if buff == "aid" and value:
                    pc.aid, pc.max_hp, pc.hp = value, pc.max_hp + value, pc.hp + value
            if "hp" in got:
                pc.hp = min(pc.max_hp, got["hp"])
            if "slots" in got:
                pc.slot_levels = {int(level): value for level, value in got["slots"].items()}
                pc.slots = sum(pc.slot_levels.values())
            for key, attr in RESOURCES.items():
                if key in got:
                    setattr(pc, attr, got[key])

    def resources_left(self, pc):
        """What character p has left -> a dict of hit points, slots by level, the other resources
        and their lasting buffs."""
        out = {
            "hp": pc.hp,
            **(
                {"slots": dict(sorted(pc.slot_levels.items()))} if pc.slot_levels else {}
            ),
        }
        out.update({key: getattr(pc, attr) for key, attr in RESOURCES.items()})
        out["buffs"] = {
            buff: pc.aid if buff == "aid" else True
            for buff in ("aid", "longstrider", "fire_resistance")
            if buff in pc.fx
        }
        return out

    def log(self, msg):
        if self.verbose:
            self.log_lines.append(f"R{self.round} {msg}")

    def climbers(self):
        return [pc for pc in self.pcs if pc.up and pc.zone is not None]

    def check_areas(self):
        """Check every character's shares_area: each name another character in the fight, at most
        four, and in the same starting area; raises ValueError if not."""
        for pc in self.pcs:
            for name in pc.strategy["shares_area"]:
                other = next((member for member in self.pcs if member.name == name), None)
                if other is None or other is pc or len(pc.strategy["shares_area"]) > 4:
                    raise ValueError(
                        f"{pc.name}'s shares_area {pc.strategy['shares_area']}: up to four other"
                        " characters in the fight"
                    )
                area, other_area = pc.strategy["area"], other.strategy["area"]
                if (
                    "golem" not in (area, other_area)
                    and area != other_area
                    and "ceiling" in (area, other_area)
                ):
                    raise ValueError(
                        f"{pc.name} stands with {name}, but one is under the ceiling"
                        f" ('{area}', '{other_area}')"
                    )

    def spot(self, pc):
        # where a ground character stands now (ducking for cover or being blown about changes it)
        return (
            "golem"
            if pc.zone is not None
            else "ceiling" if pc.covered else "sword" if pc.near else "open"
        )

    def together(self, one, other):
        # are one and other standing together on the ground? (either one's shares_area lists the
        # other, same area now) the sword's reach and the open count as one stretch of floor
        # (Joseph); the ceiling is apart
        sa, sb = self.spot(one), self.spot(other)
        return (
            one.zone is None
            and other.zone is None
            and not one.airborne
            and not other.airborne
            and (sa == sb or "ceiling" not in (sa, sb))
            and (
                other.name in one.strategy["shares_area"]
                or one.name in other.strategy["shares_area"]
            )
        )

    def groups(self):
        # each conscious ground character with everyone standing with them (downed ones too),
        # biggest first by how many are conscious (Joseph: unconscious characters don't count toward
        # drawing the Sweep)
        found = [
            [pc]
            + [other for other in self.ground() if other is not pc and self.together(pc, other)]
            for pc in self.ground()
            if pc.up
        ]
        return sorted(
            found,
            key=lambda x: (sum(pc.up for pc in x), sum(pc.window_dmg for pc in x)),
            reverse=True,
        )

    def ground(self):
        return [pc for pc in self.pcs if not pc.dead and pc.zone is None]

    def end_check(self):
        if self.crystal <= 0:
            self.over = "win"
        elif not any(pc.up for pc in self.pcs):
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
            bonus = max(pc.data["athletics"], pc.data["str_mod"])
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
        if pc.zone is not None and pc.strategy["role"] != "climb":
            self.climber_turn(pc, descend=True)
            return
        # e.g. Sacred Weapon, building the cannon: the action
        if self.first(pc, "turn_start"):
            self.features_turn_end(pc)
            return
        if (
            self.rules["melee_climb_to_crystal"]
            and not self.rules["stake"]
            and pc.strategy["role"] != "climb"
            and not any(hp > 0 for hp in self.seals.values())
            and self.avg_dmg(pc.data["melee"]) > self.avg_dmg(pc.data["ranged"])
        ):
            pc.strategy["role"], pc.near, pc.covered = "climb", True, False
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
        answers = [getattr(mutation, name)(*args) for mutation in self.mutations]
        return any(answers)

    def run(self):
        """Roll initiative and run rounds (the lair, the golem, mutation creatures and the party)
        until the fight ends -> the summary dict."""
        order = [
            (roll(self.rng, "1d20") + pc.data["init"], self.rng.random(), pc) for pc in self.pcs
        ]
        order.append((roll(self.rng, "1d20") + self.st["initiative"], self.rng.random(), "golem"))
        order.append((20, -1, "lair"))  # initiative 20, loses ties
        for mutation in self.mutations:
            order += [(unit.init, self.rng.random(), unit) for unit in mutation.actors()]
        order.sort(key=lambda t: (t[0], t[1]), reverse=True)
        self.log(
            "Initiative: "
            + ", ".join(
                f"{unit if isinstance(unit, str) else unit.name} {score}"
                for score, _, unit in order
            )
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
        down_limit = self.rules["retreat_when_down"]
        # Joseph: only once nobody can bring the downed back (no potions, healing spells or Lay on
        # Hands left)
        down = sum(not pc.up for pc in self.pcs)
        if down_limit is None or down < down_limit or not any(pc.up for pc in self.pcs):
            return False
        low = self.rules["retreat_heals_left"]
        # not enough heals left to bring every downed character back
        if low == "fewer_than_down":
            return heals_left(self) < down
        return not rescue_possible(self) if low is None else heals_left(self) <= low

    def summary(self):
        """The fight's result dict: win, rounds, who dropped or died, damage taken, resources at the
        start and left, and the outcome."""
        result = self.result
        result.update({
            "win": self.over == "win",
            "rounds": self.round,
            "dropped": [pc.name for pc in self.pcs if pc.dropped],
            "dead": [pc.name for pc in self.pcs if pc.dead],
            "damage_taken": {pc.name: pc.taken for pc in self.pcs},
            "left": {pc.name: self.resources_left(pc) for pc in self.pcs},
            "start": self.start_left,
            "outcome": self.over,
        })
        return result


def campaign(party_data, scenario, seed, verbose=False):
    # one fight -> (result, log lines). (The seed formula is the old first attempt's, so results
    # stay the same.)
    fight = Fight(party_data, scenario, seed * 10 + 1, verbose)
    result = fight.run()
    result["dropped"] = sorted(result["dropped"])
    return result, fight.log_lines

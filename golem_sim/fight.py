"""One fight against the first crystal golem. Rules and their sources: RULES.md."""
import json
import random
from pathlib import Path

from .dice import roll, test, attack, damage
from .mutations import MUTATIONS

ZONES = ["Legs", "Torso", "Shoulders", "Palm", "Blade", "Head"]  # climbing zones (RULES §0 Q1, TG zone table)
PARENT = {"Legs": None, "Torso": "Legs", "Shoulders": "Torso", "Head": "Shoulders", "Palm": "Shoulders", "Blade": "Palm"}
BB_TRIGGERS = ("crystal", "palm", "knee", "body")   # parts that move willingly: swing, swat, walking (Joseph)
HIGH = ("shoulder", "palm", "forehead", "back", "chest", "crystal")   # out of melee reach from the ground
HIDDEN_FROM_COVER = ("back",)     # the golem's body blocks the shot from under the ceiling (Joseph)
HEIGHT = {"Head": 35, "Legs": 10, "Torso": 20, "Shoulders": 30, "Palm": 25, "Blade": 30}  # feet (Q6)
CATCH = {"Head": ["Shoulders", "Torso", "Legs"], "Blade": ["Legs"], "Palm": ["Legs"], "Shoulders": ["Torso", "Legs"],   # J: no falling across the body
         "Torso": ["Legs"], "Legs": []}
SEAL_ZONE = {"knee": "Legs", "shoulder": "Shoulders", "palm": "Palm", "forehead": "Head",
             "back": "Torso", "chest": "Torso"}   # lower back and chest share the torso zone


def lineage(z):
    # zone name (or None = ground) -> [None, "Legs", ..., z]
    return [None] if z is None else lineage(PARENT[z]) + [z]


def route(a, b):
    # zone indices (None = ground) -> list of zone indices to step through, ending at b
    la = lineage(None if a is None else ZONES[a])
    lb = lineage(None if b is None else ZONES[b])
    i = 0
    while i < min(len(la), len(lb)) and la[i] == lb[i]:
        i += 1
    steps = la[i - 1:-1][::-1] + lb[i:]                 # up to the common zone, then down to b
    return [None if z is None else ZONES.index(z) for z in steps]
# The golem's numbers. A stage file (golems/*.json) overrides any of these under "stats".
DEFAULT_STATS = {
    "dc": 13,                     # shake-off, swat, sweep, quake
    "climb_dc": 12,               # getting on, moving zones, catching a lower zone
    "body_ac": 14, "seal_ac": 16, "crystal_ac": 14,
    "initiative": -2, "legendary_pool": 3,
    "broadsword": {"hit": 6, "dice": "2d8", "bonus": 4},
    "bolt": {"hit": 5, "dice": "2d6", "bonus": 0},
    "swat": {"hit": 6, "dice": "1d4", "bonus": 4},
    "sweep_dice": "2d8", "sweep_dice_two_handed": "2d10",
    "palm_crush": "1d6",
    "palm_throw": None,           # dice when it throws a climber off the palm (Dex save for half, lands on feet)
    "palm_throw_dc": None,        # that save's DC (None = the golem's usual DC)
    "swat_cant_reach": [],        # seals whose spot the free hand can't reach (Joseph: shoulder, back)
}
STAGGER = 15

DEFAULT_STRATEGY = {"role": "seals", "position": "far", "heal_downed": True,
                    "climber_attack": "smash", "palm": "hop", "swat_jump": True,
                    "ki_dash": True, "seal_order": "nearest_down",
                    "heal_at": 0.4,
                    "cover_at": None,
                    "booming_blade": False}  # melee attacks are Booming Blade (Thun): no bonus-action strike  # HP at or below which a ground character ducks under the ceiling   # drink a potion / get Lay on Hands at or below this share of max HP
DEFAULT_GOLEM = {"max_swats_per_round": 3, "sweep_if_bunched": True, "sweep_if_palm": True,
                 "swat_after_palm": False, "crush_after_palm": False,
                 "moves": False,   # moves=True: it walks up to 20 ft to reach "far" characters (Q8)
                 "sweep_every_turn_after_palm": True,
                 "sweep_if_catches_more_than": None,
                 "spread_cone_chance": 0.5,           # chance each spread-out ground character is in the cone
                 "no_sweep_while_climbing": False,
                 "swat_damage": True,
                 "target": "damage"}   # "casters": its action goes after concentrating casters, then anyone casting                 # False: a swat only risks knocking the climber off   # e.g. 3: sweep whenever it would catch 4+
DEFAULT_RULES = {"max_rounds": 12, "allow_flurry_on_seals": False,
                 "potions_each": 1,                  # potions of healing, 2d4+2, an action to drink or give
                 "ground_high_damage": 1.0,          # multiplier on ground damage to shoulder, palm and crystal
                 "smash_dice": "2d4",
                 "seal_hp": 18, "crystal_hp": 25,
                 "seals": ["knee", "shoulder", "palm"],    # any of knee, shoulder, palm, forehead
                 "stagger_threshold": STAGGER,
                 "braced_at_seal": False,            # climbers at an unbroken seal have advantage on shake-off
                 "shake_off_every": 1,
                 "climb_full_speed": False,
                 "retreat_when_down": None,          # retreat once this many characters are down or dead
                 "attempts": 1,
                 "stagger_gives_both": False,
                 "swat_carry_at_end": False,         # swat jumpers reach the palm at the end of the golem's turn
                 "stagger_vulnerable": False,        # while staggered, seals and crystal take double damage
                 "stagger_loses_action": False,      # a stagger costs it its next action
                 "stagger_smash_bonus": False,       # stagger: each climber's next smash rolls double dice
                 "cover_shoots_high": False,
                 "faerie_fire_one_target": True,
                 "regen_from_round": None,           # from this round, damaged unbroken seals (and the crystal) heal
                 "regen_per_round": 0,               # ...this much at the start of each golem turn
                 "rage_from_round": None}            # from this round, it sweeps whenever it can     # Joseph 2026-11-28: lights one seal, the crystal or the body         # covered characters may shoot shoulder/palm/crystal at disadvantage        # stagger skips shake-off AND gives climbers advantage                      # fights allowed; between them the party rests to full,
                                                     # damaged seals and the crystal heal, broken seals stay broken          # the armor's handholds: climb at full speed               # 2 = shake-off only on even rounds


def load_stage(name):
    # stage name -> its settings from golems/<name>.json ({} for none)
    if not name:
        return {}
    return json.loads((Path(__file__).parent.parent / "golems" / f"{name}.json").read_text())


class PC:
    def __init__(self, name, data, strategy):
        self.name, self.d = name, data
        self.s = {**DEFAULT_STRATEGY, **({"seal_order": "highest_first"} if data["fly"] else {}), **strategy}
        self.max_hp = self.hp = data["hp"]
        self.temp = 0
        self.zone = None                      # None = on the ground, else an index into ZONES
        self.near = self.s["position"] == "near" or self.s["role"] == "climb"
        self.covered = self.s["position"] == "covered"   # under a ceiling: out of the golem's reach (Q8)
        self.prone = self.dead = self.stable = self.dropped = False
        self.ds_ok = self.ds_fail = 0
        self.slots = data.get("slots", 0)
        self.free_smite = data.get("free_smite", 0)
        self.loh = data.get("lay_on_hands", 0)
        self.ki = data.get("ki", 0)
        self.potions = 0                      # set by the fight from rules.potions_each
        self.bi_uses = data.get("bardic_inspiration", 0)
        self.ammo = data.get("ranged", {}).get("ammo", 99)
        self.inspired = False                 # holding a Bardic Inspiration d6
        self.conc = None                      # spell this PC is concentrating on
        self.heroism = False                  # under Blaze's Heroism
        self.to_palm = False                  # (old swat-jump timing; unused unless set by a mutation)
        self.on_hand = False                  # rode a swat onto the back of the hand: safe until their next turn
        self.adv_next = False                 # advantage on the next climb check (stagger)
        self.power_next = False               # next smash rolls double dice (stagger)
        self.casts = 0                        # spells cast this fight
        self.bb_mark = None                   # part sheathed by this PC's Booming Blade
        self.found = set()                    # seals this climber has found in the blood
        self.restrained = False               # e.g. the blood's web; restrain_dc is the escape DC
        self.restrain_dc = 0
        self.window_dmg = self.total_dmg = 0  # damage to seals/crystal (since golem's last turn / all fight)
        self.window_body = self.total_body = 0  # damage to its body, the same way
        self.taken = 0

    @property
    def up(self):
        return not self.dead and self.hp > 0

    @property
    def where(self):
        if self.zone is not None:
            return ZONES[self.zone]
        return "ground, " + ("near" if self.near else "under cover" if self.covered else "far")


class Fight:
    def __init__(self, party_data, scenario, seed, verbose=False, carry=None):
        self.rng = random.Random(seed)
        self.verbose = verbose
        self.log_lines = []
        strategies = scenario.get("strategies", {})
        self.pcs = [PC(n, party_data[n], strategies.get(n, {})) for n in scenario["party"]]
        self.formation = scenario.get("formation", "spread")
        stage = load_stage(scenario.get("stage"))     # golems/<stage>.json; the scenario overrides it
        self.stage = stage.get("name", "built-in defaults")
        self.st = {**DEFAULT_STATS, **stage.get("stats", {}), **scenario.get("stats", {})}
        self.g = {**DEFAULT_GOLEM, **stage.get("golem", {}), **scenario.get("golem", {})}
        self.rules = {**DEFAULT_RULES, **stage.get("rules", {}), **scenario.get("rules", {})}
        self.seals_obscured = False          # set by the blood mutation
        self.obscured_disadvantage = True    # ground attacks on obscured seals are at disadvantage
        self.find_seal_cost = "action"       # what finding an obscured seal costs a climber: action / bonus / none
        ms = lambda src, m: src.get("mutation_settings", {}).get(m, {})
        self.mutations = [MUTATIONS[m](self, {**ms(stage, m), **ms(scenario, m)}) for m in stage.get("mutations", [])]
        carry = carry or {}
        for p in self.pcs:
            p.potions = carry.get("potions", {}).get(p.name, self.rules["potions_each"])
        self.cone = []
        self.seals = {s: self.rules["seal_hp"] for s in self.rules["seals"]}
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
        self.over = None          # "win" / "loss"
        self.bonus_used = False   # current PC has used their bonus action
        self.blocked_logged = False

    # ---------- small helpers ----------
    def log(self, msg):
        if self.verbose:
            self.log_lines.append(f"R{self.round} {msg}")

    def bane_d4(self):
        return roll(self.rng, "1d4") if self.bane else 0

    def check(self, pc, bonus, dc, what, adv=0):
        # d20 + bonus vs dc, spending a held Bardic Inspiration if it turns a failure -> margin
        total, margin = test(self.rng, bonus, dc, adv)
        note = f"{what} {total} vs DC {dc}"
        if margin < 0 and pc.inspired and margin >= -6:
            die = roll(self.rng, "1d6")
            pc.inspired = False
            margin += die
            note += f" +BI {die}"
        self.log(f"  {pc.name}: {note} -> {'pass' if margin >= 0 else 'FAIL'} ({margin:+d})")
        return margin

    def save(self, pc, kinds, dc, what):
        # best of the listed saves (e.g. ["str", "dex"]) -> margin; restrained = disadvantage on Dex saves
        bonus = max(pc.d["saves"][k] for k in kinds)
        adv = -1 if pc.restrained and kinds == ["dex"] else 0
        return self.check(pc, bonus, dc, what + (" (restrained)" if adv else ""), adv)

    def skill(self, pc, dc, what, adv=0):
        return self.check(pc, max(pc.d["athletics"], pc.d["acrobatics"]), dc, what, adv)

    def climbers(self):
        return [p for p in self.pcs if p.up and p.zone is not None]

    def ground(self):
        return [p for p in self.pcs if not p.dead and p.zone is None]

    def end_check(self):
        if self.crystal <= 0:
            self.over = "win"
        elif not any(p.up for p in self.pcs):
            self.over = "loss"
        return self.over

    # ---------- damage, healing, death ----------
    def hurt(self, pc, amount, source):
        if pc.dead or amount <= 0:
            return
        if not pc.up:                          # already at 0 HP: a hit is a failed death save
            pc.ds_fail += 1
            pc.stable = False
            self.log(f"  {pc.name} is hit while down ({source}): death save failure {pc.ds_fail}/3")
            if pc.ds_fail >= 3:
                self.die(pc, source)
            return
        absorbed = min(pc.temp, amount)
        pc.temp -= absorbed
        amount -= absorbed
        pc.taken += amount
        before = pc.hp
        pc.hp = max(0, pc.hp - amount)
        self.log(f"  {pc.name} takes {amount + absorbed} ({source}){f', {absorbed} to temp HP' if absorbed else ''}: {before} -> {pc.hp} HP")
        if pc.conc and amount > 0:
            if pc.hp == 0 or self.save(pc, ["con"], max(10, amount // 2), f"concentration on {pc.conc}") < 0:
                self.drop_conc(pc)
        if pc.hp == 0:
            pc.dropped = True
            if amount - before >= pc.max_hp:
                self.die(pc, "massive damage")
                return
            pc.ds_ok = pc.ds_fail = 0
            pc.stable = False
            self.log(f"  {pc.name} DROPS to 0 HP")
            if pc.zone is not None:            # unconscious climbers let go
                self.fall(pc, "unconscious")

    def die(self, pc, why):
        pc.dead = True
        pc.hp = 0
        self.log(f"  {pc.name} DIES ({why})")

    def drop_conc(self, pc):
        self.log(f"  {pc.name} loses concentration on {pc.conc}")
        if pc.conc == "Faerie Fire":
            self.faerie_fire = self.ff_target = None
        elif pc.conc == "Bane":
            self.bane = None
        elif pc.conc == "Heroism":
            for p in self.pcs:
                p.heroism = False
        pc.conc = None

    def heal(self, healer, pc, amount, how):
        if how in ("Healing Word", "Cure Wounds"):
            healer.casts += 1
        was_down = not pc.up
        pc.hp = min(pc.max_hp, pc.hp + amount)
        if was_down:
            pc.ds_ok = pc.ds_fail = 0
            pc.stable = False
        self.log(f"  {healer.name} heals {pc.name} with {how} for {amount}: now {pc.hp} HP")

    def death_save(self, pc):
        n = self.rng.randint(1, 20)
        if n == 20:
            pc.hp = 1
            self.log(f"{pc.name}: death save natural 20, back up at 1 HP")
            return
        if n == 1:
            pc.ds_fail += 2
        elif n < 10:
            pc.ds_fail += 1
        else:
            pc.ds_ok += 1
        self.log(f"{pc.name}: death save {n} ({pc.ds_ok} ok / {pc.ds_fail} failed)")
        if pc.ds_fail >= 3:
            self.die(pc, "failed death saves")
        elif pc.ds_ok >= 3:
            pc.stable = True
            self.log(f"  {pc.name} is stable")

    # ---------- climbing ----------
    def fall(self, pc, why, extra_d10=False):
        # pc falls from their zone: DC 12 Dex save to catch a lower zone (CATCH), else 1d6 per 10 ft and prone
        z = ZONES[pc.zone]
        self.log(f"  {pc.name} falls from {z} ({why})")
        if pc.d["fly"]:
            pc.zone, pc.near, pc.covered = None, True, False      # Nokka flutters down: no damage (Q16)
            self.log(f"  {pc.name} flies down to the ground, no damage")
            return
        if pc.up and CATCH[z] and self.save(pc, ["dex"], self.st["climb_dc"], "Dex save to catch a lower zone") >= 0:
            pc.zone = ZONES.index(CATCH[z][0])
            self.log(f"  {pc.name} catches hold at {pc.where}")
            return
        pc.zone, pc.near, pc.covered, pc.prone = None, True, False, True
        dice = f"{HEIGHT[z] // 10}d6" + ("+1d10" if extra_d10 else "")
        self.hurt(pc, roll(self.rng, dice), f"fall from {z}, {dice}")

    def goal(self, pc):
        # climber -> (zone index, name) of their next target: the nearest unbroken seal at or below them,
        # else the nearest above; "highest_first" goes for the highest seal; then the crystal
        seals = [(ZONES.index(SEAL_ZONE[s]), s) for s in self.seals if self.seals[s] > 0]
        if not seals:
            return ZONES.index("Blade"), "crystal"
        if isinstance(pc.s["seal_order"], list):            # e.g. ["shoulder", "palm", "knee"]
            for name in pc.s["seal_order"]:
                if self.seals.get(name, 0) > 0:
                    return ZONES.index(SEAL_ZONE[name]), name
        if pc.s["seal_order"] == "highest_first":
            return max(seals, key=lambda t: HEIGHT[ZONES[t[0]]])
        here = 0 if pc.zone is None else HEIGHT[ZONES[pc.zone]]
        # nearest first (fewest zones to climb), going down before up (N)
        return min(seals, key=lambda t: (len(route(pc.zone, t[0])), HEIGHT[ZONES[t[0]]] > here))

    def climber_turn(self, pc):
        climb = pc.d["speed"] if self.rules["climb_full_speed"] else pc.d["speed"] // 2
        move = pc.d["fly"] or climb                         # fly speed, or climbing speed
        if pc.prone:
            pc.prone = False
            move //= 2
            self.log(f"  {pc.name} stands up")
        target_zone, target = self.goal(pc)
        needed = len(route(pc.zone, target_zone))
        base, action_used = move, False
        if needed > move // 15 and pc.s["ki_dash"] and pc.ki:
            pc.ki -= 1
            move += base
            self.log(f"  {pc.name} uses Step of the Wind to Dash (ki left {pc.ki})")
        if needed > move // 15:                 # can't reach the target anyway: Dash with the action
            move += base
            action_used = True
            self.log(f"  {pc.name} Dashes (action)")
        zones = move // 15
        while zones and pc.zone != target_zone:
            zones -= 1
            dest = route(pc.zone, target_zone)[0]
            adv, pc.adv_next = (1 if pc.adv_next else 0), False
            margin = self.skill(pc, self.st["climb_dc"], f"climb to {ZONES[dest]}" + (" (staggered: advantage)" if adv else ""), adv)
            if margin >= 0 and dest is None:
                pc.zone, pc.near = None, True
                self.log(f"  {pc.name} climbs down to the ground")
                return
            if margin >= 0:
                pc.zone = dest
            elif margin <= -5:
                if pc.zone is None:
                    pc.prone = True
                    self.log(f"  {pc.name} falls off while getting on, prone")
                else:
                    self.fall(pc, "failed climb by 5+")
                return
            else:
                return
        if pc.zone is not None and self.low(pc) and pc.potions and not action_used:
            return self.drink(pc)
        if pc.zone == target_zone and not action_used:
            self.hit_target(pc, target, climber=True)
            # hop: step back off the palm after smashing it, if there's movement left
            if (pc.s["palm"] == "hop" and pc.zone is not None and ZONES[pc.zone] == "Palm" and self.palm_up()
                    and zones and pc.up):
                if self.skill(pc, self.st["climb_dc"], "climb back to the Shoulders") >= 0:
                    pc.zone = ZONES.index("Shoulders")

    # ---------- attacking seals, crystal, body ----------
    def booming(self, part):
        # part of the golem moves willingly -> Booming Blade thunder on anyone's mark there
        for p in self.pcs:
            if p.bb_mark == part and (part == "body" or self.target_hp(part) > 0):
                p.bb_mark = None
                dmg = roll(self.rng, "1d8")
                self.log(f"  Booming Blade thunder on the {part} ({p.name}): {dmg}")
                self.damage_target(p, part, dmg)

    def swattable(self, c):
        # climber -> can the free hand reach them? Not while they're working a shoulder or back seal
        if c.on_hand:
            return False
        target_zone, target = self.goal(c)
        return not (target in self.st["swat_cant_reach"] and c.zone == target_zone)

    def palm_up(self):
        # the off hand is free (one-handed sword) until a palm seal breaks
        return self.seals.get("palm", 1) > 0

    def target_hp(self, target):
        return self.crystal if target == "crystal" else self.seals.get(target, 99)

    def damage_target(self, pc, target, dmg, smashed=False):
        if pc.zone is None and target in HIGH and self.rules["ground_high_damage"] != 1:
            dmg = int(dmg * self.rules["ground_high_damage"])
        if target == "body":
            pc.window_body += dmg
            pc.total_body += dmg
            self.body_dmg += dmg
            self.log(f"  {dmg} to the body ({self.body_dmg} this round)")
            if self.body_dmg >= self.rules["stagger_threshold"] and not self.sweep_block:
                self.sweep_block = self.skip_shake = True
                for c in self.climbers():
                    c.adv_next = self.rules["stagger_gives_both"] or c.adv_next  # next move has advantage
                    c.power_next = self.rules["stagger_smash_bonus"] or c.power_next  # next smash doubled
                self.result["staggers"] += 1
                self.log("  THE GOLEM IS STAGGERED: no Sweep until the end of its next turn, skips next shake-off")
            return
        for m in self.mutations:
            dmg = m.seal_damage(pc, target, dmg)
        if self.sweep_block and self.rules["stagger_vulnerable"]:   # reeling: seals and crystal take double
            dmg *= 2
        pc.window_dmg += dmg
        pc.total_dmg += dmg
        if target == "crystal":
            self.crystal -= dmg
            self.log(f"  {dmg} to the crystal ({max(0, self.crystal)} left)")
            if self.crystal <= 0:
                self.log("  THE CRYSTAL SHATTERS")
            return
        self.seals[target] -= dmg
        self.log(f"  {dmg} to the {target} seal ({max(0, self.seals[target])} left)")
        if self.seals[target] <= 0:
            self.result["seal_broken"][target] = self.round
            self.log(f"  THE {target.upper()} SEAL BREAKS")
            if self.faerie_fire and self.ff_target == target:  # the lit target is gone: the caster can recast
                self.drop_conc(next(p for p in self.pcs if p.name == self.faerie_fire))
            for c in self.climbers():                          # post-break shake-off (Q12)
                if ZONES[c.zone] == SEAL_ZONE[target]:
                    penalty = 2 if smashed and c is pc else 0
                    if self.check(c, max(c.d["saves"]["str"], c.d["saves"]["dex"]) - penalty, self.st["dc"],
                                  "post-break shake-off save") < 0:
                        self.fall(c, "shaken off after the seal broke")

    def weapon_attack(self, pc, weapon, target, adv=0):
        # one attack roll with weapon (dict) at target -> True if it hit
        ac = self.st["body_ac" if target == "body" else "crystal_ac" if target == "crystal" else "seal_ac"]
        if self.faerie_fire and (self.ff_target is None or self.ff_target == target):
            adv += 1
        if self.seals_obscured and self.obscured_disadvantage and target != "body" and pc.zone is None:
            adv = -1                                       # heavily obscured: can't see it (Faerie Fire doesn't help)
        if pc.restrained:
            adv = min(adv, 0) - 1
        hit, crit, nat = attack(self.rng, weapon["hit"], ac, max(-1, min(1, adv)))
        self.log(f"  {pc.name} attacks the {target} with {weapon['name']}: {nat}+{weapon['hit']} vs AC {ac} -> {'CRIT' if crit else 'hit' if hit else 'miss'}")
        if not hit:
            return False
        dmg = damage(self.rng, *self.split(weapon["dmg"]), crit)
        if weapon is pc.d.get("melee") and target != "body" and (self.free_smite_or_slot(pc)):
            extra = damage(self.rng, "2d8", 0, crit)
            self.log(f"  {pc.name} smites (+{extra})")
            dmg += extra
        self.damage_target(pc, target, dmg)
        return True

    @staticmethod
    def split(dmg):
        # "1d6+4" -> ("1d6", 4)
        if "+" in dmg:
            dice, bonus = dmg.split("+")
            return dice, int(bonus)
        return (dmg, 0) if "d" in dmg else ("0d1", int(dmg))

    def free_smite_or_slot(self, pc):
        if "divine_smite" not in pc.d.get("spells", []) or self.bonus_used:
            return False
        if pc.free_smite:
            pc.free_smite -= 1
        elif pc.slots:
            pc.slots -= 1
        else:
            return False
        self.bonus_used = True
        return True

    def hit_target(self, pc, target, climber=False):
        if self.target_hp(target) <= 0:
            return
        if climber and self.seals_obscured and target != "crystal" and target not in pc.found \
                and self.find_seal_cost != "none":
            pc.found.add(target)                           # feeling around in the blood for it
            self.log(f"  {pc.name} feels around in the blood for the {target} seal ({self.find_seal_cost})")
            if self.find_seal_cost == "action" or self.bonus_used:
                return
            self.bonus_used = True
        bb_smash = pc.s["booming_blade"] == "smash"       # Joseph's option: Booming Blade rides on the smash
        bb = pc.s["booming_blade"] is True or (pc.s["booming_blade"] == "smart" and target in BB_TRIGGERS)
        if climber and pc.s["climber_attack"] == "smash" and not bb:
            dmg = max(0, roll(self.rng, self.rules["smash_dice"]) + pc.d["str_mod"])
            if pc.power_next:                                  # the golem is reeling: the smash drives deep
                pc.power_next = False
                dmg += roll(self.rng, self.rules["smash_dice"])
                self.log(f"  (staggered golem: {pc.name}'s smash rolls double dice)")
            self.log(f"  {pc.name} smashes the {target} two-handed" + (" with Booming Blade" if bb_smash else ""))
            if bb_smash:
                pc.bb_mark = target
            self.damage_target(pc, target, dmg, smashed=True)
            return
        melee = climber or (pc.near and target in ("knee", "body"))
        if melee:
            weapon = pc.d["melee"]
        elif pc.ammo > 0:
            weapon = pc.d["ranged"]
            pc.ammo -= 1
        else:
            weapon = pc.d.get("fallback_ranged", pc.d["ranged"])
        adv = -1 if not melee and not pc.near and weapon.get("range", 99) < 30 else 0
        if pc.covered and target in HIGH:   # a partial view from under the ceiling
            adv = -1
        hit = self.weapon_attack(pc, weapon, target, adv)
        if melee and bb:                                 # cast as a spell, so no Martial Arts or Flurry after it
            self.log(f"  ({pc.name} used Booming Blade: no bonus-action strike)")
            if hit:
                pc.bb_mark = target
        elif melee and "bonus_attack" in pc.d and not self.bonus_used and self.target_hp(target) > 0:
            self.bonus_used = True
            flurry = pc.ki and (target == "body" or self.rules["allow_flurry_on_seals"])
            if flurry:
                pc.ki -= 1
                self.log(f"  {pc.name} uses Flurry of Blows (ki left {pc.ki})")
            for _ in range(2 if flurry else 1):
                if self.target_hp(target) > 0:
                    self.weapon_attack(pc, pc.d["bonus_attack"], target)

    def pick_target(self, pc):
        if pc.s["role"] == "body":
            return "body"
        open_seals = [s for s in self.seals if self.seals[s] > 0]
        if pc.covered and not self.rules["cover_shoots_high"]:
            return "knee" if "knee" in open_seals else "body"
        if not open_seals:
            return "body" if self.rules["ground_high_damage"] == 0 else "crystal"
        if pc.covered:
            open_seals = [s for s in open_seals if s not in HIDDEN_FROM_COVER]
            if not open_seals:
                return "body"
        if pc.near and "knee" in open_seals:
            return "knee"
        if self.rules["ground_high_damage"] == 0:              # high targets are climbers' work
            return "knee" if "knee" in open_seals else "body"
        return min(open_seals, key=lambda s: self.seals[s])

    # ---------- ground turns ----------
    def low(self, p):
        return p.up and p.hp <= p.s["heal_at"] * p.max_hp

    def drink(self, pc, who=None):
        # pc uses their action to drink a potion of healing, or give it to who
        pc.potions -= 1
        self.heal(pc, who or pc, roll(self.rng, "2d4+2"), "a potion of healing")

    def ground_turn(self, pc):
        if pc.prone:
            pc.prone = False
            self.log(f"  {pc.name} stands up")
        downed = [p for p in self.pcs if not p.dead and not p.up]
        spells = pc.d.get("spells", [])
        hurt_allies = [p for p in self.ground() if self.low(p)]
        if not downed and hurt_allies and "lay_on_hands" in spells and pc.loh:
            target = min(hurt_allies, key=lambda p: p.hp)
            amt = min(pc.loh, target.max_hp - target.hp)
            pc.loh -= amt
            self.bonus_used = True
            self.heal(pc, target, amt, "Lay on Hands")
        # bonus-action heals
        if downed and pc.s["heal_downed"]:
            if "healing_word" in spells and pc.slots:
                pc.slots -= 1
                self.bonus_used = True
                self.heal(pc, downed[0], roll(self.rng, "1d4") + pc.d["spell_mod"], "Healing Word")
            elif "lay_on_hands" in spells and pc.loh:
                amt = min(pc.loh, downed[0].max_hp)
                pc.loh -= amt
                self.bonus_used = True
                self.heal(pc, downed[0], amt, "Lay on Hands")
        if "bardic_inspiration" in spells and pc.bi_uses and not self.bonus_used:
            needy = [p for p in self.climbers() if not p.inspired] or [p for p in self.pcs if p.up and p is not pc and not p.inspired]
            if needy:
                pc.bi_uses -= 1
                needy[0].inspired = True
                self.bonus_used = True
                self.log(f"  {pc.name} gives {needy[0].name} Bardic Inspiration ({pc.bi_uses} left)")
        # action
        downed = [p for p in self.pcs if not p.dead and not p.up]
        if downed and pc.s["heal_downed"] and "cure_wounds" in spells and pc.slots:
            pc.slots -= 1
            self.heal(pc, downed[0], roll(self.rng, "1d8") + pc.d["spell_mod"], "Cure Wounds")
            return
        if downed and pc.s["heal_downed"] and pc.potions:
            return self.drink(pc, downed[0])
        if self.low(pc) and pc.potions:
            return self.drink(pc)
        if pc.s["role"] == "support" and not pc.conc and pc.slots:
            if "faerie_fire" in spells and not self.faerie_fire:
                return self.cast_on_golem(pc, "Faerie Fire", -2)
            if "bane" in spells and not self.bane:
                return self.cast_on_golem(pc, "Bane", -2)
            climbers = self.climbers()
            if "heroism" in spells and climbers and not any(p.heroism for p in self.pcs):
                pc.slots -= 1
                pc.conc = "Heroism"
                climbers[0].heroism = True
                self.log(f"  {pc.name} casts Heroism on {climbers[0].name}")
                return
        self.hit_target(pc, self.pick_target(pc))

    def cast_on_golem(self, pc, spell, save_bonus):
        # Faerie Fire (Dex) or Bane (Cha) on the golem; both golem saves are -2
        pc.slots -= 1
        pc.casts += 1
        total = roll(self.rng, "1d20") + save_bonus - self.bane_d4()
        ok = total < pc.d["spell_dc"]
        self.log(f"  {pc.name} casts {spell} on the golem: its save {total} vs DC {pc.d['spell_dc']} -> {'affected' if ok else 'resisted'}")
        if ok:
            pc.conc = spell
            if spell == "Faerie Fire":
                self.faerie_fire = pc.name
                if self.rules["faerie_fire_one_target"]:      # lights the lowest open seal, else the crystal
                    open_seals = [s for s in self.seals if self.seals[s] > 0]
                    self.ff_target = min(open_seals, key=lambda s: self.seals[s]) if open_seals else "crystal"
                    self.log(f"  Faerie Fire outlines the {self.ff_target}")
            else:
                self.bane = pc.name

    def pc_turn(self, pc):
        if pc.dead:
            return
        if not pc.up:
            if not pc.stable:
                self.death_save(pc)
            return
        self.bonus_used = False
        pc.bb_mark = None                                # Booming Blade lasts until the caster's next turn
        if pc.heroism:
            pc.temp = max(pc.temp, 2)
        self.log(f"{pc.name} ({pc.hp} HP, {pc.where}):")
        self.hook("pc_turn_start", pc)
        if pc.restrained:                                # use the action to break free (Strength check)
            bonus = max(pc.d["athletics"], pc.d["str_mod"])
            if self.check(pc, bonus, pc.restrain_dc, "Strength check to break free") >= 0:
                pc.restrained = False
                self.log(f"  {pc.name} breaks free")
            return
        if pc.s["role"] == "climb":
            self.climber_turn(pc)
            pc.on_hand = False
        else:
            if pc.s["cover_at"] is not None and pc.zone is None:   # duck under cover when hurt, come out when healed
                hide = pc.hp <= pc.s["cover_at"]
                if hide != pc.covered:
                    pc.covered = hide
                    pc.near = not hide and pc.s["position"] == "near"
                    self.log(f"  {pc.name} {'takes cover under the ceiling' if hide else 'comes out from cover'}")
            self.ground_turn(pc)

    # ---------- the golem ----------
    def hook(self, name, *args):
        # call a mutation hook on every mutation -> True if any returned True
        return any([getattr(m, name)(*args) for m in self.mutations])

    def carry_to_palm(self):
        # swat jumpers ride the back of the hand to the palm
        for c in self.climbers():
            if c.to_palm:
                c.to_palm = False
                if ZONES[c.zone] in ("Legs", "Torso", "Shoulders"):
                    c.zone = ZONES.index("Palm")
                self.log(f"  the hand carries {c.name} to the Palm")

    def golem_turn(self):
        self.pool = self.st["legendary_pool"]
        self.hook("golem_turn_start")
        if self.rules["regen_from_round"] is not None and self.round >= self.rules["regen_from_round"]:
            n = self.rules["regen_per_round"]              # the crystal knits its unbroken parts back together
            for seal in self.seals:
                if 0 < self.seals[seal] < self.rules["seal_hp"]:
                    self.seals[seal] = min(self.rules["seal_hp"], self.seals[seal] + n)
            if self.crystal < self.rules["crystal_hp"] and all(v <= 0 for v in self.seals.values()):
                self.crystal = min(self.rules["crystal_hp"], self.crystal + n)
            self.log(f"  the crystal pulses: damaged seals and crystal regain {n} HP")
        blocking = self.sweep_block
        self.log(f"Golem turn (seals {self.seals}, crystal {max(0, self.crystal)}):")
        if not self.rules["swat_carry_at_end"]:
            self.carry_to_palm()
        if self.round % self.rules["shake_off_every"]:
            self.log("  no shake-off this round")
        elif self.skip_shake:
            self.skip_shake = False
            self.log("  staggered: no shake-off this turn")
        else:
            for c in self.climbers():
                braced = self.rules["braced_at_seal"] and any(
                    ZONES[c.zone] == z and self.seals[s] > 0 for s, z in SEAL_ZONE.items())
                bonus = max(c.d["saves"]["str"], c.d["saves"]["dex"])
                if self.check(c, bonus, self.st["dc"], "shake-off save" + (" (braced)" if braced else ""), 1 if braced else 0) < 0:
                    self.fall(c, "shake-off", extra_d10=ZONES[c.zone] == "Blade")
        for c in self.climbers():
            if ZONES[c.zone] == "Palm" and not c.on_hand and (self.palm_up() or self.g["crush_after_palm"]):
                if self.st["palm_crush"]:
                    self.hurt(c, roll(self.rng, self.st["palm_crush"]), "palm crush")
                if c.up and c.zone is not None and self.st["palm_throw"]:   # then it throws them down
                    dmg = roll(self.rng, self.st["palm_throw"])
                    dc = self.st["palm_throw_dc"] or self.st["dc"]
                    ok = self.save(c, ["dex"], dc, "Dex save vs the throw") >= 0
                    c.zone, c.near, c.covered, c.prone = None, True, False, not ok
                    self.log(f"  the golem throws {c.name} down" + (", landing on their feet" if ok else ", prone"))
                    self.hurt(c, dmg // 2 if ok else dmg, "thrown from the palm")
        if self.end_check():
            return
        if blocking and self.rules["stagger_loses_action"]:
            self.log("  staggered: it loses its action")
        else:
            self.golem_action()
        if self.rules["swat_carry_at_end"]:
            self.carry_to_palm()
        for p in self.pcs:
            p.window_dmg = p.window_body = 0
        if blocking:
            self.sweep_block = False

    def golem_action(self):
        up = [p for p in self.pcs if p.up]
        if not up:
            return
        up = [p for p in up if not p.covered]
        if not up:
            self.log("  nobody it can reach")
            return
        # K: most seal/crystal damage (this turn, then whole fight), else most body damage, else the best hitter
        caster_first = self.g["target"] == "casters"   # concentrating casters, then anyone who has cast a spell
        top = max(up, key=lambda p: ((bool(p.conc), p.casts > 0) if caster_first else (0, 0),
                                     p.window_dmg, p.total_dmg, p.window_body, p.total_body, self.threat(p),
                                     self.rng.random()))
        reach = lambda p: p.zone is None and (p.near or self.g["moves"])
        if reach(top):
            if not top.near and self.g["moves"]:
                self.booming("knee")                       # it walks to reach them
                self.booming("body")
            self.booming("crystal")                        # the sword swings
            adv = 1 if top.prone or top.restrained else 0
            b = self.bane_d4()
            w = self.st["broadsword"]
            hit, crit, nat = attack(self.rng, w["hit"] - b, top.d["ac"], adv)
            self.log(f"  Broadsword at {top.name}: {nat}+{w['hit']}{f'-{b} bane' if b else ''} vs AC {top.d['ac']} -> {'CRIT' if crit else 'hit' if hit else 'miss'}")
            if hit:
                self.hurt(top, damage(self.rng, w["dice"], w["bonus"], crit), "broadsword")
            self.blade_swing()
        else:
            b = self.bane_d4()
            w = self.st["bolt"]
            hit, crit, nat = attack(self.rng, w["hit"] - b, top.d["ac"], 1 if top.restrained else 0)
            self.log(f"  Crystal Bolt at {top.name}: {nat}+{w['hit']}{f'-{b} bane' if b else ''} vs AC {top.d['ac']} -> {'CRIT' if crit else 'hit' if hit else 'miss'}")
            if hit:
                self.hurt(top, damage(self.rng, w["dice"], w["bonus"], crit), "crystal bolt")

    def threat(self, pc):
        # pc -> average damage of their best attack (used only to break ties in K)
        def avg(w):
            dice, bonus = self.split(w["dmg"])
            n, size = map(int, dice.split("d"))
            return n * (size + 1) / 2 + bonus
        return max(avg(pc.d["melee"]), avg(pc.d["ranged"]))

    def blade_swing(self):
        # a climber on the blade is swung with every sword attack
        for c in self.climbers():
            if ZONES[c.zone] == "Blade" and self.save(c, ["str", "dex"], self.st["dc"], "hold on to the swinging blade") < 0:
                self.fall(c, "thrown from the blade", extra_d10=True)

    def legendary(self):
        # called after each creature's turn; spends the pool per the golem tactics
        if self.pool == 0 or self.over or self.hook("legendary"):
            return
        climbers = self.climbers()
        ground_up = [p for p in self.ground() if p.up and not p.covered]
        palm_gone = not self.palm_up() and self.g["sweep_every_turn_after_palm"]
        if self.formation == "bunched":
            self.cone = [p for p in self.ground() if not p.covered]
        else:
            self.cone = [p for p in self.ground() if not p.covered and self.rng.random() < self.g["spread_cone_chance"]]
        caught = sum(p.up for p in self.cone)
        many = self.g["sweep_if_catches_more_than"] is not None and caught > self.g["sweep_if_catches_more_than"]
        quiet = climbers and self.g["no_sweep_while_climbing"] and not palm_gone
        raging = self.rules["rage_from_round"] is not None and self.round >= self.rules["rage_from_round"]
        quiet = quiet and not raging
        want_sweep = caught and not quiet and (raging or (not climbers or palm_gone or many
                                    or (self.formation == "bunched" and self.g["sweep_if_bunched"])
                                    or (self.g["sweep_if_palm"] and any(ZONES[c.zone] == "Palm" for c in climbers))))
        if want_sweep and self.pool == self.st["legendary_pool"]:
            if not self.sweep_block:
                return self.sweep()
            if not self.blocked_logged:
                self.blocked_logged = True
                self.result["sweeps_blocked"] += 1
                self.log("  (golem wants to Sweep but is staggered)")
        can_swat = self.palm_up() or self.g["swat_after_palm"]
        reachable = [c for c in climbers if self.swattable(c)]
        if reachable and can_swat and self.swats < self.g["max_swats_per_round"]:
            self.swat(reachable)

    def sweep(self):
        self.pool = 0
        self.booming("crystal")
        self.result["sweeps"] += 1
        caught = self.cone
        dice = self.st["sweep_dice"] if self.palm_up() else self.st["sweep_dice_two_handed"]
        self.log(f"  LEGENDARY: Sweep ({dice}) catches {', '.join(p.name for p in caught)}")
        for p in caught:
            if not p.up:
                self.hurt(p, 1, "sweep")
                continue
            dmg = roll(self.rng, dice)
            if self.save(p, ["dex"], self.st["dc"], "Dex save vs Sweep") >= 0:
                dmg //= 2
            self.hurt(p, dmg, "sweep")
        self.blade_swing()
        self.end_check()

    def swat(self, climbers):
        self.pool -= 1
        self.booming("palm")                               # the hand moves; this may break the palm seal
        self.swats += 1
        self.result["swats"] += 1
        climbers = [c for c in self.climbers() if self.swattable(c)]
        if not climbers or self.end_check():
            return
        c = max(climbers, key=lambda p: (p.window_dmg, p.zone))
        b = self.bane_d4()
        w = self.st["swat"]
        hit, crit, nat = attack(self.rng, w["hit"] - b, c.d["ac"], 1 if c.restrained else 0)
        self.log(f"  LEGENDARY: Swat at {c.name} ({ZONES[c.zone]}): {nat}+{w['hit']}{f'-{b} bane' if b else ''} vs AC {c.d['ac']} -> {'CRIT' if crit else 'hit' if hit else 'miss'}")
        if not hit:
            return
        if self.g["swat_damage"]:
            self.hurt(c, damage(self.rng, w["dice"], w["bonus"], crit), "swat")
        if not c.up:
            return
        margin = self.save(c, ["str", "dex"], self.st["dc"], "save vs knock-off")
        if margin < 0:
            self.fall(c, "swatted off")
        elif margin >= 5 and c.s["swat_jump"] and ZONES[c.zone] in ("Legs", "Torso", "Shoulders") and self.palm_up():
            # beat the save by 5: jump onto the back of the hand, no check (Joseph). It puts them at the
            # palm seal, and the golem won't throw them before their next turn.
            c.zone, c.on_hand = ZONES.index("Palm"), True
            self.log(f"  {c.name} jumps onto the back of the hand, at the palm seal")

    def quake(self):
        self.log("Lair: QUAKE")
        for p in self.pcs:
            if not p.up:
                continue
            if self.save(p, ["dex"], self.st["dc"], "Dex save vs Quake") < 0:
                if p.zone is not None:
                    parent = PARENT[ZONES[p.zone]]
                    p.zone = None if parent is None else ZONES.index(parent)
                    self.log(f"  {p.name} slips back to {p.where}")
                else:
                    p.prone = True
                    self.log(f"  {p.name} is knocked prone")

    # ---------- the fight ----------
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
                self.over = "loss"
                self.log("Round limit reached")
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
                    if not self.end_check():
                        self.legendary()
                if self.end_check():
                    break
        self.log(f"FIGHT OVER: {self.over.upper()} after {self.round} rounds")
        return self.summary()

    def should_retreat(self):
        n = self.rules["retreat_when_down"]
        down = sum(not p.up for p in self.pcs)
        return n is not None and down >= n and any(p.up for p in self.pcs)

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
    total.update({"win": r["win"], "dead": dead, "dropped": sorted(total["dropped"]), "attempts": attempt})
    for k in ("outcome", "broken", "potions"):
        total.pop(k, None)
    return total, log

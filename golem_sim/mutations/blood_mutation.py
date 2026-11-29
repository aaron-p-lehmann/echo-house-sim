"""Barovia's blood mutation (The Golem: Blood (Barovia)). Works on any stage that lists "blood_mutation".

Lair action: blood spreads. The seals are heavily obscured (except one a climber found and is still
at, Joseph), and for characters the blood works like
web: a Dex save at the start of their turn or restrained (break free with a Strength check).
Legendary action (2): the golem draws the blood into itself, hurting everyone in it, healing the crystal
(up to a cap per draw; Joseph: only the crystal). The seals are uncovered until the
blood spreads again.

Every open question in Open Questions (Barovia) is a setting in DEFAULTS. Override them in a stage or
scenario: "mutation_settings": {"blood_mutation": {"web_dc": 14, ...}}.
"""
from . import Mutation
from ..dice import roll
from ..settings import SEAL_ZONE, ZONES


class BloodMutation(Mutation):
    DEFAULTS = {
        "spread_rounds": "even",       # lair action rounds it spreads the blood: "even", "odd" or "every"
                                       # (the Quake keeps the other rounds; a lair action can't repeat)
        "obscures_seals": True,        # spread blood hides the seals
        "ground_disadvantage": True,   # ground attacks on hidden seals and the crystal at disadvantage
        "find_seal_cost": "action",    # a climber finding a hidden seal: "action", "bonus", "check" (a bonus action
                                       # and a Perception check; on a failure the action finds it), or "none"
        "find_dc": None,               # that check's DC (None = the golem's DC)
        "marks_last": "broken",        # a seal a spotter marked stays visible until "broken", or until the blood "spread"s
        "faerie_fire_reveals": False,  # the seal Faerie Fire outlines is visible through the blood (option, Joseph to decide)
        "web": True,                   # the blood works like web on characters
        "web_dc": None,                # its save and escape DC (None = the golem's DC)
        "web_hits_climbers": False,    # climbers on the golem are caught too
        "web_reaches_cover": True,     # the blood reaches characters under the ceiling
        "acid": None,                  # acidic blood: dice each character in it takes at the end of their turn (Joseph's idea)
        "acid_hits_downed": True,      # ...the downed too (a hit at 0 HP is a failed death save)
        "prone_stuck": True,           # a character lying in the blood is stuck in it, no save (Joseph: it's a web)
        "deep": False,                 # the blood is deep enough to cover a prone character: no spells (Joseph's idea)
        "submerged_casting": "no",     # a submerged character: "no" spells, or "drown" (cast, but start drowning:
                                       # still under after Con-mod rounds (at least 1) = 0 HP)
        "flyers_above": True,          # a character who can fly hovers over the blood on the ground (Joseph)
        "draw": True,                  # the blood-draw legendary action
        "draw_cost": 2,
        "draw_ground_dice": "1d6",     # to each conscious character in the blood
        "draw_climber_dice": "2d6",    # to each climber
        "draw_heal_cap": 0.5,          # max crystal healing per draw, as a share of its max HP
        "draw_heals_seals": False,     # leftover healing goes to damaged seals too (Joseph: only the crystal)
        "keeps_found_seal": True,      # new blood doesn't cover a seal a climber found and is still at (Joseph);
                                       # "always": found seals stay found; False: new blood covers them all
        "draw_uncovers": True,         # after a draw the seals are visible until the blood spreads again (the doc)
        "draw_covers": False,          # ...or the drawn blood covers the seals again (Joseph: it doesn't)
        "draw_clears_web": True,       # drawing the blood in frees anyone it restrained (Joseph)
        "sweep_splash": False,         # the sweep throws blood: everyone it hits on the ground saves vs the web
        "draw_when": "damaged",        # "damaged": only if the crystal (or a seal, if draws heal them) is hurt; "always"
        "draws_per_round": 1,
    }

    def __init__(self, fight, settings=None):
        super().__init__(fight, settings)
        self.blood_up = False
        self.draws = 0
        fight.obscured_disadvantage = self.s["ground_disadvantage"]
        fight.find_seal_cost = self.s["find_seal_cost"]
        fight.find_dc = self.s["find_dc"]
        fight.ff_reveals = self.s["faerie_fire_reveals"]

    def dc(self):
        return self.s["web_dc"] or self.fight.st["dc"]

    def in_blood(self, pc):
        if pc.zone is not None:
            return self.s["web_hits_climbers"]
        if pc.d["fly"] and self.s["flyers_above"]:
            return False
        return not pc.covered or self.s["web_reaches_cover"]

    def round_start(self):
        self.draws = 0

    def lair_action(self):
        f = self.fight
        r = self.s["spread_rounds"]
        if r == "every" or (r == "even") == (f.round % 2 == 0):
            if not self.blood_up:
                f.log("Lair: blood pours from the ceiling, the walls and the seals")
            self.blood_up = True
            f.seals_obscured = self.s["obscures_seals"]
            if self.s["marks_last"] == "spread":
                f.marked.clear()
            self.cover_found()
            return True
        return False

    def sword_hit(self, pc, crit, saved):
        # the sweep (and the sword) sprays blood over whoever it hits on the ground
        f = self.fight
        if (self.s["sweep_splash"] and self.blood_up and self.s["web"] and pc.up and pc.zone is None
                and not pc.restrained and self.in_blood(pc)):
            if f.save(pc, ["dex"], self.dc(), "Dex save vs the splashing blood") < 0:
                pc.restrained, pc.restrain_dc = True, self.dc()
                f.log(f"  {pc.name} is splashed and stuck in the blood (restrained)")

    def turn_end(self, actor):
        # acidic blood burns whoever ends their turn in it
        f = self.fight
        if not (self.s["acid"] and self.blood_up) or not hasattr(actor, "d") or actor.dead or actor.zone is not None:
            return
        if not self.in_blood(actor) or (not actor.up and not self.s["acid_hits_downed"]):
            return
        f.hurt(actor, roll(f.rng, self.s["acid"]), "acidic blood")

    def submerges(self, pc):
        return (self.s["deep"] and self.blood_up and pc.up and pc.zone is None and pc.prone
                and self.in_blood(pc))

    def cover_found(self):
        # fresh blood covers every found seal but one a climber is still at (keeps_found_seal)
        for p in self.fight.pcs:
            p.found = {s for s in p.found if self.s["keeps_found_seal"] == "always" or (
                       self.s["keeps_found_seal"] and p.up and p.zone == ZONES.index(SEAL_ZONE[s]))}

    def pc_turn_start(self, pc):
        f = self.fight
        if self.blood_up and self.s["web"] and not pc.restrained and self.in_blood(pc):
            if pc.prone and self.s["prone_stuck"]:         # lying in the web: stuck, no save (Joseph)
                pc.restrained, pc.restrain_dc = True, self.dc()
                f.log(f"  {pc.name} is lying in the blood: stuck (restrained)")
            elif f.save(pc, ["dex"], self.dc(), "Dex save vs the blood") < 0:
                pc.restrained, pc.restrain_dc = True, self.dc()
                f.log(f"  {pc.name} is stuck in the blood (restrained)")

    def damaged(self):
        f = self.fight
        return (0 < f.crystal < f.rules["crystal_hp"]
                or (self.s["draw_heals_seals"] and any(0 < hp < f.rules["seal_hp"] for hp in f.seals.values())))

    def legendary(self):
        f = self.fight
        if not (self.s["draw"] and self.blood_up and f.pool >= self.s["draw_cost"]
                and self.draws < self.s["draws_per_round"]):
            return False
        if self.s["draw_when"] == "damaged" and not self.damaged():
            return False
        f.pool -= self.s["draw_cost"]
        self.draws += 1
        f.log("  LEGENDARY: the golem draws the blood into itself")
        total = 0
        for p in f.pcs:
            if not p.up:
                continue
            if p.zone is not None:
                dice = self.s["draw_climber_dice"]
            elif self.in_blood(p):
                dice = self.s["draw_ground_dice"]
            else:
                continue
            dmg = roll(f.rng, dice)
            before = p.hp
            f.hurt(p, dmg, "blood draw")
            total += before - p.hp
        self.heal(total)
        if self.s["draw_covers"]:                         # the blood soaks into the seals and covers them
            f.seals_obscured = True
            self.cover_found()
        elif self.s["draw_uncovers"]:
            f.seals_obscured = False
        if self.s["draw_clears_web"]:
            self.blood_up = False
            for p in f.pcs:
                p.restrained = False
        return True

    def heal(self, amount):
        # damage drawn -> heals the crystal (capped) and then damaged seals; broken seals stay broken
        f = self.fight
        cap = int(self.s["draw_heal_cap"] * f.rules["crystal_hp"])
        if 0 < f.crystal < f.rules["crystal_hp"]:
            h = min(amount, cap, f.rules["crystal_hp"] - f.crystal)
            f.crystal += h
            amount -= h
            f.log(f"  the crystal heals {h}")
        if self.s["draw_heals_seals"]:
            for seal, hp in f.seals.items():
                if amount <= 0:
                    break
                if 0 < hp < f.rules["seal_hp"]:
                    h = min(amount, f.rules["seal_hp"] - hp)
                    f.seals[seal] += h
                    amount -= h
                    f.log(f"  the {seal} seal heals {h}")

"""Tepest's wicker mutation, without the poppets (The Golem: Wicker (Tepest), Tepest smash). Works on
any stage that lists "wicker_mutation". The poppets will be a separate piece.

Difficult terrain: climbers move at half speed (Joseph: climbing is normally full speed).
Burning (lair action): the golem is set on fire. While it burns, everyone climbing it takes 1d4 fire
after every turn in the initiative order, and its sword adds 2d6 fire.
The cage (legendary, 2): an attack roll to grab a character and put them in the cage in its chest.
They're restrained until they deal 20 damage to the cage (which doesn't count toward staggering) or
pass a DC 17 Strength check. While the golem burns, a caged character takes its fire damage.

Every open question in Open Questions (Tepest) is a setting in DEFAULTS. Override them in a stage or
scenario: "mutation_settings": {"wicker_mutation": {"cage_break_dc": 16, ...}}.
"""
from . import Mutation
from ..dice import roll, attack
from ..settings import ZONES


class WickerMutation(Mutation):
    DEFAULTS = {
        # difficult terrain
        "difficult_terrain": True,      # the wicker is hard to climb...
        "terrain_effect": "dc",         # ..."dc": climb checks are harder (Joseph); "half_speed": climbers move at half
        "terrain_dc": 2,                # what "dc" adds to climb checks
        "terrain_slows_flyers": False,  # ...and flyers too (flying over the body)
        # vines (Joseph): when a seal breaks, wicker vines grab the climber instead of shaking them off
        "vines_catch": False,           # (tested 2026-11-29: no help; see RULES section 21)
        "vine_dc": 12,                  # Athletics or Acrobatics to slip free; held fast till then
        "vine_escape": "bonus",         # slipping free takes the "bonus" action (the turn goes on) or the "action"
        # burning
        "burn": True,
        "burn_rounds": "even",          # lair rounds it lights itself: "even", "odd" or "every" (Quake keeps the rest)
        "burn_duration": 1,             # rounds it stays alight once lit
        "climber_fire": "1d4",          # fire on each climber...
        "fire_tick": "every_turn",      # ..."every_turn" in the initiative order, or "golem_turn" only
        "sword_fire": "2d6",            # added to the sword (and sweep) while burning
        "fire_on_sweep": True,
        "fire_on_bolt": False,
        "spread_round": None,           # escalation (2026-12-05): from this round the fire never goes out and spreads
                                        # to the wicker on the floor...
        "floor_fire": "1d6",            # ...burning each character on the ground (not under the ceiling) at the end of
                                        # their own turn, so a long fight gets deadly instead of just long
        "self_burn": None,              # dice the golem takes on its own turn while burning (None = flavor only)
        "self_burn_staggers": False,    # ...and whether that counts toward a stagger
        # the cage
        "cage": True,
        "cage_cost": 2,
        "cages_per_round": 1,
        "cage_capacity": 1,             # characters it can hold at once
        "cage_hit": None,               # grab attack bonus (None = the broadsword's)
        "cage_targets": "near",         # who it can grab: "near" (on the ground in its reach; Joseph), "climber",
                                        # or "near_or_climber"
        "swat_then_cage": True,         # a climber swatted off onto the floor is picked up for the cage at once if it
                                        # has the points (Joseph: a strategy it likes)
        "prisoner_smashes": True,       # a prisoner smashes their way out as if the cage were a seal (Joseph)
        "cage_hp": 20,                  # damage to the cage that frees its prisoner (not toward stagger)
        "cage_ac": 15,
        "cage_break_dc": 17,            # Strength check from inside (their action)
        "cage_fire": True,              # a caged character burns while the golem does
        "free_caged": True,             # ground allies attack the cage to free a friend
        "freed_to": "chest",            # a freed character is on the golem at the chest (Torso), climbing-wise (Joseph);
                                        # "drop": they fall from it (20 ft, no catch)
    }

    def __init__(self, fight, settings=None):
        super().__init__(fight, settings)
        f = fight
        if self.s["difficult_terrain"] and self.s["terrain_effect"] == "dc":
            f.climb_dc_bonus = self.s["terrain_dc"]
        elif self.s["difficult_terrain"]:
            f.climb_factor = 0.5
            if self.s["terrain_slows_flyers"]:
                f.fly_factor = 0.5
        self.base_sword = f.st["broadsword"]["dice"]
        self.base_sweep = (f.st["sweep_dice"], f.st["sweep_dice_two_handed"])
        self.base_bolt = f.st["bolt"]["dice"] if f.st["bolt"] else None
        self.burning_until = 0          # last round it's alight
        self.caged = {}                 # PC -> damage the cage has taken
        self.pickup = None              # a climber it just swatted to the floor, to cage next
        self.cages = 0
        f.st["cage_ac"] = self.s["cage_ac"]

    def burning(self):
        r = self.fight.round
        return r <= self.burning_until or (self.s["spread_round"] is not None and r >= self.s["spread_round"]
                                           and self.burning_until > 0)

    def spread(self):
        return self.s["spread_round"] is not None and self.fight.round >= self.s["spread_round"] and self.burning()

    def set_fire(self, on):
        # the bolt carries the fire in its dice; the sword's fire is dealt separately (sword_hit), so a
        # burning poppet can shield its double from it and fire resistance applies
        f = self.fight
        if self.s["fire_on_bolt"] and self.base_bolt:
            f.st["bolt"]["dice"] = self.base_bolt + (("+" + self.s["sword_fire"]) if on else "")

    def sword_hit(self, pc, crit, saved):
        if not self.burning() or pc.dead:
            return
        f = self.fight
        dice = self.s["sword_fire"]
        if crit:
            dice = "+".join([dice, dice])
        dmg = roll(f.rng, dice)
        if saved:
            if not self.s["fire_on_sweep"]:
                return
            dmg //= 2
        f.burn(pc, dmg, "the burning sword")

    # ---------- burning ----------
    def round_start(self):
        self.cages = 0
        self.set_fire(self.burning())

    def lair_action(self):
        f = self.fight
        r = self.s["burn_rounds"]
        if self.spread():
            return False                                   # already burning for good: the lair does something else
        if not self.s["burn"] or not (r == "every" or (r == "even") == (f.round % 2 == 0)):
            return False
        self.burning_until = f.round + self.s["burn_duration"] - 1
        self.set_fire(True)
        f.log("Lair: the wicker golem bursts into flame")
        return True

    def turn_end(self, actor):
        f = self.fight
        if actor in self.caged and not actor.restrained:   # broke out with a Strength check this turn
            self.release(actor, "they break out of the cage")
        if not self.burning():
            return
        if self.spread() and actor != "golem" and getattr(actor, "zone", 0) is None and actor.up \
                and not actor.covered and not actor.airborne and actor not in self.caged:
            f.burn(actor, self.s["floor_fire"], "the burning floor")
        if self.s["fire_tick"] == "golem_turn" and actor != "golem":
            return
        for c in f.climbers():
            f.burn(c, self.s["climber_fire"], "the burning wicker")
        if self.s["cage_fire"]:
            for p in list(self.caged):
                if not p.dead:
                    f.burn(p, self.s["climber_fire"], "burning in the cage")
        if actor == "golem" and self.s["self_burn"]:
            dmg = roll(f.rng, self.s["self_burn"])
            f.log(f"  the golem burns itself for {dmg}")
            if self.s["self_burn_staggers"]:
                f.body_dmg += dmg

    # ---------- the cage ----------
    def grabbable(self, p):
        if not p.up or p in self.caged or p.covered:
            return False
        t = self.s["cage_targets"]
        climber, near = p.zone is not None, p.zone is None and (p.near or self.fight.g["moves"])
        return (t == "climber" and climber) or (t == "near" and near) or (t == "near_or_climber" and (climber or near))

    def post_break_fall(self, pc):
        # vines reach out of the broken seal and hold the climber where they are
        if not self.s["vines_catch"]:
            return False
        pc.restrained, pc.restrain_dc, pc.vine_held = True, self.s["vine_dc"], True
        self.fight.log(f"  wicker vines lash out of the broken seal and hold {pc.name} fast")
        return True

    def can_cage(self):
        f = self.fight
        return (self.s["cage"] and f.pool >= self.s["cage_cost"] and self.cages < self.s["cages_per_round"]
                and len(self.caged) < self.s["cage_capacity"])

    def after_swat(self, pc):
        # swat the climber down (1 point); at its next chance (2 points) it picks them up for the cage (Joseph)
        if self.s["swat_then_cage"]:
            self.pickup = pc
        return False

    def legendary(self):
        f = self.fight
        if not self.can_cage():
            return False
        p = self.pickup
        self.pickup = None
        if p is not None and p.up and p.zone is None and p not in self.caged and not p.covered:
            self.grab(p)                                # the climber it just swatted to the floor
            return True
        targets = [p for p in f.pcs if self.grabbable(p)]
        if not targets:
            return False
        target = max(targets, key=lambda p: (p.has_stake, p.window_dmg, p.total_dmg, f.rng.random()))
        self.grab(target)
        return True

    def grab(self, target):
        f = self.fight
        f.pool -= self.s["cage_cost"]
        self.cages += 1
        bonus = self.s["cage_hit"] if self.s["cage_hit"] is not None else f.st["broadsword"]["hit"]
        hit, crit, nat = attack(f.rng, bonus, f.ac(target), 1 if (target.prone or target.restrained) else 0)
        f.log(f"  LEGENDARY: the golem grabs for {target.name}: {nat}+{bonus} vs AC {target.d['ac']} -> {'hit' if hit else 'miss'}")
        if hit:
            self.caged[target] = 0
            target.zone, target.restrained, target.restrain_dc = None, True, self.s["cage_break_dc"]
            target.covered = True                       # inside the chest: out of reach of sword and sweep
            target.cage_home = (target.near, target.s["area"] == "ceiling")
            f.log(f"  {target.name} is shut in the wicker cage in its chest")

    def ground_target(self, pc):
        if self.caged and self.s["free_caged"] and pc not in self.caged:
            return "cage"
        return None

    def target_damage(self, pc, target, physical, magic):
        if target == "cage" and self.caged:
            prisoner = next(iter(self.caged))
            self.caged[prisoner] += physical + magic
            self.fight.log(f"  {physical + magic} to the cage ({self.caged[prisoner]}/{self.s['cage_hp']})")
            if self.caged[prisoner] >= self.s["cage_hp"]:
                prisoner.restrained = False
                self.release(prisoner, "the cage breaks open")
        return physical, magic

    def prisoner_turn(self, pc):
        # a prisoner smashes at the cage as if it were a seal (Joseph), unless a Strength check is the better bet
        f = self.fight
        if pc not in self.caged or not self.s["prisoner_smashes"]:
            return False
        if max(pc.d["athletics"], pc.d["str_mod"]) + 10.5 >= self.s["cage_break_dc"]:
            return False                                # strong enough: the engine's Strength check
        dmg = max(0, roll(f.rng, f.rules["smash_dice"]) + pc.d["str_mod"])
        self.caged[pc] += dmg
        f.log(f"  {pc.name} smashes the cage from inside: {dmg} ({self.caged[pc]}/{self.s['cage_hp']})")
        if self.caged[pc] >= self.s["cage_hp"]:
            pc.restrained = False
            self.release(pc, "they smash the cage open")
        return True

    def pc_turn_start(self, pc):
        # a prisoner who broke free last turn (restrained cleared by the engine's Strength check) gets out
        if pc in self.caged and not pc.restrained:
            self.release(pc, "they break out of the cage")

    def release(self, pc, why):
        f = self.fight
        self.caged.pop(pc, None)
        near, covered = getattr(pc, "cage_home", (True, False))
        pc.covered, pc.near = covered, near
        f.log(f"  {pc.name} is free: {why}")
        if pc.up:
            pc.zone = ZONES.index("Torso")
            pc.near, pc.covered = True, False
            if self.s["freed_to"] == "drop":
                f.fall(pc, "dropping out of the cage", catch=False)
            else:
                f.log(f"  {pc.name} is out on the golem's chest")

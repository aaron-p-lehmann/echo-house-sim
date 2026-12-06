"""Tepest's wicker poppets (The Golem: Tepest smash), as a separate mutation: "poppets". Usually listed
with "wicker_mutation", whose burning they catch.

First lair action: a wicker poppet of each character steps off the golem. After that they act together
on one initiative count of their own. Each fights like a ghoul with maximum hit points (40); its claws
frighten its own double (Joseph: fear instead of the ghoul's paralysis) and no one else, and it prefers to attack its own double. Poppets can't climb
(the doc), unless "climb" is on: then a poppet climbs after a double who's on the golem.
Fire: a poppet close enough to the burning golem catches fire. While a character's poppet burns, that
character is immune to fire: each time they would take fire damage, the poppet takes 1d4 instead, so
it burns until that destroys it. The DM sets someone's poppet on fire early so the party sees it.

Every open question in Open Questions (Tepest) is a setting in DEFAULTS. Override them in a stage or
scenario: "mutation_settings": {"poppets": {"climb": true, ...}}.
"""
from . import Mutation
from ..dice import roll, attack, damage, test
from ..settings import ZONES, HEIGHT, route


class Poppet:
    def __init__(self, double, s):
        self.double, self.name = double, f"{double.name}'s poppet"
        self.hp, self.ac = s["hp"], s["ac"]
        self.zone = None            # None = on the ground
        self.burning = False
        self.at_feet = False        # right at the golem (close enough to catch its fire)
        self.holding = False        # has its double grappled and held down
        self.grabbing = False       # has hold of its double on the ground (ground_grab)
        self.reaction = None        # the round it last used its reaction
        self.hindering = False      # grappling its climbing double, in the way of their smashes

    @property
    def alive(self):
        return self.hp > 0


class PoppetGroup:
    # the poppets' shared turn in the initiative order
    def __init__(self, mutation, init):
        self.m, self.name, self.init = mutation, "poppets", init

    def turn(self):
        self.m.take_turn()


class Poppets(Mutation):
    DEFAULTS = {
        "spawn_round": 1,               # the lair action of this round brings them out (the first)
        "initiative": 2,                # ghoul Dex +2; one roll for all of them
        "hp": 40, "ac": 12,             # ghoul, max HP
        "claws": {"hit": 4, "dice": "2d4", "bonus": 2},
        "bite": {"hit": 2, "dice": "2d6", "bonus": 2},
        "attack": "claws",              # "claws" (its touch effect on the double) or "bite"
        "touch_effect": "frightened",   # what the claws do to its own double: "frightened" (Joseph, in place
                                        # of the ghoul's paralysis), "paralyzed", or None
        "touch_save": "wis",            # the save against it: "wis" for fear, "con" for paralysis
        "paralysis_dc": 10,             # its DC; the double repeats the save at the end of each of their turns
        "elves_immune": True,           # elves are immune to ghoul paralysis (not to fear)
        "unreachable_double": "other",  # double out of reach: attack the nearest "other" character, or "wait"
        "climb": False,                 # poppets climb after a double on the golem (the doc: they can't)
        "grapple": False,               # (Joseph) a poppet that reaches its double on the golem grapples and drags them
                                        # off (contest: its Athletics vs theirs or Acrobatics), then holds them down
                                        # (restrained) and claws; they escape with Athletics or Acrobatics
        "claw_grapples": False,         # (Joseph) a claw hit on its double also grapples them, no contest: "climber" (on
                                        # the golem: dragged off and held down), "all" (on the ground too: held), False
        "grapple_bonus": 3,             # its grapple: Str +1, proficient (ghoul)
        "grapple_adv_climbing": True,   # advantage grappling a climber: they're climbing, it only has to hang on (Joseph)
        "cling_swat_disadvantage": False,   # a poppet clinging to its climbing double gives them disadvantage on swat
                                            # knock-off saves (Joseph's option)
        "own_fire": True,               # a burning poppet burns its own double on a hit, or each turn it holds them
                                        # (Joseph): its own fire gets through the protection it gives
        "waits_at_feet": True,          # a climber's poppet waits at the golem's feet (and so catches its fire);
                                        # False: it goes after someone else on the ground
        "drag_spikes": None,            # (Joseph) dice of piercing damage when a dragged double lands on the wicker poppet
                                        # under them, like a spiked pit's spikes: not falling damage, so Slow Fall doesn't help
        "help_shooter": False,          # (Joseph) a ground character with no poppet of their own to fight attacks the
                                        # stake holder's poppet (while the party still fights poppets)
        "ground_grab": False,           # (Joseph) beside its double on the ground and not holding them: it tries to
                                        # grab them (its action, contest) instead of clawing; then holds and claws
        "cling_burn": False,            # (Joseph) a burning poppet beside its climbing double burns them at the end of
                                        # every turn, like the burning wicker (its own fire gets through)
        "hinder_smash": False,          # (Joseph) a poppet beside its climbing double grapples them (contest, not pulling
                                        # them off); while it holds on, each smash needs an attack roll against the
                                        # seal's (or crystal's) AC
        "hinder_disadvantage": False,   # (Joseph) ...and that attack roll is at disadvantage
        "hinder_contest": True,         # False: it latches on as soon as it reaches them, no contest
        "guard_seal": False,            # (2026-12-05) a climbing poppet heads for the seal its double is going for and
                                        # clings to it: their smash there needs an attack roll while it's there         # False: it latches on as soon as it reaches them, no contest
        "seal_temp_hp": None,           # (Joseph) each seal has this many temporary HP against a character whose own
                                        # poppet is alive; used up, they're gone (a seal's own pool, never refilled)
        "respawn_every": 2,             # ...every this many rounds after the first (keep it even: odd lair rounds)
        "respawn": False,               # (Joseph) on later odd lair rounds (the fire takes the even ones) a new poppet
                                        # steps off the golem for each living character whose poppet is destroyed
        "lesson": False,                # (Joseph) the party fights its poppets until someone whose burning poppet is gone
                                        # gets burned; then the climber's "poppet" strategy becomes after_lesson and the
                                        # ground stops attacking their own poppets
        "after_lesson": "ignore",       # the climber's poppet strategy once they've learned (ignore / shove / ...)
        "opportunity_attacks": False,   # a poppet beside its climbing double claws them as they climb away (its reaction)
        "climb_zones": 1,               # zones a poppet climbs a turn after its double
        "climb_bonus": 1,               # their climb checks (ghoul Str +1)
        "climb_checks": True,           # False: wicker poppets scramble up the wicker golem with no checks
        "catch_fire": "at_golem",       # who catches the golem's fire: "at_golem" (climbing it, or waiting at its
                                        # feet for a climbing double), "all" (any poppet), or "none"
        "dm_lights_first": True,        # the first time the golem burns, the DM lights a poppet if none caught
        "proxy_fire": "1d4",            # what a burning poppet takes instead of its double's fire ("full": the same)
        "dm_lights": "climber",         # whose poppet the DM lights first: a "climber"'s, or a "ground" character's
        "fight_poppets": True,          # ground characters attack the poppet attacking them
    }

    def __init__(self, fight, settings=None):
        super().__init__(fight, settings)
        self.poppets = {}               # double's name -> Poppet
        self.out = False
        self.lit_by_dm = False
        self.seal_temp = {}             # seal -> temporary HP left (seal_temp_hp)
        self.learned = False            # the party has seen what killing a poppet does (lesson)
        self.group = PoppetGroup(self, roll(fight.rng, "1d20") + self.s["initiative"])

    def actors(self):
        return [self.group]

    def wicker_caged(self):
        w = self.wicker()
        return getattr(w, "caged", {}) if w else {}

    def wicker(self):
        return next((m for m in self.fight.mutations if hasattr(m, "burning")), None)

    def golem_burning(self):
        w = self.wicker()
        return bool(w and w.burning())

    # ---------- coming out ----------
    def lair_action(self):
        f = self.fight
        if self.out and self.s["respawn"] and f.round > self.s["spawn_round"] and f.round % 2 == 1 \
                and (f.round - self.s["spawn_round"]) % self.s["respawn_every"] == 0:
            gone = [p for p in f.pcs if not p.dead and p not in self.wicker_caged()
                    and not (p.name in self.poppets and self.poppets[p.name].alive)]
            for p in gone:
                self.poppets[p.name] = Poppet(p, self.s)
            if gone:
                f.log(f"Lair: new wicker poppets step off the golem ({', '.join(p.name for p in gone)})")
            return bool(gone)
        if self.out or f.round != self.s["spawn_round"]:
            return False
        self.out = True
        for p in f.pcs:
            if not p.dead:
                pop = Poppet(p, self.s)
                self.poppets[p.name] = pop
                key = f"poppet:{p.name}"
                f.st[key + "_ac"] = pop.ac
                f.melee_targets.add(key)
        f.log("Lair: wicker poppets of each character step off the golem")
        return True

    # ---------- the poppets' turn ----------
    def reachable(self, pop, pc):
        w = self.wicker()
        if w and pc in getattr(w, "caged", {}):
            return False                                    # shut in the golem's chest
        return pc.up and (pc.zone == pop.zone if pc.zone is not None else pop.zone is None)

    def take_turn(self):
        f = self.fight
        if not self.out:
            return
        for pop in self.poppets.values():
            if not pop.alive:
                continue
            d = pop.double
            pop.at_feet = False
            if pop.holding and (not d.restrained or not d.up or d.dead):
                pop.holding = False                         # they broke free (or dropped)
                d.poppet_hold = False
            if pop.holding:
                self.own_burn(pop)                          # held down against a burning poppet
            if d.up and d.zone is not None:                 # double is climbing
                if self.s["climb"]:
                    to = self.fight.goal(d)[0] if self.s["guard_seal"] else d.zone
                    for _ in range(self.s["climb_zones"]):
                        if pop.zone == to:
                            break
                        self.climb_toward(pop, d, to)
                elif pop.zone is None and self.s["waits_at_feet"]:
                    pop.at_feet = True                      # waits at the golem's feet
            elif pop.zone is not None and (d.zone is None or not d.up):
                pop.zone = None                             # climbs down after them
            if pop.hindering and (pop.zone != d.zone or not d.up or d.zone is None):
                pop.hindering = False                       # they got away from it
            if self.s["hinder_smash"] and not pop.hindering and d.up and d.zone is not None and pop.zone == d.zone:
                self.hinder(pop, d)
                continue
            if self.s["grapple"] and not pop.holding and d.up and d.zone is not None and pop.zone == d.zone:
                if self.s["claw_grapples"]:
                    if self.claw(pop, d) and d.up and d.zone is not None:
                        self.drag(pop, d)                   # the claws hook in and pull them off
                else:
                    self.grapple(pop, d)                    # drag them off the golem
                continue
            target = d if self.reachable(pop, d) else None
            if target is None and self.s["unreachable_double"] == "other":
                others = [p for p in f.pcs if p is not d and self.reachable(pop, p)]
                if others:
                    target = f.rng.choice(others)
            if pop.grabbing and (d.zone is not None or not d.up):
                pop.grabbing = False                        # they climbed away (or dropped)
            if target is d and self.s["ground_grab"] and d.zone is None and not pop.grabbing:
                self.grab(pop, d)
            elif target is not None:
                self.claw(pop, target)
        self.ignite()

    def grab(self, pop, d):
        # grab its double on the ground: its grapple against their Athletics or Acrobatics. While it hangs on,
        # its claws have advantage and their attacks disadvantage (they fight on rather than spend turns breaking free)
        f = self.fight
        mine = roll(f.rng, "1d20") + self.s["grapple_bonus"]
        if f.check(d, max(d.d["athletics"], d.d["acrobatics"]), mine, f"resist {pop.name}'s grab") < 0:
            pop.grabbing = True
            f.log(f"  {pop.name} grabs hold of {d.name}")

    def grabbed(self, pc):
        pop = self.poppets.get(pc.name)
        return bool(pop and pop.alive and pop.grabbing and pc.zone is None)

    def attack_disadvantage(self, pc):
        return self.grabbed(pc)

    def own_burn(self, pop):
        # its own fire gets through: the poppet's shield doesn't cover the poppet itself
        if not (self.s["own_fire"] and pop.burning and pop.alive):
            return
        f, d = self.fight, pop.double
        w = self.wicker()
        dmg = roll(f.rng, w.s["climber_fire"] if w else "1d4")
        if "fire" in d.d.get("resist", []):
            dmg //= 2
        f.hurt(d, dmg, f"its own burning poppet")

    def knockoff_adv(self, pc):
        # a poppet clinging to its climbing double: disadvantage on their swat save
        pop = self.poppets.get(pc.name)
        return -1 if (self.s["cling_swat_disadvantage"] and pop and pop.alive and pc.zone is not None
                      and pop.zone == pc.zone) else 0

    def leaves_zone(self, pc, zone):
        pop = self.poppets.get(pc.name)
        f = self.fight
        if (self.s["opportunity_attacks"] and pop and pop.alive and zone is not None and pop.zone == zone
                and pop.reaction != f.round):
            pop.reaction = f.round
            f.log(f"  {pop.name} claws at {pc.name} as they climb away (opportunity attack)")
            self.claw(pop, pc)

    def climber_action(self, pc):
        # the climber turns on their own poppet beside them (strategy "poppet"); held by a hindering poppet
        # (grappled: speed 0), they spend the action breaking free if they need to climb on
        how = self.s["after_lesson"] if self.learned else pc.s.get("poppet", "ignore")
        pop = self.poppets.get(pc.name)
        if not (pop and pop.alive and pc.zone is not None and pop.zone == pc.zone):
            return False
        if how.endswith("_first") and getattr(pc, "poppet_fought", False):
            how = "ignore"
        if how == "ignore":
            return self.break_free(pc, pop)
        if how.endswith("_first"):
            pc.poppet_fought = True
        f = self.fight
        if how.startswith("strike"):
            f.log(f"  {pc.name} turns on their own poppet")
            f.hit_target(pc, f"poppet:{pc.name}")
            return True
        theirs = max(pc.d["athletics"], pc.d["str_mod"])
        if f.check(pc, theirs, roll(f.rng, "1d20") + self.s["grapple_bonus"], f"shove {pop.name} off the golem") >= 0:
            h = HEIGHT[ZONES[pop.zone]]
            dmg = roll(f.rng, f"{h // 10}d6")
            pop.hp -= dmg
            pop.zone = None
            f.log(f"  {pc.name} throws {pop.name} off the golem ({dmg}; {max(0, pop.hp)} left)")
            if not pop.alive:
                f.log(f"  {pop.name} is smashed on the cavern floor")
        return True

    def let_go(self, pop):
        # a destroyed poppet releases the double it was holding down
        if pop.holding:
            pop.holding = False
            pop.double.poppet_hold = pop.double.restrained = False

    def grapple(self, pop, d):
        f = self.fight
        rolls = [roll(f.rng, "1d20") for _ in range(2 if self.s["grapple_adv_climbing"] else 1)]
        mine = max(rolls) + self.s["grapple_bonus"]
        self.own_burn(pop)
        if d.zone is None or not d.up:                     # the burn dropped them off the golem already
            return
        theirs = max(d.d["athletics"], d.d["acrobatics"])
        margin = f.check(d, theirs, mine, f"resist {pop.name}'s grapple")
        if margin >= 0:
            return
        self.drag(pop, d)

    def hinder(self, pop, d):
        # grapple its climbing double where they are, to get in the way of their smashes
        f = self.fight
        rolls = [roll(f.rng, "1d20") for _ in range(2 if self.s["grapple_adv_climbing"] else 1)]
        mine = max(rolls) + self.s["grapple_bonus"]
        if not self.s["hinder_contest"] or \
                f.check(d, max(d.d["athletics"], d.d["acrobatics"]), mine, f"resist {pop.name}'s grapple") < 0:
            pop.hindering = True
            f.log(f"  {pop.name} wraps itself around {d.name}, in the way of the stake")

    def break_free(self, pc, pop):
        # a hindered climber whose next target is elsewhere: Athletics or Acrobatics against its grapple (action)
        f = self.fight
        if not pop.hindering or f.goal(pc)[0] == pc.zone:
            return False
        mine = roll(f.rng, "1d20") + self.s["grapple_bonus"]
        if f.check(pc, max(pc.d["athletics"], pc.d["acrobatics"]), mine, f"break free of {pop.name}") >= 0:
            pop.hindering = False
            f.log(f"  {pc.name} tears free of {pop.name}")
        return True

    def before_smash(self, pc, target):
        # a hindering poppet: the smash needs an attack roll -> True if it missed (the action is spent)
        f, pop = self.fight, self.poppets.get(pc.name)
        guarding = self.s["guard_seal"] and target != "crystal"
        if not (pop and pop.alive and (pop.hindering or guarding) and pop.zone == pc.zone):
            return False
        ac = f.st.get(f"{target}_ac", f.st["seal_ac"])
        adv = -1 if self.s["hinder_disadvantage"] else 0
        hit, crit, nat = attack(f.rng, pc.d["melee"]["hit"], ac, adv)
        f.log(f"  {pc.name} tries to get the stake past {pop.name}: {nat}+{pc.d['melee']['hit']} vs AC {ac} -> {'hit' if hit else 'miss'}")
        return not hit

    def drag(self, pop, d):
        f = self.fight
        f.log(f"  {pop.name} drags {d.name} off the golem")
        pop.zone = None
        f.fall(d, f"dragged off by {pop.name}", catch=False)
        if self.s["drag_spikes"] and not d.dead:
            f.hurt(d, roll(f.rng, self.s["drag_spikes"]), f"landing on {pop.name}'s wicker spikes")
        if d.up and not d.dead:
            d.restrained, d.restrain_dc, d.prone, d.poppet_hold = True, 10 + self.s["grapple_bonus"], True, True
            pop.holding = True
            f.log(f"  {pop.name} holds {d.name} down")

    def climb_toward(self, pop, d, to=None):
        f = self.fight
        to = d.zone if to is None else to
        if pop.zone == to:
            return
        dest = route(pop.zone, to)[0]
        if not self.s["climb_checks"]:                     # wicker on wicker: it just climbs
            pop.zone = dest
            f.log(f"  {pop.name} scrambles up the wicker after {d.name} to {ZONES[dest] if dest is not None else 'the ground'}")
            return
        total, margin = test(f.rng, self.s["climb_bonus"], f.st["climb_dc"])
        if margin >= 0:
            pop.zone = dest
            f.log(f"  {pop.name} climbs after {d.name} to {ZONES[dest] if dest is not None else 'the ground'}")
        elif margin <= -5 and pop.zone is not None:
            h = HEIGHT[ZONES[pop.zone]]
            dmg = roll(f.rng, f"{h // 10}d6")
            pop.hp -= dmg
            pop.zone = None
            f.log(f"  {pop.name} falls off the golem ({dmg})")

    def claw(self, pop, target):
        f = self.fight
        w = self.s[self.s["attack"]]
        adv = 1 if (target.paralyzed or target.restrained or target.prone
                    or (target is pop.double and self.grabbed(target))) else 0
        hit, crit, nat = attack(f.rng, w["hit"], f.ac(target), adv)
        crit = crit or (hit and target.paralyzed)           # within 5 ft of a paralyzed target
        f.log(f"  {pop.name} attacks {target.name}: {nat}+{w['hit']} vs AC {target.d['ac']} -> {'CRIT' if crit else 'hit' if hit else 'miss'}")
        if not hit:
            return False
        f.hurt(target, damage(f.rng, w["dice"], w["bonus"], crit), pop.name)
        if target is pop.double:
            self.own_burn(pop)
        effect = self.s["touch_effect"]
        if (effect and self.s["attack"] == "claws" and target is pop.double and target.up
                and not getattr(target, effect)
                and not (effect == "paralyzed" and self.s["elves_immune"] and target.d.get("elf"))
                and not (effect == "frightened" and f.fear_immune(target))):
            save = self.s["touch_save"]
            if f.save(target, [save], self.s["paralysis_dc"], f"{save.title()} save vs its touch ({effect})",
                      self.countercharm(effect, target)) < 0:
                setattr(target, effect, True)
                f.log(f"  {target.name} is {effect} by their own poppet")
                if effect == "paralyzed" and target.zone is not None:
                    f.fall(target, "paralyzed", catch=False)
        if (self.s["claw_grapples"] == "all" and target is pop.double and target.up and target.zone is None
                and not pop.holding):
            target.restrained, target.restrain_dc, target.poppet_hold = True, 10 + self.s["grapple_bonus"], True
            pop.holding = True
            f.log(f"  {pop.name} grabs hold of {target.name}")
        return True

    def turn_end(self, actor):
        if self.s["cling_burn"]:                            # burning poppets beside their climbing doubles
            for pop in self.poppets.values():
                d = pop.double
                if pop.alive and pop.burning and d.up and d.zone is not None and pop.zone == d.zone:
                    self.own_burn(pop)
        # an affected double repeats the save at the end of each of their turns
        effect = self.s["touch_effect"]
        if effect and getattr(actor, effect, False) and actor.up:
            save = self.s["touch_save"]
            if (effect == "frightened" and self.fight.fear_immune(actor)) or \
                    self.fight.save(actor, [save], self.s["paralysis_dc"], f"{save.title()} save to shake it off",
                                    self.countercharm(effect, actor)) >= 0:
                setattr(actor, effect, False)
                self.fight.log(f"  {actor.name} is no longer {effect}")

    def countercharm(self, effect, target):
        # a bard's Countercharm gives advantage on saves against being frightened (or charmed)
        return 1 if effect == "frightened" and self.fight.fear_adv(target) else 0

    # ---------- fire ----------
    def ignite(self):
        f = self.fight
        if not self.golem_burning() or self.s["catch_fire"] == "none":
            return
        for pop in self.poppets.values():
            near = pop.zone is not None or pop.at_feet
            if pop.alive and not pop.burning and (self.s["catch_fire"] == "all" or near):
                pop.burning = True
                f.log(f"  {pop.name} catches fire: {pop.double.name} is now immune to fire")
        if self.s["dm_lights_first"] and not self.lit_by_dm:
            self.lit_by_dm = True
            if not any(p.burning for p in self.poppets.values()):
                live = [p for p in self.poppets.values() if p.alive]
                if live:
                    want = (lambda p: p.double.zone is not None) if self.s["dm_lights"] == "climber" else \
                        (lambda p: p.double.zone is None)
                    pop = next((p for p in live if want(p)), live[0])
                    pop.burning = True
                    f.log(f"  (the DM sets {pop.name} alight so the party sees it)")

    def round_start(self):
        self.ignite()

    def absorb_fire(self, pc, amount=0):
        pop = self.poppets.get(pc.name)
        if self.s["lesson"] and not self.learned and pop and not pop.alive and pop.burning:
            self.learned = True
            self.fight.log(f"  {pc.name} burns now that their poppet is gone: the party stops trying to kill theirs")
        if pop and pop.alive and pop.burning:
            dmg = amount if self.s["proxy_fire"] == "full" else roll(self.fight.rng, self.s["proxy_fire"])
            pop.hp -= dmg
            self.fight.log(f"  {pop.name} burns instead of {pc.name} ({dmg}; {max(0, pop.hp)} left)")
            if not pop.alive:
                self.fight.log(f"  {pop.name} burns away")
                self.let_go(pop)
            return True
        return False

    # ---------- the party fighting back ----------
    def ground_target(self, pc):
        if not self.s["fight_poppets"] or pc.zone is not None or self.learned:
            return None
        mine = self.poppets.get(pc.name)
        if mine and mine.alive and mine.zone is None and not mine.at_feet:
            return f"poppet:{pc.name}"
        if self.s["help_shooter"]:                          # theirs is dealt with: help the stake's holder with theirs
            for p in self.fight.pcs:
                pop = self.poppets.get(p.name)
                if p is not pc and p.has_stake and p.zone is None and p.up and pop and pop.alive and pop.zone is None:
                    return f"poppet:{p.name}"
        return None

    def target_damage(self, pc, target, physical, magic):
        f = self.fight
        pop = self.poppets.get(pc.name)
        if self.s["seal_temp_hp"] and target in f.seals and pop and pop.alive:
            left = self.seal_temp.setdefault(target, self.s["seal_temp_hp"])
            soak = min(left, physical + magic)
            if soak:
                self.seal_temp[target] = left - soak
                cut = min(physical, soak)
                physical, magic = physical - cut, magic - (soak - cut)
                f.log(f"  {pc.name}'s poppet shields the {target} seal: {soak} to its temporary HP ({left - soak} left)")
        if target.startswith("poppet:"):
            pop = self.poppets.get(target[len("poppet:"):])
            if pop and pop.alive:
                pop.hp -= physical + magic
                self.fight.log(f"  {physical + magic} to {pop.name} ({max(0, pop.hp)} left)")
                if not pop.alive:
                    self.fight.log(f"  {pop.name} is torn apart")
                    self.let_go(pop)
        return physical, magic

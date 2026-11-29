"""Climbing the golem: falls, choosing the next seal, a climber's turn. Part of Fight (fight.py)."""
from .dice import roll, test, attack, damage
from .settings import *  # noqa: F401,F403
from .settings import route


class ClimbingMixin:
    def fall(self, pc, why, extra_d10=False, catch=True):
        # pc falls from their zone: DC 12 Dex save to catch a lower zone (CATCH), else 1d6 per 10 ft and prone
        z = ZONES[pc.zone]
        self.log(f"  {pc.name} falls from {z} ({why})")
        if pc.d["fly"]:
            pc.zone, pc.near, pc.covered = None, True, False      # Nokka flutters down: no damage (Q16)
            self.log(f"  {pc.name} flies down to the ground, no damage")
            return
        if catch and pc.up and CATCH[z] and self.save(pc, ["dex"], self.st["climb_dc"], "Dex save to catch a lower zone") >= 0:
            pc.zone = ZONES.index(CATCH[z][0])
            self.log(f"  {pc.name} catches hold at {pc.where}")
            return
        pc.zone, pc.near, pc.covered, pc.prone = None, True, False, True
        dice = f"{HEIGHT[z] // 10}d6" + ("+1d10" if extra_d10 else "")
        dmg = roll(self.rng, dice)
        if pc.has("slow_fall") and pc.up and pc.reaction_round != self.round:   # monk: reaction, 5 x level
            pc.reaction_round = self.round
            cut = 5 * pc.d.get("level", 2)
            self.log(f"  {pc.name} uses Slow Fall (-{cut})")
            dmg = max(0, dmg - cut)
        self.hurt(pc, dmg, f"fall from {z}, {dice}")

    def checkless(self, pc):
        # a monk's level-9 Unarmored Movement (a rule), or a per-character test switch
        return (pc.has("vertical_movement") and self.rules["vertical_movement_checkless"]) or pc.s["checkless_climb"]

    def climb_check(self, pc, what, adv=0):
        # -> margin of a climb check; 0 (a pass) for a checkless climber
        if self.checkless(pc):
            self.log(f"  {pc.name}: {what} (no check)")
            return 0
        return self.skill(pc, self.st["climb_dc"], what + (" (staggered: advantage)" if adv else ""), adv)

    def spotter_turn(self, pc):
        # a flyer hovers by the golem, finds seals hidden in the blood and marks them for the climbers
        # -> True if they spent the turn on it (else they fight as usual)
        hidden = [s for s in self.seals if self.seals[s] > 0 and self.seals_obscured and s not in self.marked]
        if not hidden or not pc.d["fly"] or pc.restrained:
            pc.hover = 0
            return False
        wanted = [self.goal(c)[1] for c in self.climbers()]
        target = next((s for s in wanted if s in hidden), None) or \
            min(hidden, key=lambda s: abs(HEIGHT[SEAL_ZONE[s]] - pc.hover))
        height = HEIGHT[SEAL_ZONE[target]]
        speed = pc.d["fly"]
        if abs(height - pc.hover) > speed:                 # not there yet: fly up (or down) toward it
            pc.hover += speed if height > pc.hover else -speed
            self.log(f"  {pc.name} flies toward the {target} seal ({pc.hover} ft up)")
            return True
        pc.hover = height
        self.marked.add(target)
        self.log(f"  {pc.name} flies to the {target} seal, finds it in the blood and marks it")
        return True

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
        climb, fly = int(climb * self.climb_factor), int(pc.d["fly"] * self.fly_factor)
        move = fly or climb                                 # fly speed, or climbing speed
        if pc.prone:
            pc.prone = False
            move //= 2
            self.log(f"  {pc.name} stands up")
        target_zone, target = self.goal(pc)
        needed = len(route(pc.zone, target_zone))
        base, action_used = move, False
        if self.rules["stake"] and not pc.has_stake and pc.zone is None and self.stake_on_ground:
            self.stake_on_ground -= 1                      # pick up the dropped stake (action)
            pc.has_stake = action_used = True
            self.log(f"  {pc.name} picks up the stake")
        if needed > move // 15 and pc.s["ki_dash"] and pc.ki and not action_used:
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
            margin = self.climb_check(pc, f"climb to {ZONES[dest] if dest is not None else 'the ground'}", adv)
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
                if self.climb_check(pc, "climb back to the Shoulders") >= 0:
                    pc.zone = ZONES.index("Shoulders")

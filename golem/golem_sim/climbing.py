"""Climbing the golem: falls, choosing the next seal, a climber's turn. Part of Fight (fight.py)."""

from .dice import roll
from .settings import CATCH, HEIGHT, SEAL_ZONE, ZONES, route
from .healing import heal_low


class ClimbingMixin:
    """Fight's climbing: falls, climb checks, choosing a climber's next seal, and a climber's
    turn."""
    stake_on_ground = 0  # Fight.__init__ (fight.py) sets the real value

    def fall(self, pc, why, extra_d10=False, catch=True):
        """Character pc falls from their zone: a flyer flies down unhurt, others may make a Dex save
        to catch a lower zone (CATCH), else take 1d6 per 10 ft and land prone."""
        zone = ZONES[pc.zone]
        self.log(f"  {pc.name} falls from {zone} ({why})")
        if pc.palm_held:  # out of the closed hand
            pc.palm_held = pc.restrained = False
        if pc.data["fly"]:
            if self.hook("blown", pc, "flying down"):
                return
            # Nokka flutters down: no damage (Q16)
            pc.zone, pc.near, pc.covered = None, True, False
            self.log(f"  {pc.name} flies down to the ground, no damage")
            return
        if (
            catch
            and pc.up
            and CATCH[zone]
            and self.save(pc, ["dex"], self.st["climb_dc"], "Dex save to catch a lower zone") >= 0
        ):
            pc.zone = ZONES.index(CATCH[zone][0])
            self.log(f"  {pc.name} catches hold at {pc.where}")
            return
        pc.zone, pc.near, pc.covered, pc.prone = None, True, False, True
        if pc.up and self.feather_fall(pc):
            pc.prone = False
            self.hook("blown", pc, "drifting down under Feather Fall")
            return
        dice = f"{HEIGHT[zone] // 10}d6" + ("+1d10" if extra_d10 else "")
        dmg = roll(self.rng, dice)
        for ft in pc.feats:  # e.g. Slow Fall
            cut = ft.fall_damage(dmg)
            if cut < dmg and self.hook("blown", pc, "slowing their fall"):
                return
            dmg = cut
        self.hurt(pc, dmg, f"fall from {zone}, {dice}")

    def climb_check(self, pc, what, adv=0, landing=False):
        """A climb check for pc -> its margin, or 0 (a pass) for a checkless climber; a Con save
        instead when rules.climb_save says so."""
        if self.checkless(pc, landing):
            self.log(f"  {pc.name}: {what} (no check)")
            return 0
        # the wicker's footing doesn't bother a flyer (Joseph)
        bonus = 0 if pc.data["fly"] else self.climb_dc_bonus
        bonus += sum(mutation.climb_dc_extra(pc) for mutation in self.mutations)
        # the Heart golem's energy body: holding on is a Con save (Joseph)
        if self.rules["climb_save"]:
            return self.save(pc, [self.rules["climb_save"]], self.st["climb_dc"] + bonus, what, adv)
        return self.skill(
            pc, self.st["climb_dc"] + bonus, what + (" (staggered: advantage)" if adv else ""), adv
        )

    def goal(self, pc):
        """A climber's next target -> (zone index, name): the nearest unbroken seal at or below
        them, else the nearest above; "highest_first" goes for the highest seal; then the
        crystal."""
        seals = [
            (ZONES.index(SEAL_ZONE[seal]), seal) for seal in self.seals if self.seals[seal] > 0
        ]
        if seals and all(self.hook("climber_skips", pc, seal) for _, seal in seals):
            # nothing left for this climber (Heart: no piece in hand)
            return pc.zone, "body"
        seals = [entry for entry in seals if not self.hook("climber_skips", pc, entry[1])]
        if not seals:
            return ZONES.index("Blade"), "crystal"
        if isinstance(pc.strategy["seal_order"], list):  # e.g. ["shoulder", "palm", "knee"]
            for name in pc.strategy["seal_order"]:
                if self.seals.get(name, 0) > 0:
                    return ZONES.index(SEAL_ZONE[name]), name
        if pc.strategy["seal_order"] == "highest_first":
            return max(seals, key=lambda entry: HEIGHT[ZONES[entry[0]]])
        here = 0 if pc.zone is None else HEIGHT[ZONES[pc.zone]]
        # nearest first (fewest zones to climb), going down before up (N)
        return min(
            seals,
            key=lambda entry: (len(route(pc.zone, entry[0])), HEIGHT[ZONES[entry[0]]] > here),
        )

    def climber_turn(self, pc, descend=False):
        """A climber's turn: climb zone by zone toward their goal (Dashing if needed; failing by 5
        or more falls), then drink a potion or attack the target. With descend, climb down to the
        ground (to save a downed friend) and heal if the action is still free."""
        climb = self.speed(pc) if self.rules["climb_full_speed"] else self.speed(pc) // 2
        fly = pc.data["fly"]
        move = fly or climb  # fly speed, or climbing speed
        if pc.prone:
            pc.prone = False
            move //= 2
            self.log(f"  {pc.name} stands up")
        target_zone, target = (None, None) if descend else self.goal(pc)
        needed = len(route(pc.zone, target_zone))
        base, action_used = move, False
        if self.rules["stake"] and not pc.has_stake and pc.zone is None and self.stake_on_ground:
            self.stake_on_ground -= 1  # pick up the dropped stake (action)
            pc.has_stake = action_used = True
            self.log(f"  {pc.name} picks up the stake")
        if not action_used:  # e.g. Step of the Wind
            for ft in pc.feats:
                move += ft.extra_move(needed, move, base)
        # can't reach the target anyway: Dash with the action
        if needed > move // 15:
            move += base
            action_used = True
            self.log(f"  {pc.name} Dashes (action)")
        zones = move // 15
        while zones and pc.zone != target_zone:
            zones -= 1
            dest = route(pc.zone, target_zone)[0]
            # onto the seal (or the crystal)
            landing = dest == target_zone and target is not None
            margin = self.climb_check(
                pc, f"climb to {ZONES[dest] if dest is not None else 'the ground'}", 0, landing
            )
            if margin >= 0 and dest is None:
                pc.zone, pc.near = None, True
                self.log(f"  {pc.name} climbs down to the ground")
                if descend and not action_used:
                    heal_low(self, pc)
                return None
            if margin >= 0:
                pc.zone = dest
                if pc.zone is None:
                    return None
            elif (
                margin <= -5
                and not (pc.data["fly"] and not self.rules["flyer_miss_falls"])
                and not self.first(pc, "no_climb_fall")
            ):
                if pc.zone is None:
                    pc.prone = True
                    self.log(f"  {pc.name} falls off while getting on, prone")
                else:
                    self.fall(pc, "failed climb by 5+")
                return None
            else:
                return None
        if pc.zone is not None and self.low(pc) and pc.potions and not action_used:
            return self.drink(pc)
        if pc.zone == target_zone and not action_used:
            self.hit_target(pc, target, climber=True)
            # hop: step back off the palm after smashing it, if there's movement left
            if (
                pc.strategy["palm"] == "hop"
                and pc.zone is not None
                and ZONES[pc.zone] == "Palm"
                and self.palm_up()
                and zones
                and pc.up
            ):
                if self.climb_check(pc, "climb back to the Shoulders") >= 0:
                    pc.zone = ZONES.index("Shoulders")
        return None

"""Climbing the golem: falls, choosing the next seal, a climber's turn. Part of Fight (fight.py)."""

import abc

import golem.golem_sim.dice
import golem.golem_sim.fight_base
import golem.golem_sim.pc
import golem.golem_sim.settings
import golem.golem_sim.healing


# abstract: one part of Fight, which the other parts complete
class ClimbingMixin(golem.golem_sim.fight_base.FightBase, metaclass=abc.ABCMeta):
    """Fight's climbing: falls, climb checks, choosing a climber's next seal, and a climber's
    turn."""

    def fall(
        self, pc: golem.golem_sim.pc.PC, why: str, extra_d10: bool = False, catch: bool = True
    ) -> None:
        """Character pc falls from their zone: a flyer flies down unhurt, others may make a Dex save
        to catch a lower zone (CATCH), else take 1d6 per 10 ft and land prone."""
        zone = pc.zone_name
        self.log(f"  {pc.name} falls from {zone} ({why})")
        pc.publish("fall", {"why": why})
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
            and golem.golem_sim.settings.CATCH[zone]
            and self.save(pc, ["dex"], self.st["climb_dc"], "Dex save to catch a lower zone") >= 0
        ):
            pc.zone = golem.golem_sim.settings.ZONES.index(golem.golem_sim.settings.CATCH[zone][0])
            self.log(f"  {pc.name} catches hold at {pc.where}")
            return
        pc.zone, pc.near, pc.covered, pc.prone = None, True, False, True
        if pc.up and self.feather_fall(pc):
            pc.prone = False
            self.hook("blown", pc, "drifting down under Feather Fall")
            return
        dice = f"{golem.golem_sim.settings.HEIGHT[zone] // 10}d6" + ("+1d10" if extra_d10 else "")
        dmg = golem.golem_sim.dice.roll(self.rng, dice)
        for ft in pc.feats:  # e.g. Slow Fall
            cut = ft.fall_damage(dmg)
            if cut < dmg and self.hook("blown", pc, "slowing their fall"):
                return
            dmg = cut
        self.hurt(pc, dmg, f"fall from {zone}, {dice}", "bludgeoning")

    def climb_check(
        self, pc: golem.golem_sim.pc.PC, what: str, adv: int = 0, landing: bool = False
    ) -> int:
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

    def goal(self, pc: golem.golem_sim.pc.PC) -> tuple[int | None, str]:
        """A climber's next target -> (zone index, name): the nearest unbroken seal at or below
        them, else the nearest above; "highest_first" goes for the highest seal; then the
        crystal."""
        seals = [
            (golem.golem_sim.settings.ZONES.index(golem.golem_sim.settings.SEAL_ZONE[seal]), seal)
            for seal in self.seals
            if self.seals[seal] > 0
        ]
        if seals and all(self.hook("climber_skips", pc, seal) for _, seal in seals):
            # nothing left for this climber (Heart: no piece in hand)
            return pc.zone, "body"
        seals = [entry for entry in seals if not self.hook("climber_skips", pc, entry[1])]
        if not seals:
            return golem.golem_sim.settings.ZONES.index("Blade"), "crystal"
        if isinstance(pc.strategy["seal_order"], list):  # e.g. ["shoulder", "palm", "knee"]
            for name in pc.strategy["seal_order"]:
                if self.seals.get(name, 0) > 0:
                    return (
                        golem.golem_sim.settings.ZONES.index(
                            golem.golem_sim.settings.SEAL_ZONE[name]
                        ),
                        name,
                    )
        if pc.strategy["seal_order"] == "highest_first":
            return max(
                seals,
                key=lambda entry: golem.golem_sim.settings.HEIGHT[
                    golem.golem_sim.settings.ZONES[entry[0]]
                ],
            )
        here = (
            0
            if pc.zone is None
            else golem.golem_sim.settings.HEIGHT[golem.golem_sim.settings.ZONES[pc.zone]]
        )
        # nearest first (fewest zones to climb), going down before up (N)
        return min(
            seals,
            key=lambda entry: (
                len(golem.golem_sim.settings.route(pc.zone, entry[0])),
                golem.golem_sim.settings.HEIGHT[golem.golem_sim.settings.ZONES[entry[0]]] > here,
            ),
        )

    def climber_turn(self, pc: golem.golem_sim.pc.PC, descend: bool = False) -> None:
        """A climber's turn: climb zone by zone toward their goal (Dashing if needed; failing by 5
        or more falls), then drink a potion or attack the target. With descend, climb down to the
        ground (to save a downed friend) and heal if the action is still free."""
        move = self.climbing_move(pc)
        target_zone, target = (None, None) if descend else self.goal(pc)
        needed = len(golem.golem_sim.settings.route(pc.zone, target_zone))
        base = move
        action_used = self.pick_up_stake(pc)
        if not action_used:  # e.g. Step of the Wind
            for ft in pc.feats:
                move += ft.extra_move(needed, move, base)
        # can't reach the target anyway: Dash with the action
        if needed > move // 15:
            move += base
            action_used = True
            self.log(f"  {pc.name} Dashes (action)")
        zones = self.climb_route(pc, move // 15, (target_zone, target), descend and not action_used)
        if zones is None:
            return None
        if pc.zone is not None and self.low(pc) and pc.potions and not action_used:
            return self.drink(pc)
        if pc.zone == target_zone and not action_used:
            # a descent (no target) never gets here: it stops short of the ground or returns there
            assert target is not None
            self.hit_target(pc, target, climber=True)
            self.hop_off_palm(pc, zones)
        return None

    def climbing_move(self, pc: golem.golem_sim.pc.PC) -> int:
        # pc's movement this turn, in feet: fly speed, or climbing speed; standing up costs half
        climb = self.speed(pc) if self.rules["climb_full_speed"] else self.speed(pc) // 2
        fly = pc.data["fly"]
        move = fly or climb  # fly speed, or climbing speed
        if pc.prone:
            pc.prone = False
            move //= 2
            self.log(f"  {pc.name} stands up")
        return move

    def pick_up_stake(self, pc: golem.golem_sim.pc.PC) -> bool:
        # a climber still on the ground picks up the dropped stake (action) -> True if they did
        if self.rules["stake"] and not pc.has_stake and pc.zone is None and self.stake_on_ground:
            self.stake_on_ground -= 1
            pc.has_stake = True
            self.log(f"  {pc.name} picks up the stake")
            return True
        return False

    def climb_route(
        self,
        pc: golem.golem_sim.pc.PC,
        zones: int,
        goal: tuple[int | None, str | None],
        heal_at_bottom: bool,
    ) -> int | None:
        """Climb pc up to zones zones toward goal, a (zone index, target name) pair -> the zones
        left, or None if the turn ends on the way (on the ground, or a failed climb check). With
        heal_at_bottom, heal someone on reaching the ground."""
        target_zone, target = goal
        while zones and pc.zone != target_zone:
            zones -= 1
            dest = golem.golem_sim.settings.route(pc.zone, target_zone)[0]
            # onto the seal (or the crystal)
            landing = dest == target_zone and target is not None
            where = golem.golem_sim.settings.ZONES[dest] if dest is not None else "the ground"
            margin = self.climb_check(
                pc,
                f"climb to {where}",
                0,
                landing,
            )
            if margin >= 0 and dest is None:
                pc.zone, pc.near = None, True
                self.log(f"  {pc.name} climbs down to the ground")
                if heal_at_bottom:
                    golem.golem_sim.healing.heal_low(self.as_fight(), pc)
                return None
            if margin < 0:
                self.missed_climb(pc, margin)
                return None
            pc.zone = dest
            if pc.zone is None:
                return None
        return zones

    def missed_climb(self, pc: golem.golem_sim.pc.PC, margin: int) -> None:
        """A failed climb check by margin: failing by 5 or more falls (a flyer only with
        rules.flyer_miss_falls; a feature may stop it), prone if they were getting on."""
        if (
            margin <= -5
            and not (pc.data["fly"] and not self.rules["flyer_miss_falls"])
            and not self.first(pc, "no_climb_fall")
        ):
            if pc.zone is None:
                pc.prone = True
                self.log(f"  {pc.name} falls off while getting on, prone")
            else:
                self.fall(pc, "failed climb by 5+")

    def hop_off_palm(self, pc: golem.golem_sim.pc.PC, zones: int) -> None:
        # hop: step back off the palm after smashing it, if there's movement left
        on_palm = (
            pc.strategy["palm"] == "hop"
            and pc.zone is not None
            and golem.golem_sim.settings.ZONES[pc.zone] == "Palm"
        )
        if on_palm and self.palm_up() and zones and pc.up:
            if self.climb_check(pc, "climb back to the Shoulders") >= 0:
                pc.zone = golem.golem_sim.settings.ZONES.index("Shoulders")

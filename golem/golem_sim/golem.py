"""The golem: its turn, targeting, legendary actions (swat, sweep) and the Quake. Part of Fight
(fight.py)."""

import abc

import golem.golem_sim.dice
import golem.golem_sim.fight_base
import golem.golem_sim.pc
import golem.golem_sim.settings


# abstract: one part of Fight, which the other parts complete
class GolemMixin(golem.golem_sim.fight_base.FightBase, metaclass=abc.ABCMeta):
    """Fight's golem: its turn, targeting, legendary actions (swat, sweep) and the lair's Quake."""

    def bane_d4(self) -> int:
        return golem.golem_sim.dice.roll(self.rng, "1d4") if self.bane else 0

    def swattable(self, climber: golem.golem_sim.pc.PC) -> bool:
        # climber -> can the free hand reach them? Not while they're working a shoulder or back seal
        if climber.on_hand:
            return False
        target_zone, target = self.goal(climber)
        return not (target in self.st["swat_cant_reach"] and climber.zone == target_zone)

    def carry_to_palm(self) -> None:
        # swat jumpers ride the back of the hand to the palm
        for climber in self.climbers():
            if climber.to_palm:
                climber.to_palm = False
                if climber.zone_name in ("Legs", "Torso", "Shoulders"):
                    climber.zone = golem.golem_sim.settings.ZONES.index("Palm")
                self.log(f"  the hand carries {climber.name} to the Palm")

    def golem_turn(self) -> None:
        """The golem's turn: reset its legendary pool, regrow damaged seals and crystal, shake off
        climbers, crush or throw anyone at the palm, then take its action unless stunned or
        staggered."""
        self.pool = self.st["legendary_pool"]
        stunned = self.golem_stunned is not None
        if stunned:
            # no legendary actions until the stun ends
            self.pool = 0
        else:
            self.hook("golem_turn_start")
        self.regenerate()
        blocking = self.sweep_block
        self.log(f"Golem turn (seals {self.seals}, crystal {max(0, self.crystal)}):")
        self.carry_to_palm()
        self.shake_off(stunned)
        for climber in ([] if stunned else self.climbers()):
            if (
                climber.zone_name == "Palm"
                and not climber.on_hand
                and (self.palm_up() or self.golem_settings["crush_after_palm"])
            ):
                self.squeeze_palm(climber)
        if self.end_check():
            return
        if stunned:
            self.log("  stunned: it loses its action")
        elif blocking and self.rules["stagger_loses_action"]:
            self.log("  staggered: it loses its action")
        else:
            self.golem_action()
        for pc in self.pcs:
            pc.window_dmg = pc.window_body = pc.window_out = 0
        if blocking:
            self.sweep_block = False

    def regenerate(self) -> None:
        """From rules.regen_from_round on: damaged seals regain rules.regen_per_round hit points
        each golem turn, and so does the crystal once every seal is broken."""
        if (
            self.rules["regen_from_round"]  # 0: never
            and self.round >= self.rules["regen_from_round"]
        ):
            # the crystal knits its unbroken parts back together
            amount = self.rules["regen_per_round"]
            for seal in self.seals:
                if 0 < self.seals[seal] < self.rules["seal_hp"]:
                    self.seals[seal] = min(self.rules["seal_hp"], self.seals[seal] + amount)
            if self.crystal < self.rules["crystal_hp"] and all(
                hp <= 0 for hp in self.seals.values()
            ):
                self.crystal = min(self.rules["crystal_hp"], self.crystal + amount)
            self.log(f"  the crystal pulses: damaged seals and crystal regain {amount} HP")

    def shake_off(self, stunned: bool) -> None:
        """The golem's shake-off: each climber saves or falls (from the blade, with an extra
        1d10), unless it's stunned (with rules.stun_stops_shake_off), it's not a shake-off round,
        or it was staggered."""
        if stunned and self.rules["stun_stops_shake_off"]:
            self.log("  STUNNED: no shake-off, no throw, no action")
        elif self.round % self.rules["shake_off_every"]:
            self.log("  no shake-off this round")
        elif self.skip_shake:
            self.skip_shake = False
            self.log("  staggered: no shake-off this turn")
        else:
            for climber in self.climbers():
                bonus = max(climber.data["saves"]["str"], climber.data["saves"]["dex"])
                adv = self.inspired_roll(climber, "climb")
                if (
                    self.check(
                        climber, bonus, self.st["shake_dc"] or self.st["dc"], "shake-off save", adv
                    )
                    < 0
                ):
                    self.fall(
                        climber,
                        "shake-off",
                        extra_d10=climber.zone_name == "Blade",
                    )

    def squeeze_palm(self, climber: golem.golem_sim.pc.PC) -> None:
        """The hand closes on climber at the palm: with palm_grabs it crushes and holds them, to
        be thrown next turn; otherwise (or once held) it crushes them if set to, lets go and
        throws them down."""
        # Tepest on: crushed and held, thrown next turn
        if self.st["palm_grabs"] and not climber.palm_held:
            if self.st["palm_crush"]:
                self.hurt(
                    climber,
                    golem.golem_sim.dice.roll(self.rng, self.st["palm_crush"]),
                    "palm crush",
                )
            if climber.up and climber.zone is not None:
                climber.restrained, climber.restrain_dc, climber.palm_held = (
                    True, self.st["dc"], True
                )
                self.log(
                    f"  the hand closes on {climber.name}: restrained, to be thrown next"
                    " turn"
                )
            return
        if self.st["palm_crush"] and not self.st["palm_grabs"]:
            self.hurt(
                climber, golem.golem_sim.dice.roll(self.rng, self.st["palm_crush"]), "palm crush"
            )
        climber.palm_held = climber.restrained = False
        # then it throws them down
        if climber.up and climber.zone is not None and self.st["palm_throw"]:
            dmg = golem.golem_sim.dice.roll(self.rng, self.st["palm_throw"])
            dc = self.st["palm_throw_dc"] or self.st["dc"]
            ok = self.save(climber, ["dex"], dc, "Dex save vs the throw") >= 0
            climber.zone, climber.near, climber.covered, climber.prone = (
                None, True, False, not ok
            )
            self.log(
                f"  the golem throws {climber.name} down"
                + (", landing on their feet" if ok else ", prone")
            )
            self.hurt(climber, self.dex_half(climber, dmg, ok), "thrown from the palm")

    def golem_action(self) -> None:
        """The golem's action: pick a target not under cover (by its targeting rules) and swing the
        broadsword at them, or fire a Crystal Bolt when they're out of reach."""
        up = [pc for pc in self.pcs if pc.up]
        if not up:
            return
        up = [pc for pc in up if not pc.covered]
        if not up:
            self.log("  nobody it can reach")
            return
        # K: most seal/crystal damage (this turn, then whole fight), else most body damage, else the
        # best hitter concentrating casters, then anyone who has cast a spell
        caster_first = self.golem_settings["target"] == "casters"
        # stuck or prone: its sword has advantage on them
        helpless_first = self.golem_settings["target"] == "helpless"

        def reachable_now(pc: golem.golem_sim.pc.PC) -> bool:
            return pc.zone is None and (pc.near or self.golem_settings["moves"])
        top = max(
            up,
            key=lambda pc: (
                (
                    (bool(pc.conc), pc.casts > 0)
                    if caster_first
                    else (
                        ((pc.restrained or pc.prone) and reachable_now(pc), 0)
                        if helpless_first
                        else (0, 0)
                    )
                ),
                pc.window_dmg,
                pc.total_dmg,
                pc.window_body,
                pc.total_body,
                self.threat(pc),
                self.rng.random(),
            ),
        )
        # Joseph (Mordent): flyers always in reach, fallback by output
        new = self.rules["sword_hunts"]

        def reach(pc: golem.golem_sim.pc.PC) -> bool:
            return (new and pc.airborne) or (
                pc.zone is None and (pc.near or self.golem_settings["moves"])
            )
        bolt = self.st["bolt"] is not None and not (
            self.st["bolt_after_seals"]
            and any(
                # later stages: only once the crystal is uncovered
                hp > 0 for hp in self.seals.values()
            )
        )
        if not reach(top) and not bolt:  # no bolt now: swing at whoever it can reach
            reachable = [pc for pc in up if reach(pc)]
            if not reachable:
                self.log("  nobody in sword reach, and no bolt")
                return
            # Joseph: whoever did the most damage plus healing since its last turn
            top = max(
                reachable,
                key=(
                    (
                        lambda pc: (
                            pc.window_out,
                            pc.total_dmg + pc.total_body,
                            self.threat(pc),
                            self.rng.random(),
                        )
                    )
                    if new
                    else (
                        lambda pc: (
                            pc.window_dmg,
                            pc.total_dmg,
                            pc.window_body,
                            pc.total_body,
                            self.threat(pc),
                            self.rng.random(),
                        )
                    )
                ),
            )
        if reach(top):
            if not top.near and self.golem_settings["moves"]:
                self.booming("knee")  # it walks to reach them
                self.booming("body")
            weapon = self.st["broadsword"]
            # both hands on the hilt once the palm seal is gone
            if self.st["broadsword_two_handed"] and not self.palm_up():
                weapon = {**weapon, "dice": self.st["broadsword_two_handed"]}
            for _ in range(self.st["broadsword_attacks"]):
                if not top.up:
                    break
                self.booming("crystal")  # the sword swings
                adv = 1 if top.prone or top.restrained or top.paralyzed else 0
                hit, crit = self.golem_attack(top, weapon, adv, "Broadsword")
                if hit:
                    self.hurt(
                        top,
                        golem.golem_sim.dice.damage(
                            self.rng, weapon["dice"], weapon["bonus"], crit
                        ),
                        "broadsword",
                        weapon["type"],
                    )
                    self.hook("sword_hit", top, crit, False)
                self.blade_swing()
        else:
            weapon = self.st["bolt"]
            hit, crit = self.golem_attack(top, weapon, 1 if top.restrained else 0, "Crystal Bolt")
            if hit:
                self.hurt(
                    top,
                    golem.golem_sim.dice.damage(self.rng, weapon["dice"], weapon["bonus"], crit),
                    "crystal bolt",
                    weapon["type"],
                )

    def blade_swing(self) -> None:
        """A climber on the blade is swung with every sword attack (Joseph: at disadvantage, nothing
        to hold)"""
        for climber in self.climbers():
            if (
                climber.zone_name == "Blade"
                and self.save(
                    climber, ["str", "dex"], self.st["dc"], "hold on to the swinging blade", -1
                )
                < 0
            ):
                self.fall(climber, "thrown from the blade", extra_d10=True)

    def legendary(self) -> None:
        """Called after each creature's turn; spends the legendary pool by the golem's tactics on a
        Sweep, or a swat at a climber or the stake holder."""
        if self.pool == 0 or self.over or self.golem_stunned or self.hook("legendary"):
            return None
        climbers = self.climbers()
        ground_up = [pc for pc in self.ground() if pc.up and not pc.covered]
        palm_gone = not self.palm_up() and self.golem_settings["sweep_every_turn_after_palm"]
        group = next((band for band in self.groups() if not band[0].covered), [])
        # someone conscious with two or more conscious others with them
        bunched = sum(pc.up for pc in group) >= 3
        # the cone takes in the biggest group, maybe others too
        if len(group) >= 2:
            self.cone = group + [
                pc
                for pc in self.ground()
                if pc not in group
                and not pc.covered
                and not pc.airborne
                and self.rng.random() < self.golem_settings["spread_cone_chance"]
            ]
        else:
            self.cone = [
                pc
                for pc in self.ground()
                if not pc.covered
                and not pc.airborne
                and self.rng.random() < self.golem_settings["spread_cone_chance"]
            ]
        caught = sum(pc.up for pc in self.cone)
        many = (
            self.golem_settings["sweep_if_catches_more_than"]  # 0: off
            and caught > self.golem_settings["sweep_if_catches_more_than"]
        )
        quiet = climbers and self.golem_settings["no_sweep_while_climbing"] and not palm_gone
        # Joseph: with nobody climbing it goes after the stake holder instead (swat prone, else
        # Crystal Bolt)
        holder = None if climbers else next((pc for pc in ground_up if pc.has_stake), None)
        # Joseph: a group of three always draws it
        want_sweep = caught and (
            (bunched and self.golem_settings["sweep_if_bunched"])
            or (
                not quiet
                and not holder
                and (
                    not climbers
                    or palm_gone
                    or many
                    or (
                        self.golem_settings["sweep_if_palm"]
                        and any(
                            climber.zone_name == "Palm"
                            for climber in climbers
                        )
                    )
                )
            )
        )
        if want_sweep and self.pool >= 2:  # Sweep costs 2 (Joseph)
            if not self.sweep_block:
                return self.sweep()
            if not self.blocked_logged:
                self.blocked_logged = True
                self.result["sweeps_blocked"] += 1
                self.log("  (golem wants to Sweep but is staggered)")
        can_swat = self.palm_up() or self.golem_settings["swat_after_palm"]
        focus = next(
            (pc for pc in (mutation.swat_focus() for mutation in self.mutations) if pc), None
        )
        if focus and can_swat:
            return self.swat_holder(focus, can_swat, "channeling")
        if holder:
            return self.swat_holder(holder, can_swat)
        reachable = [climber for climber in climbers if self.swattable(climber)]
        if reachable and can_swat and self.swats < self.golem_settings["max_swats_per_round"]:
            self.swat(reachable)
        return None

    def sweep(self) -> None:
        """Legendary Sweep (costs 2): every character in the cone makes a Dex save for half the
        sword's damage; a downed one takes a hit."""
        self.pool -= 2
        self.booming("crystal")
        self.result["sweeps"] += 1
        caught = self.cone
        dice = self.st["sweep_dice"] if self.palm_up() else self.st["sweep_dice_two_handed"]
        self.log(f"  LEGENDARY: Sweep ({dice}) catches {', '.join(pc.name for pc in caught)}")
        for pc in caught:
            if not pc.up:
                self.hurt(pc, 1, "sweep")
                continue
            dmg = golem.golem_sim.dice.roll(self.rng, dice)
            saved = self.save(pc, ["dex"], self.st["dc"], "Dex save vs Sweep") >= 0
            dmg = self.dex_half(pc, dmg, saved)
            self.hurt(pc, dmg, "sweep")
            self.hook("sword_hit", pc, False, saved)
        self.blade_swing()
        self.end_check()

    def swat(self, climbers: list[golem.golem_sim.pc.PC]) -> None:
        """Legendary swat (costs 1) at the climber who did the most damage this window: on a hit
        they save or are knocked off, and beating the save by 5 may let them jump onto the hand."""
        self.pool -= 1
        # the hand moves; this may break the palm seal
        self.booming("palm")
        self.swats += 1
        self.result["swats"] += 1
        climbers = [climber for climber in self.climbers() if self.swattable(climber)]
        if not climbers or self.end_check():
            return
        climber = max(climbers, key=lambda pc: (pc.window_dmg, pc.zone))
        weapon = self.st["swat"]
        hit, crit = self.golem_attack(
            climber,
            weapon,
            1 if climber.restrained else 0,
            f"LEGENDARY: Swat ({climber.zone_name})",
        )
        if not hit:
            return
        if self.golem_settings["swat_damage"]:
            self.hurt(
                climber,
                golem.golem_sim.dice.damage(self.rng, weapon["dice"], weapon["bonus"], crit),
                "swat",
                "bludgeoning",  # the swat's settings give no type: it's the golem's hand
            )
        if not climber.up:
            return
        adv = self.inspired_roll(climber, "climb") + sum(
            mutation.knockoff_adv(climber) for mutation in self.mutations
        )
        margin = self.save(
            climber, ["str", "dex"], self.st["swat_dc"] or self.st["dc"], "save vs knock-off", adv
        )
        if margin < 0:
            self.fall(climber, "swatted off")
            if climber.zone is None:
                # e.g. the wicker golem picks them up for its cage
                self.hook("after_swat", climber)
        elif (
            margin >= 5
            and climber.strategy["swat_jump"]
            and climber.zone_name in ("Legs", "Torso", "Shoulders")
            and self.palm_up()
        ):
            # beat the save by 5: jump onto the back of the hand, no check (Joseph). It puts them at
            # the palm seal, and the golem won't throw them before their next turn.
            climber.zone, climber.on_hand = golem.golem_sim.settings.ZONES.index("Palm"), True
            self.log(f"  {climber.name} jumps onto the back of the hand, at the palm seal")

    def swat_holder(
        self, holder: golem.golem_sim.pc.PC, can_swat: bool, who: str = "stake holder"
    ) -> None:
        """With nobody climbing, swat the stake holder prone; if they're already prone, Crystal Bolt
        them (costs 2)."""
        if can_swat and not holder.prone:
            self.pool -= 1
            self.booming("palm")
            self.result["swats"] += 1
            if self.end_check():
                return
            weapon = self.st["swat"]
            hit, crit = self.golem_attack(
                holder, weapon, 1 if holder.restrained else 0, f"LEGENDARY: Swat ({who})"
            )
            if hit:
                if self.golem_settings["swat_damage"]:
                    self.hurt(
                        holder,
                        golem.golem_sim.dice.damage(
                            self.rng, weapon["dice"], weapon["bonus"], crit
                        ),
                        "swat",
                        "bludgeoning",
                    )
                if holder.up:
                    holder.prone = True
                    self.log(f"  {holder.name} is knocked prone")
        elif self.pool >= 2:  # Crystal Bolt costs 2 (Joseph)
            self.pool -= 2
            self.booming("crystal")
            self.result["holder_bolts"] = self.result.get("holder_bolts", 0) + 1
            weapon = self.st["bolt"] or self.st["swat"]
            # ranged attacks at a prone target: disadvantage
            adv = (1 if holder.restrained else 0) - (1 if holder.prone else 0)
            hit, crit = self.golem_attack(
                holder, weapon, adv, "LEGENDARY: Crystal Bolt (stake holder)"
            )
            if hit:
                self.hurt(
                    holder,
                    golem.golem_sim.dice.damage(self.rng, weapon["dice"], weapon["bonus"], crit),
                    "crystal bolt",
                    weapon.get("type", "bludgeoning"),  # the swat, when it has no Crystal Bolt
                )
        else:
            return
        self.end_check()

    def quake(self) -> None:
        """The lair's Quake: everyone standing makes a Dex save; a climber who fails slips back a
        zone, anyone else is knocked prone."""
        self.log("Lair: QUAKE")
        for pc in self.pcs:
            if not pc.up:
                continue
            if self.save(pc, ["dex"], self.st["dc"], "Dex save vs Quake") < 0:
                if pc.zone is not None:
                    parent = golem.golem_sim.settings.PARENT[
                        golem.golem_sim.settings.ZONES[pc.zone]
                    ]
                    pc.zone = (
                        None if parent is None else golem.golem_sim.settings.ZONES.index(parent)
                    )
                    self.log(f"  {pc.name} slips back to {pc.where}")
                else:
                    pc.prone = True
                    self.log(f"  {pc.name} is knocked prone")

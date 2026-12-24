"""The golem: its turn, targeting, legendary actions (swat, sweep) and the Quake. Part of Fight
(fight.py)."""

from .dice import roll, damage
from .settings import PARENT, ZONES


class GolemMixin:
    """Fight's golem: its turn, targeting, legendary actions (swat, sweep) and the lair's Quake."""
    swats = 0  # Fight.__init__ (fight.py) sets the real value

    def bane_d4(self):
        return roll(self.rng, "1d4") if self.bane else 0

    def swattable(self, c):
        # climber -> can the free hand reach them? Not while they're working a shoulder or back seal
        if c.on_hand:
            return False
        target_zone, target = self.goal(c)
        return not (target in self.st["swat_cant_reach"] and c.zone == target_zone)

    def carry_to_palm(self):
        # swat jumpers ride the back of the hand to the palm
        for c in self.climbers():
            if c.to_palm:
                c.to_palm = False
                if ZONES[c.zone] in ("Legs", "Torso", "Shoulders"):
                    c.zone = ZONES.index("Palm")
                self.log(f"  the hand carries {c.name} to the Palm")

    def golem_turn(self):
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
        if (
            self.rules["regen_from_round"] is not None
            and self.round >= self.rules["regen_from_round"]
        ):
            # the crystal knits its unbroken parts back together
            n = self.rules["regen_per_round"]
            for seal in self.seals:
                if 0 < self.seals[seal] < self.rules["seal_hp"]:
                    self.seals[seal] = min(self.rules["seal_hp"], self.seals[seal] + n)
            if self.crystal < self.rules["crystal_hp"] and all(v <= 0 for v in self.seals.values()):
                self.crystal = min(self.rules["crystal_hp"], self.crystal + n)
            self.log(f"  the crystal pulses: damaged seals and crystal regain {n} HP")
        blocking = self.sweep_block
        self.log(f"Golem turn (seals {self.seals}, crystal {max(0, self.crystal)}):")
        self.carry_to_palm()
        if stunned and self.rules["stun_stops_shake_off"]:
            self.log("  STUNNED: no shake-off, no throw, no action")
        elif self.round % self.rules["shake_off_every"]:
            self.log("  no shake-off this round")
        elif self.skip_shake:
            self.skip_shake = False
            self.log("  staggered: no shake-off this turn")
        else:
            for c in self.climbers():
                bonus = max(c.d["saves"]["str"], c.d["saves"]["dex"])
                adv = self.inspired_roll(c, "climb")
                if (
                    self.check(
                        c, bonus, self.st["shake_dc"] or self.st["dc"], "shake-off save", adv
                    )
                    < 0
                ):
                    self.fall(c, "shake-off", extra_d10=ZONES[c.zone] == "Blade")
        for c in ([] if stunned else self.climbers()):
            if (
                ZONES[c.zone] == "Palm"
                and not c.on_hand
                and (self.palm_up() or self.g["crush_after_palm"])
            ):
                # Tepest on: crushed and held, thrown next turn
                if self.st["palm_grabs"] and not c.palm_held:
                    if self.st["palm_crush"]:
                        self.hurt(c, roll(self.rng, self.st["palm_crush"]), "palm crush")
                    if c.up and c.zone is not None:
                        c.restrained, c.restrain_dc, c.palm_held = True, self.st["dc"], True
                        self.log(
                            f"  the hand closes on {c.name}: restrained, to be thrown next turn"
                        )
                    continue
                if self.st["palm_crush"] and not self.st["palm_grabs"]:
                    self.hurt(c, roll(self.rng, self.st["palm_crush"]), "palm crush")
                c.palm_held = c.restrained = False
                # then it throws them down
                if c.up and c.zone is not None and self.st["palm_throw"]:
                    dmg = roll(self.rng, self.st["palm_throw"])
                    dc = self.st["palm_throw_dc"] or self.st["dc"]
                    ok = self.save(c, ["dex"], dc, "Dex save vs the throw") >= 0
                    c.zone, c.near, c.covered, c.prone = None, True, False, not ok
                    self.log(
                        f"  the golem throws {c.name} down"
                        + (", landing on their feet" if ok else ", prone")
                    )
                    self.hurt(c, self.dex_half(c, dmg, ok), "thrown from the palm")
        if self.end_check():
            return
        if stunned:
            self.log("  stunned: it loses its action")
        elif blocking and self.rules["stagger_loses_action"]:
            self.log("  staggered: it loses its action")
        else:
            self.golem_action()
        for p in self.pcs:
            p.window_dmg = p.window_body = p.window_out = 0
        if blocking:
            self.sweep_block = False

    def golem_action(self):
        """The golem's action: pick a target not under cover (by its targeting rules) and swing the
        broadsword at them, or fire a Crystal Bolt when they're out of reach."""
        up = [p for p in self.pcs if p.up]
        if not up:
            return
        up = [p for p in up if not p.covered]
        if not up:
            self.log("  nobody it can reach")
            return
        # K: most seal/crystal damage (this turn, then whole fight), else most body damage, else the
        # best hitter concentrating casters, then anyone who has cast a spell
        caster_first = self.g["target"] == "casters"
        # stuck or prone: its sword has advantage on them
        helpless_first = self.g["target"] == "helpless"

        def reachable_now(p):
            return p.zone is None and (p.near or self.g["moves"])
        top = max(
            up,
            key=lambda p: (
                (
                    (bool(p.conc), p.casts > 0)
                    if caster_first
                    else (
                        ((p.restrained or p.prone) and reachable_now(p), 0)
                        if helpless_first
                        else (0, 0)
                    )
                ),
                p.window_dmg,
                p.total_dmg,
                p.window_body,
                p.total_body,
                self.threat(p),
                self.rng.random(),
            ),
        )
        # Joseph (Mordent): flyers always in reach, fallback by output
        new = self.rules["sword_hunts"]

        def reach(p):
            return (new and p.airborne) or (p.zone is None and (p.near or self.g["moves"]))
        bolt = self.st["bolt"] is not None and not (
            self.st["bolt_after_seals"]
            and any(
                # later stages: only once the crystal is uncovered
                hp > 0 for hp in self.seals.values()
            )
        )
        if not reach(top) and not bolt:  # no bolt now: swing at whoever it can reach
            reachable = [p for p in up if reach(p)]
            if not reachable:
                self.log("  nobody in sword reach, and no bolt")
                return
            # Joseph: whoever did the most damage plus healing since its last turn
            top = max(
                reachable,
                key=(
                    (
                        lambda p: (
                            p.window_out,
                            p.total_dmg + p.total_body,
                            self.threat(p),
                            self.rng.random(),
                        )
                    )
                    if new
                    else (
                        lambda p: (
                            p.window_dmg,
                            p.total_dmg,
                            p.window_body,
                            p.total_body,
                            self.threat(p),
                            self.rng.random(),
                        )
                    )
                ),
            )
        if reach(top):
            if not top.near and self.g["moves"]:
                self.booming("knee")  # it walks to reach them
                self.booming("body")
            w = self.st["broadsword"]
            # both hands on the hilt once the palm seal is gone
            if self.st["broadsword_two_handed"] and not self.palm_up():
                w = {**w, "dice": self.st["broadsword_two_handed"]}
            for _ in range(self.st["broadsword_attacks"]):
                if not top.up:
                    break
                self.booming("crystal")  # the sword swings
                adv = 1 if top.prone or top.restrained or top.paralyzed else 0
                hit, crit = self.golem_attack(top, w, adv, "Broadsword")
                if hit:
                    self.hurt(top, damage(self.rng, w["dice"], w["bonus"], crit), "broadsword")
                    self.hook("sword_hit", top, crit, False)
                self.blade_swing()
        else:
            w = self.st["bolt"]
            hit, crit = self.golem_attack(top, w, 1 if top.restrained else 0, "Crystal Bolt")
            if hit:
                self.hurt(top, damage(self.rng, w["dice"], w["bonus"], crit), "crystal bolt")

    def blade_swing(self):
        # a climber on the blade is swung with every sword attack (Joseph: at disadvantage, nothing
        # to hold)
        for c in self.climbers():
            if (
                ZONES[c.zone] == "Blade"
                and self.save(c, ["str", "dex"], self.st["dc"], "hold on to the swinging blade", -1)
                < 0
            ):
                self.fall(c, "thrown from the blade", extra_d10=True)

    def legendary(self):
        """Called after each creature's turn; spends the legendary pool by the golem's tactics on a
        Sweep, or a swat at a climber or the stake holder."""
        if self.pool == 0 or self.over or self.golem_stunned or self.hook("legendary"):
            return None
        climbers = self.climbers()
        ground_up = [p for p in self.ground() if p.up and not p.covered]
        palm_gone = not self.palm_up() and self.g["sweep_every_turn_after_palm"]
        group = next((g for g in self.groups() if not g[0].covered), [])
        # someone conscious with two or more conscious others with them
        bunched = sum(p.up for p in group) >= 3
        # the cone takes in the biggest group, maybe others too
        if len(group) >= 2:
            self.cone = group + [
                p
                for p in self.ground()
                if p not in group
                and not p.covered
                and not p.airborne
                and self.rng.random() < self.g["spread_cone_chance"]
            ]
        else:
            self.cone = [
                p
                for p in self.ground()
                if not p.covered
                and not p.airborne
                and self.rng.random() < self.g["spread_cone_chance"]
            ]
        caught = sum(p.up for p in self.cone)
        many = (
            self.g["sweep_if_catches_more_than"] is not None
            and caught > self.g["sweep_if_catches_more_than"]
        )
        quiet = climbers and self.g["no_sweep_while_climbing"] and not palm_gone
        # Joseph: with nobody climbing it goes after the stake holder instead (swat prone, else
        # Crystal Bolt)
        holder = None if climbers else next((p for p in ground_up if p.has_stake), None)
        # Joseph: a group of three always draws it
        want_sweep = caught and (
            (bunched and self.g["sweep_if_bunched"])
            or (
                not quiet
                and not holder
                and (
                    not climbers
                    or palm_gone
                    or many
                    or (self.g["sweep_if_palm"] and any(ZONES[c.zone] == "Palm" for c in climbers))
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
        can_swat = self.palm_up() or self.g["swat_after_palm"]
        focus = next((p for p in (m.swat_focus() for m in self.mutations) if p), None)
        if focus and can_swat:
            return self.swat_holder(focus, can_swat, "channeling")
        if holder:
            return self.swat_holder(holder, can_swat)
        reachable = [c for c in climbers if self.swattable(c)]
        if reachable and can_swat and self.swats < self.g["max_swats_per_round"]:
            self.swat(reachable)
        return None

    def sweep(self):
        """Legendary Sweep (costs 2): every character in the cone makes a Dex save for half the
        sword's damage; a downed one takes a hit."""
        self.pool -= 2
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
            saved = self.save(p, ["dex"], self.st["dc"], "Dex save vs Sweep") >= 0
            dmg = self.dex_half(p, dmg, saved)
            self.hurt(p, dmg, "sweep")
            self.hook("sword_hit", p, False, saved)
        self.blade_swing()
        self.end_check()

    def swat(self, climbers):
        """Legendary swat (costs 1) at the climber who did the most damage this window: on a hit
        they save or are knocked off, and beating the save by 5 may let them jump onto the hand."""
        self.pool -= 1
        # the hand moves; this may break the palm seal
        self.booming("palm")
        self.swats += 1
        self.result["swats"] += 1
        climbers = [c for c in self.climbers() if self.swattable(c)]
        if not climbers or self.end_check():
            return
        c = max(climbers, key=lambda p: (p.window_dmg, p.zone))
        w = self.st["swat"]
        hit, crit = self.golem_attack(
            c, w, 1 if c.restrained else 0, f"LEGENDARY: Swat ({ZONES[c.zone]})"
        )
        if not hit:
            return
        if self.g["swat_damage"]:
            self.hurt(c, damage(self.rng, w["dice"], w["bonus"], crit), "swat")
        if not c.up:
            return
        adv = self.inspired_roll(c, "climb") + sum(m.knockoff_adv(c) for m in self.mutations)
        margin = self.save(
            c, ["str", "dex"], self.st["swat_dc"] or self.st["dc"], "save vs knock-off", adv
        )
        if margin < 0:
            self.fall(c, "swatted off")
            if c.zone is None:
                # e.g. the wicker golem picks them up for its cage
                self.hook("after_swat", c)
        elif (
            margin >= 5
            and c.s["swat_jump"]
            and ZONES[c.zone] in ("Legs", "Torso", "Shoulders")
            and self.palm_up()
        ):
            # beat the save by 5: jump onto the back of the hand, no check (Joseph). It puts them at
            # the palm seal, and the golem won't throw them before their next turn.
            c.zone, c.on_hand = ZONES.index("Palm"), True
            self.log(f"  {c.name} jumps onto the back of the hand, at the palm seal")

    def swat_holder(self, p, can_swat, who="stake holder"):
        """With nobody climbing, swat the stake holder prone; if they're already prone, Crystal Bolt
        them (costs 2)."""
        if can_swat and not p.prone:
            self.pool -= 1
            self.booming("palm")
            self.result["swats"] += 1
            if self.end_check():
                return
            w = self.st["swat"]
            hit, crit = self.golem_attack(
                p, w, 1 if p.restrained else 0, f"LEGENDARY: Swat ({who})"
            )
            if hit:
                if self.g["swat_damage"]:
                    self.hurt(p, damage(self.rng, w["dice"], w["bonus"], crit), "swat")
                if p.up:
                    p.prone = True
                    self.log(f"  {p.name} is knocked prone")
        elif self.pool >= 2:  # Crystal Bolt costs 2 (Joseph)
            self.pool -= 2
            self.booming("crystal")
            self.result["holder_bolts"] = self.result.get("holder_bolts", 0) + 1
            w = self.st["bolt"] or self.st["swat"]
            # ranged attacks at a prone target: disadvantage
            adv = (1 if p.restrained else 0) - (1 if p.prone else 0)
            hit, crit = self.golem_attack(p, w, adv, "LEGENDARY: Crystal Bolt (stake holder)")
            if hit:
                self.hurt(p, damage(self.rng, w["dice"], w["bonus"], crit), "crystal bolt")
        else:
            return
        self.end_check()

    def quake(self):
        """The lair's Quake: everyone standing makes a Dex save; a climber who fails slips back a
        zone, anyone else is knocked prone."""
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

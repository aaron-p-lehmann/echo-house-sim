"""The Heart smash mutation (The Golem: Heart (Barovia 2), Heart smash). Works on any stage that
lists "heart_mutation".

The seals are coverings with no hit points: a climber spends one turn ripping one off and another
putting a piece of the Heart of Sorrow into the hole. Each piece makes the golem deadlier: +1 to hit
at the second, fourth and sixth pieces; the third sets its sword alight (+1d6 fire), the sixth adds
another 1d6. Anyone on the blade takes the sword's fire on each of its turns.
Legendary action (2): the Heart zaps one character (DC 17 Con). A bound character takes half the
damage of the next hit on a seal, or all of a hit on the crystal; the bond then ends. One at a time.

Every open question in Open Questions (Heart smash) is a setting in DEFAULTS. Override them in a
stage or scenario: "mutation_settings": {"heart_mutation": {"zap_dc": 16, ...}}.
"""

import typing

import golem.golem_sim.pc
import golem.golem_sim.mutations.mutation
import golem.golem_sim.dice
import golem.golem_sim.settings
import lib.settings

if typing.TYPE_CHECKING:
    import golem.golem_sim.fight
    import golem.golem_sim.fight_base


def climber_back_on_floor(pc: golem.golem_sim.pc.PC) -> bool:
    return pc.strategy["role"] == "climb" and pc.zone is None and pc.up


# Accepted until Joseph's refactor (PR #14): the Heart smash's state
# pylint: disable-next=too-many-instance-attributes
class HeartMutation(golem.golem_sim.mutations.mutation.Mutation):
    """The Heart smash mutation; every setting is in DEFAULTS."""
    DEFAULTS = {
        # the coverings
        "coverings": True,  # seals are coverings worked in steps (no HP)
        "steps_per_covering": 2,  # rip it off, insert the piece: one climber action each
        # test: setting the piece can be a bonus action right after ripping it off
        "insert_bonus": False,
        # only a climber can work a covering; False (Joseph, test): from the ground too,
        "climber_only": True,
        # a hit with an attack rips a covering off or sends a piece up, one step a turn
        # Joseph: HP a covering has against ground fire (a climber still rips it off in a turn);
        "covering_hp": None,
        # once it's gone, a ground hit sends the piece up
        # share of ground damage to a covering the crystal soaks instead (the Heart of Sorrow)
        "crystal_absorbs": 0.5,
        "backlash_heals": 0.5,  # share of the backlash that heals the crystal
        # cap on covering steps the whole ground team makes a round (None = one each)
        "ground_steps_per_round": None,
        # dice per piece placed (Joseph, test: "1d8"): setting the nth piece deals n of them
        "backlash": None,
        # nth piece deals n of the dice; False: the same dice every piece (Joseph: 4d8)
        "backlash_grows": True,
        "backlash_save": None,  # Joseph (test): DC of a Con save for half the backlash
        # Joseph (test): pieces the climbers carry (and set from the ground after a fall,
        "climber_pieces": None,
        # by channeling); the ground team holds the rest
        # (None: anyone can set any piece)
        # False (Joseph, test): climbers only set pieces; the ground shoots coverings off
        "climber_rips": True,
        # Joseph (test): +climb DC for each piece the climber carries
        "dc_per_piece": 0,
        "backlash_to": "setter",  # "setter" or "party" (every conscious character)
        # Joseph (test): each piece placed adds this to its legendary actions a round
        "legendary_per_piece": 0,
        # Joseph: sending a piece up from the ground takes until the sender's next turn
        "ground_channel": False,
        # (backlash as it starts); knocked prone meanwhile, it falls back. The golem
        # swats channelers first
        # escalation per Heart piece placed
        "hit_bonus_at": [2, 4, 6],  # +1 to hit at each of these piece counts
        "fire_at": [[3, "1d6"], [6, "1d6"]],  # extra fire dice on the sword at these piece counts
        "fire_on_sweep": True,  # the burning sword's fire also rides on the sweep
        "fire_on_bolt": True,  # ...and on the Crystal Bolt, if this stage has one (Joseph)
        "burning_blade": True,  # climbers on the blade take the fire on each golem turn
        # the zap (legendary)
        "zap": True,
        "zap_cost": 2,
        "zaps_per_round": 1,
        "zap_dc": 17,  # Con save
        "zap_target": "lowest_hp",  # "lowest_hp", "random" or "stake_carrier"
        # damage of a covering hit, for the bond (coverings have no HP)
        "bond_seal_dice": "4d4",
        "bond_seal_share": 0.5,  # share a bound character takes from a seal hit
        "bond_crystal_share": 1.0,  # share from a crystal hit
    }

    def __init__(
        self, fight: "golem.golem_sim.fight.Fight", settings: lib.settings.JsonObject | None = None
    ) -> None:
        super().__init__(fight, settings)
        self.base: dict[str, lib.settings.JsonObject] = {
            key: dict(fight.st[key]) for key in ("broadsword", "bolt") if fight.st[key]
        }
        self.base_two: str | None = fight.st["broadsword_two_handed"]
        self.base_pool: int = fight.st["legendary_pool"]
        self.base_sweep: tuple[str, str] = (
            fight.st["sweep_dice"],
            fight.st["sweep_dice_two_handed"],
        )
        self.bound: golem.golem_sim.pc.PC | None = None
        self.ground_round: int | None = None
        self.ground_used = 0
        self.cover_hp: dict[str, int] = {}
        self.zaps = 0
        self.pieces_seen = 0
        # ground character -> the hole they're channeling a piece into
        self.channels: dict[golem.golem_sim.pc.PC, str] = {}
        count = sum(1 for hp in fight.seals.values() if hp > 0)
        # nobody climbs: all on the ground
        cp = (
            self.settings["climber_pieces"]
            if any(pc.strategy["role"] == "climb" for pc in fight.pcs)
            else 0
        )
        self.held: dict[str, int] | None = (
            None if cp is None else {"climb": min(cp, count), "ground": count - min(cp, count)}
        )
        if self.settings["coverings"]:
            fight.seal_steps = True
            fight.ground_steps = not self.settings["climber_only"]
            for seal in fight.seals:
                if fight.seals[seal] > 0:  # broken (carried over) seals stay broken
                    fight.seals[seal] = self.settings["steps_per_covering"]

    def pieces(self) -> int:
        return sum(1 for hp in self.fight.seals.values() if hp <= 0)

    def fire(self, placed: int) -> list[str]:
        return [dice for at, dice in self.settings["fire_at"] if placed >= at]

    def escalate(self) -> None:
        """Recompute the golem's to-hit, legendary pool and fire damage (sword, bolt, sweep) from
        the number of pieces placed."""
        fight, placed = self.fight, self.pieces()
        bonus = sum(1 for at in self.settings["hit_bonus_at"] if placed >= at)
        fight.st["legendary_pool"] = (
            self.base_pool + int(placed * self.settings["legendary_per_piece"])
        )
        fire = self.fire(placed)
        for key in self.base:
            fight.st[key]["hit"] = self.base[key]["hit"] + bonus
        fight.st["broadsword"]["dice"] = "+".join([self.base["broadsword"]["dice"]] + fire)
        if self.base_two:
            fight.st["broadsword_two_handed"] = "+".join([self.base_two] + fire)
        if self.settings["fire_on_bolt"] and "bolt" in self.base:
            fight.st["bolt"]["dice"] = "+".join([self.base["bolt"]["dice"]] + fire)
        if self.settings["fire_on_sweep"]:
            fight.st["sweep_dice"] = "+".join([self.base_sweep[0]] + fire)
            fight.st["sweep_dice_two_handed"] = "+".join([self.base_sweep[1]] + fire)
        if placed != self.pieces_seen:
            self.pieces_seen = placed
            fight.log(
                f"  the Heart grows stronger: {placed} piece(s) in place, +{bonus} to hit"
                + (f", sword alight ({'+'.join(fire)} fire)" if fire else "")
            )

    def round_start(self) -> None:
        self.zaps = 0
        self.escalate()

    def golem_turn_start(self) -> None:
        fight = self.fight
        self.escalate()
        fight.pool = fight.st["legendary_pool"]
        fire = self.fire(self.pieces())
        if self.settings["burning_blade"] and fire:
            for climber in fight.climbers():
                if climber.zone_name == "Blade":
                    fight.hurt(
                        climber,
                        golem.golem_sim.dice.roll(fight.rng, "+".join(fire)),
                        "the burning blade",
                    )

    def target_damage(
        self, pc: golem.golem_sim.pc.PC, target: str, physical: int, magic: int
    ) -> tuple[int, int]:
        fight = self.fight
        covering = self.settings["coverings"] and target not in ("crystal", "body")
        if covering and (
            (pc.zone is None and self.settings["climber_only"])
            or (physical <= 0 if pc.zone is not None else physical + magic <= 0)
        ):
            # a climber's own hands work a covering (not thunder); from
            # the ground, any hit sends the piece up
            return 0, 0
        self.bond_hurts(target, physical, magic)
        if not covering:
            return physical, magic
        if pc.zone is None and self.settings["covering_hp"] and fight.seals[target] > 1:
            return self.wear_covering(pc, target, physical + magic)
        return self.work_covering(pc, target)

    def bond_hurts(self, target: str, physical: int, magic: int) -> None:
        """A damaging hit on the crystal or a seal passes a share to the character bound by the
        Heart, and ends the bond."""
        fight = self.fight
        if self.bound is not None and not self.bound.dead and (physical + magic) > 0:
            if target == "crystal":
                share = int((physical + magic) * self.settings["bond_crystal_share"])
            elif target != "body":
                raw = (
                    golem.golem_sim.dice.roll(fight.rng, self.settings["bond_seal_dice"])
                    if self.settings["coverings"]
                    else physical + magic
                )
                share = int(raw * self.settings["bond_seal_share"])
            else:
                share = 0
            if share or target != "body":
                bound, self.bound = self.bound, None
                fight.log(f"  the Heart's bond hurts {bound.name}")
                fight.hurt(bound, share, "the Heart's bond")

    def wear_covering(self, pc: golem.golem_sim.pc.PC, target: str, dmg: int) -> tuple[int, int]:
        """Ground fire wears a covering's HP down -> (1, 0) once it's shot off, else (0, 0)."""
        fight = self.fight
        # ground fire wears the covering down; the crystal soaks part of it (Joseph)
        soak = int(dmg * self.settings["crystal_absorbs"])
        if soak:
            fight.crystal = max(1, fight.crystal - soak)
            fight.log(f"  the crystal soaks {soak} ({fight.crystal} left)")
        self.cover_hp[target] = (
            self.cover_hp.get(target, self.settings["covering_hp"]) - (dmg - soak)
        )
        if self.cover_hp[target] > 0:
            fight.log(f"  the {target} covering has {self.cover_hp[target]} HP left")
            return 0, 0
        fight.log(f"  {pc.name} shoots the covering off ({target})")
        return 1, 0

    def work_covering(self, pc: golem.golem_sim.pc.PC, target: str) -> tuple[int, int]:
        """A covering step: rip the covering off, or set a Heart piece in the open hole (from the
        ground, one step a turn, and maybe channeled up over a turn) -> the damage to the seal."""
        fight = self.fight
        if pc.zone is None and not self.take_ground_step(pc):
            return 0, 0
        if (
            fight.seals[target] > 1
            and self.settings["insert_bonus"]
            and not fight.bonus_used
            and pc.zone is not None
            and self.has_piece(pc)
        ):
            self.take_piece(pc)
            # rip it off, then set the piece as a bonus action
            fight.bonus_used = True
            fight.log(
                f"  {pc.name} rips off the covering and sets a Heart piece in the hole (bonus"
                f" action) ({target})"
            )
            self.backlash(pc)
            return fight.seals[target], 0
        setting = fight.seals[target] == 1
        channeled = self.channels.get(pc) == "done"
        if channeled:
            del self.channels[pc]
        if setting and not channeled:
            if not self.has_piece(pc):
                return 0, 0  # nothing to put in the hole
            self.take_piece(pc)
        if setting and pc.zone is None and self.settings["ground_channel"] and not channeled:
            self.channels[pc] = target
            fight.log(f"  {pc.name} starts channeling a Heart piece up into the {target} hole")
            self.backlash(pc)
            return 0, 0
        fight.log(
            f"  {pc.name}"
            f" {'sets a Heart piece in the hole' if setting else 'rips off the covering'}"
            f"{' from the ground' if pc.zone is None else ''}"
            f" ({target})"
        )
        if setting and not channeled:
            self.backlash(pc)
        return 1, 0

    def take_ground_step(self, pc: golem.golem_sim.pc.PC) -> bool:
        """Use up a character's covering step from the ground for this turn (and one of the
        round's ground steps, if they're capped) -> False if none is left."""
        fight = self.fight
        if pc.step_round == fight.round:
            return False  # one covering step a turn from the ground
        cap = self.settings["ground_steps_per_round"]
        if cap is not None:
            if self.ground_round != fight.round:
                self.ground_round, self.ground_used = fight.round, 0
            if self.ground_used >= cap:
                return False
            self.ground_used += 1
        pc.step_round = fight.round
        return True

    def has_piece(self, pc: golem.golem_sim.pc.PC) -> bool:
        return (
            self.held is None
            or self.held["climb" if pc.strategy["role"] == "climb" else "ground"] > 0
        )

    def take_piece(self, pc: golem.golem_sim.pc.PC) -> None:
        if self.held is not None:
            self.held["climb" if pc.strategy["role"] == "climb" else "ground"] -= 1

    def swat_focus(self) -> golem.golem_sim.pc.PC | None:
        # the golem swats a channeler prone before anyone else (Joseph)
        return next(
            (
                pc
                for pc, hole in self.channels.items()
                if hole != "done" and pc.up and not pc.prone
            ),
            None,
        )

    def climb_dc_extra(self, pc: golem.golem_sim.pc.PC) -> int:
        return (
            self.settings["dc_per_piece"] * self.held["climb"]
            if self.held and pc.strategy["role"] == "climb"
            else 0
        )

    def climber_skips(self, pc: golem.golem_sim.pc.PC, seal: str) -> bool:
        # a climber with no piece left leaves the open holes to the ground team, and anyone leaves a
        # hole someone is channeling into
        if self.fight.seals[seal] > 1:
            return not self.settings["climber_rips"]
        return not self.has_piece(pc) or seal in self.channels.values()

    def ground_target(self, pc: golem.golem_sim.pc.PC) -> str | None:
        # channeling: a hole someone is channeling into is taken; a channeler shoots other coverings
        # meanwhile. With no piece in hand, only coverings are worth shooting
        if not self.channels and self.has_piece(pc):
            return None
        fight = self.fight
        taken = [
            hole for other, hole in self.channels.items() if other is not pc and hole != "done"
        ]
        busy = pc in self.channels or not self.has_piece(pc)
        open_ = [
            seal
            for seal in fight.seals
            if fight.seals[seal] > 0 and seal not in taken and not (busy and fight.seals[seal] == 1)
        ]
        if not any(fight.seals[seal] > 0 for seal in fight.seals):
            return None
        return min(open_, key=lambda seal: fight.seals[seal]) if open_ else "body"

    def pc_turn_start(self, pc: golem.golem_sim.pc.PC) -> None:
        # a channeled piece lands at the start of the channeler's next turn, unless they were
        # knocked prone
        fight, target = self.fight, self.channels.get(pc)
        stock = self.held
        if stock and climber_back_on_floor(pc) and stock["climb"] and not stock["ground"]:
            # a climber back on the floor hands their pieces off (Joseph)
            stock["ground"], stock["climb"] = stock["climb"], 0
            fight.log(f"  {pc.name} hands {stock['ground']} Heart piece(s) to the ground team")
        if target is None:
            return
        held = pc.up and not pc.prone
        if not held or fight.seals.get(target, 0) != 1:
            target = (
                next(
                    (
                        seal
                        for seal in fight.seals
                        if fight.seals[seal] == 1 and seal not in self.channels.values()
                    ),
                    None,
                )
                if held
                else None
            )
        if target is None:
            del self.channels[pc]
            if self.held is not None:
                # it falls; its carrier picks it up
                self.held["climb" if pc.strategy["role"] == "climb" else "ground"] += 1
            fight.log(f"  {pc.name}'s Heart piece {'finds no hole' if held else 'falls back'}")
            return
        self.channels[pc] = "done"
        pc.step_round = None
        fight.damage_target(pc, target, 1)

    def backlash(self, pc: golem.golem_sim.pc.PC) -> None:
        """The Heart lashes out at the setter pc, or everyone, as a piece goes in (Joseph): n dice
        for the nth piece, with an optional Con save for half, and it may heal the crystal."""
        fight = self.fight
        if not self.settings["backlash"]:
            return
        piece_number = self.pieces() + 1
        dice = "+".join(
            [self.settings["backlash"]] * (piece_number if self.settings["backlash_grows"] else 1)
        )
        for victim in (
            [pc]
            if self.settings["backlash_to"] == "setter"
            else [victim for victim in fight.pcs if victim.up]
        ):
            dmg = golem.golem_sim.dice.roll(fight.rng, dice)
            if (
                self.settings["backlash_save"]
                and fight.save(
                    victim, ["con"], self.settings["backlash_save"], "Con save vs the backlash"
                )
                >= 0
            ):
                dmg //= 2
            fight.hurt(victim, dmg, f"the Heart's backlash ({piece_number} pieces)")
            heal = int(dmg * self.settings["backlash_heals"])
            if heal:
                fight.crystal = min(fight.rules["crystal_hp"], fight.crystal + heal)
                fight.log(f"  the backlash heals the crystal {heal} ({fight.crystal})")

    def legendary(self) -> bool:
        fight = self.fight
        if not (
            self.settings["zap"]
            and self.bound is None
            and fight.pool >= self.settings["zap_cost"]
            and self.zaps < self.settings["zaps_per_round"]
        ):
            return False
        up = [pc for pc in fight.pcs if pc.up]
        if not up:
            return False
        pick = self.settings["zap_target"]
        if pick == "stake_carrier" and any(pc.has_stake for pc in up):
            target = next(pc for pc in up if pc.has_stake)
        elif pick == "random":
            target = fight.rng.choice(up)
        else:
            target = min(up, key=lambda pc: pc.hp)
        fight.pool -= self.settings["zap_cost"]
        self.zaps += 1
        fight.log(f"  LEGENDARY: the Heart zaps {target.name}")
        if fight.save(target, ["con"], self.settings["zap_dc"], "Con save vs the Heart's zap") < 0:
            self.bound = target
            fight.log(f"  {target.name} is bound to the Heart")
        return True

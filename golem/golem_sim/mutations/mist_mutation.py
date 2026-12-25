"""Mordent's mist mutation (The Golem: Mist (Mordent), Mordent smash). Works on any stage that lists
"mist_mutation".

Ghostly: the golem resists physical damage to its seals, its crystal and toward a stagger, unless
belladonna keeps it corporeal.
Lair action: the wind, silver fog like the Apparatus's tornado, blows characters out of position.
Chains form the first time it blows; a character holding one keeps their place, and loose chains
swing into people.
Legendary action (2): it turns incorporeal and is tossed up to 60 ft. Climbers at a seal hold on
with an Acrobatics check (DC 16); anyone else falls. If it passes through stone, a climber holding
on chooses: be dragged through (6d6) or let go and fall. Belladonna doesn't stop the toss, but while
it keeps the golem corporeal, climbers aren't dislodged.

Every open question in Open Questions (Mordent) is a setting in DEFAULTS. Override them in a stage
or scenario: "mutation_settings": {"mist_mutation": {"belladonna": true, ...}}.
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


class MistMutation(golem.golem_sim.mutations.mutation.Mutation):
    """Mordent's mist mutation: ghostly, the wind and its chains, and the toss; every setting is in
    DEFAULTS."""
    DEFAULTS = {
        # ghostly
        "ghostly": True,  # resists physical damage to seals, crystal and stagger
        "belladonna": False,  # True: corporeal all fight, whoever has it (a quick switch)
        # where a belladonna carrier (strategy "belladonna") must be:
        "belladonna_where": "anywhere",
        # "climber" (on the golem), "open_or_climber" (not under the
        # ceiling), or "anywhere"
        # the wind (lair action)
        "wind": True,
        "wind_rounds": "even",  # "even", "odd" or "every" (the Quake keeps the other rounds)
        "wind_dc": None,  # Str save to keep your place (None = the golem's DC)
        "wind_moves_ground": True,  # a ground character who fails is blown out of position:
        # out of cover, or between in and out of sword reach
        "wind_hits_climbers": True,  # a climber who fails is blown off (falls)
        "wind_damage": None,  # dice for anyone who fails, e.g. "1d6" (None = no damage)
        # dice (Joseph): anyone drifting through the storm (flying, Feather Fall,
        "wind_blows_drifters": None,
        # Slow Fall) is blown across the cavern: this damage, prone, out of reach;
        # flyers can't hold the chains and save against the wind at disadvantage
        # dice: while belladonna keeps the golem solid, the storm's gusts turn solid too;
        "solid_gusts": None,
        # at each round's start every flyer in the air makes a Str save at disadvantage
        # or is slammed (this damage) and knocked prone (test, 2026-12-06)
        # the ghost-mist itself (Joseph 2026-12-06, tests)
        "cold": None,  # dice: at each round's start the mist chills every conscious character
        "cold_save": True,  # Con save (golem's DC) for half
        # the storm blows out from the crystal on the sword's tip (Joseph): the cold and
        "from_crystal": False,
        # the wind miss climbers until they're at the crystal itself ("cold": only the cold)
        # the seals and crystal are hidden in the mist: ground attacks at disadvantage,
        "obscure_seals": False,
        # a climber finds a seal with a Perception check (bonus action; on a failure
        # the action finds it); the wind swirls the mist and hides them again
        "obscure_crystal": True,  # the crystal hides in the mist too
        "damp_healing": None,  # fraction healing is cut to, e.g. 0.5 ("reverse turning")
        "damp_save": None,  # e.g. "wis": the healer saves (golem's DC) to heal in full
        # the chains
        "chains": True,  # appear the first time the wind blows, and stay
        # chains hang from the golem too (Joseph, test): climbers have advantage on
        "climber_chains": False,
        # the wind's save and on holding on through the toss
        "hold_chain_cost": "bonus",  # what holding one takes each turn: "bonus", "action" or "free"
        "holders_auto_save": True,  # holding a chain means the wind can't move you
        "loose_chain_attacks": 1,  # loose chains swinging into ground characters each wind
        "chain_attack": {"hit": 5, "dice": "1d8", "bonus": 0},
        # the incorporeal toss (legendary)
        "toss": True,
        "toss_cost": 2,
        "tosses_per_round": 1,
        "toss_when": "climbers",  # "climbers": only with a climber on it; "always"
        "stagger_blocks_toss": True,  # a staggered golem can't turn incorporeal (Joseph)
        "toss_hold_dc": 16,  # Acrobatics to hold on at a seal
        "toss_others_catch": False,  # climbers not at a seal get the usual catch save as they fall
        "stone_chance": 0.5,  # chance the toss passes through stone
        "stone_dice": "6d6",  # being dragged through it
        "stone_choice": "smart",  # "hold", "let_go", or "smart" (let go if the drag could drop you)
    }

    def __init__(
        self, fight: "golem.golem_sim.fight.Fight", settings: lib.settings.JsonObject | None = None
    ) -> None:
        super().__init__(fight, settings)
        self.chains_out = False
        self.tosses = 0

    def corporeal(self) -> bool:
        """Is the golem solid right now? True with no ghostly, or with belladonna where it
        counts."""
        if self.settings["belladonna"] or not self.settings["ghostly"]:
            return True
        where = self.settings["belladonna_where"]
        for pc in self.fight.pcs:
            if pc.dead or not pc.strategy["belladonna"]:
                continue
            on_golem = pc.zone is not None
            if where == "anywhere" or on_golem or (where == "open_or_climber" and not pc.covered):
                return True
        return False

    # ---------- ghostly ----------
    def target_damage(
        self, pc: golem.golem_sim.pc.PC, target: str, physical: int, magic: int
    ) -> tuple[int, int]:
        if self.corporeal() or physical <= 0:
            return physical, magic
        return physical // 2, magic  # resistance to physical damage

    # ---------- the wind and chains ----------
    def round_start(self) -> None:
        self.tosses = 0
        fight = self.fight
        if self.settings["solid_gusts"] and self.corporeal():
            for pc in [pc for pc in fight.pcs if pc.airborne]:
                if (
                    fight.save(
                        pc,
                        ["str"],
                        self.settings["wind_dc"] or fight.st["dc"],
                        "Str save vs a solid gust",
                        -1,
                    )
                    < 0
                ):
                    fight.hurt(
                        pc,
                        golem.golem_sim.dice.roll(fight.rng, self.settings["solid_gusts"]),
                        "a solid gust",
                    )
                    if pc.up:
                        pc.prone = True
                        fight.log(f"  {pc.name} is slammed out of the air, prone")

        if self.settings["cold"]:
            for pc in [pc for pc in fight.pcs if pc.up and not self.sheltered(pc)]:
                amount = golem.golem_sim.dice.roll(fight.rng, self.settings["cold"])
                if (
                    self.settings["cold_save"]
                    and fight.save(pc, ["con"], fight.st["dc"], "Con save vs the ghost-mist") >= 0
                ):
                    amount //= 2
                if "cold" in pc.data.get("resist", []):
                    amount //= 2
                fight.hurt(pc, amount, "the ghost-mist")

    # ---------- the ghost-mist ----------
    def sheltered(self, pc: golem.golem_sim.pc.PC) -> bool:
        return (
            self.settings["from_crystal"]
            and pc.zone is not None
            and golem.golem_sim.settings.ZONES[pc.zone] != "Blade"
        )

    def obscures(self, pc: golem.golem_sim.pc.PC, target: str) -> bool:
        return (
            self.settings["obscure_seals"]
            and target != "body"
            and pc.zone is None
            and (target != "crystal" or self.settings["obscure_crystal"])
        )

    def before_smash(self, pc: golem.golem_sim.pc.PC, target: str) -> bool:
        # a climber feels for the seal in the mist: Perception as a bonus action, else the action
        fight = self.fight
        if (
            self.settings["obscure_seals"] is not True
            or target not in fight.seals
            or target in pc.found
        ):
            return False
        pc.found.add(target)
        if not fight.bonus_used:
            fight.bonus_used = True
            bonus = pc.data.get("perception", pc.data["saves"]["wis"])
            if (
                fight.check(
                    pc, bonus, fight.st["dc"], f"Perception to find the {target} seal in the mist"
                )
                >= 0
            ):
                return False
        fight.log(f"  {pc.name} feels around in the mist for the {target} seal (action)")
        return True

    def heal_amount(
        self, healer: golem.golem_sim.pc.PC, pc: golem.golem_sim.pc.PC, amount: int
    ) -> int:
        fight = self.fight
        if not self.settings["damp_healing"]:
            return amount
        if (
            self.settings["damp_save"]
            and fight.save(
                healer,
                [self.settings["damp_save"]],
                fight.st["dc"],
                "save vs the golem's reverse turning",
            )
            >= 0
        ):
            return amount
        return max(1, int(amount * self.settings["damp_healing"]))

    def lair_action(self) -> bool:
        fight = self.fight
        rounds = self.settings["wind_rounds"]
        if not self.settings["wind"] or not (
            rounds == "every" or (rounds == "even") == (fight.round % 2 == 0)
        ):
            return False
        if self.settings["obscure_seals"]:
            for pc in fight.pcs:
                pc.found = set()  # the wind swirls the mist over the seals again
        fight.log(
            "Lair: the wind howls through the cavern"
            + (
                ""
                if self.chains_out or not self.settings["chains"]
                else "; chains form out of the mist"
            )
        )
        self.chains_out = self.chains_out or self.settings["chains"]
        dc = self.settings["wind_dc"] or fight.st["dc"]
        for pc in fight.pcs:
            if not pc.up or (self.sheltered(pc) and self.settings["from_crystal"] != "cold"):
                continue
            self.wind_hits(pc, dc)
        if self.chains_out:
            self.swing_loose_chains()
        return True

    def wind_hits(self, pc: golem.golem_sim.pc.PC, dc: int) -> None:
        """The wind catches one character: a chain holder may hold on, otherwise a Str save
        (advantage for chained climbers, disadvantage for drifters); on a failure drifters are
        blown away, and the rest take its damage and are blown off the golem or around the
        floor."""
        fight = self.fight
        drifter = self.settings["wind_blows_drifters"] and pc.airborne
        if pc.holding_chain and self.settings["holders_auto_save"] and not drifter:
            fight.log(f"  {pc.name} holds on to a chain")
            return
        adv = (
            -1
            if drifter
            else int(bool(self.settings["climber_chains"] and pc.zone is not None))
        )
        if fight.save(pc, ["str"], dc, "Str save vs the wind", adv) >= 0:
            return
        if drifter:
            self.blown(pc, "flying")
            return
        if self.settings["wind_damage"]:
            fight.hurt(
                pc, golem.golem_sim.dice.roll(fight.rng, self.settings["wind_damage"]), "the wind"
            )
        if pc.zone is not None and pc.up and self.settings["wind_hits_climbers"]:
            fight.fall(pc, "blown off by the wind")
        elif pc.zone is None and self.settings["wind_moves_ground"]:
            if pc.covered:
                pc.covered = False
                fight.log(f"  {pc.name} is blown out from under the ceiling")
            else:
                pc.near = not pc.near
                fight.log(
                    f"  {pc.name} is blown {'into' if pc.near else 'out of'} the sword's reach"
                )

    def swing_loose_chains(self) -> None:
        """The loose chains swing at random ground characters who aren't holding one."""
        fight = self.fight
        loose = [pc for pc in fight.ground() if pc.up and not pc.holding_chain]
        for _ in range(self.settings["loose_chain_attacks"]):
            if not loose:
                break
            target = fight.rng.choice(loose)
            chain = self.settings["chain_attack"]
            hit, crit, nat = golem.golem_sim.dice.attack(fight.rng, chain["hit"], fight.ac(target))
            fight.log(
                f"  a loose chain swings at {target.name}: {nat}+{chain['hit']} ->"
                f" {'hit' if hit else 'miss'}"
            )
            if hit:
                fight.hurt(
                    target,
                    golem.golem_sim.dice.damage(fight.rng, chain["dice"], chain["bonus"], crit),
                    "a loose chain",
                )

    def pc_turn_start(self, pc: golem.golem_sim.pc.PC) -> None:
        # ground characters grab a chain once they're out (their strategy "hold_chain", default yes)
        fight = self.fight
        pc.holding_chain = False
        if not (self.chains_out and pc.zone is None and pc.strategy.get("hold_chain", True)) or (
            self.settings["wind_blows_drifters"] and pc.airborne
        ):  # nothing to brace against in the air
            return
        cost = self.settings["hold_chain_cost"]
        if cost == "bonus" and not fight.bonus_used:
            fight.bonus_used = True
            pc.holding_chain = True
        elif cost == "free":
            pc.holding_chain = True
        elif cost == "action":
            pc.holding_chain = pc.strategy.get("hold_chain_with_action", False)

    # ---------- the incorporeal toss ----------
    def at_a_seal(self, climber: golem.golem_sim.pc.PC) -> bool:
        return (
            any(
                climber.zone_name == golem.golem_sim.settings.SEAL_ZONE[seal]
                for seal, hp in self.fight.seals.items()
                if hp > 0
            )
            or climber.zone_name == "Blade"
        )

    def legendary(self) -> bool:
        fight = self.fight
        climbers = fight.climbers()
        if not self.can_toss(climbers):
            return False
        fight.pool -= self.settings["toss_cost"]
        self.tosses += 1
        stone = fight.rng.random() < self.settings["stone_chance"]
        fight.log(
            "  LEGENDARY: the golem turns to mist and is tossed across the cavern"
            + (", through the stone wall" if stone else "")
        )
        if self.corporeal():
            return True
        for climber in climbers:
            self.toss_climber(climber, stone)
        return True

    def can_toss(self, climbers: list[golem.golem_sim.pc.PC]) -> bool:
        """Can (and should) the golem spend a legendary action on the incorporeal toss now?"""
        fight = self.fight
        if not (
            self.settings["toss"]
            and fight.pool >= self.settings["toss_cost"]
            and self.tosses < self.settings["tosses_per_round"]
        ):
            return False
        if self.settings["toss_when"] == "climbers" and not climbers:
            return False
        if self.settings["stagger_blocks_toss"] and fight.sweep_block:
            return False  # reeling from a stagger
        if self.corporeal() and self.settings["toss_when"] == "climbers":
            return False  # pointless: climbers aren't dislodged
        return True

    def toss_climber(self, climber: golem.golem_sim.pc.PC, stone: bool) -> None:
        """The toss for one climber: off a seal they drop (or fall, by setting); at a seal an
        Acrobatics check to hold on, then through the stone wall they hold on and take the damage
        or let go."""
        fight = self.fight
        if not self.at_a_seal(climber):
            if self.settings["toss_others_catch"]:
                fight.fall(climber, "the golem blew away beneath them")
            else:
                self.drop(climber)
            return
        if (
            fight.skill(
                climber,
                self.settings["toss_hold_dc"],
                "Acrobatics to hold on to the seal",
                int(bool(self.settings["climber_chains"])),
            )
            < 0
        ):
            self.drop(climber)
            return
        if stone:
            choice = self.settings["stone_choice"]
            if choice == "smart":
                worst = 6 * int(self.settings["stone_dice"].split("d")[0])
                choice = "let_go" if climber.hp <= worst * 0.6 else "hold"
            if choice == "hold":
                fight.hurt(
                    climber,
                    golem.golem_sim.dice.roll(fight.rng, self.settings["stone_dice"]),
                    "dragged through the stone",
                )
            else:
                fight.fall(climber, "let go before the stone")

    def blown(self, pc: golem.golem_sim.pc.PC, how: str) -> bool:
        if not self.settings["wind_blows_drifters"]:
            return False
        fight = self.fight
        pc.zone, pc.near, pc.covered, pc.prone = None, False, False, True
        fight.log(f"  the storm catches {pc.name} {how} and slams them across the cavern")
        fight.hurt(
            pc,
            golem.golem_sim.dice.roll(fight.rng, self.settings["wind_blows_drifters"]),
            "the storm",
        )
        return True

    def drop(self, climber: golem.golem_sim.pc.PC) -> None:
        # a climber left hanging in the air: falls with no catch (the body has moved away)
        self.fight.fall(climber, "the golem vanished from under them", catch=False)

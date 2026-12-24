"""Tepest's wicker mutation, without the poppets (The Golem: Wicker (Tepest), Tepest smash). Works
on any stage that lists "wicker_mutation". The poppets will be a separate piece.

Difficult terrain: climbers move at half speed (Joseph: climbing is normally full speed).
Burning (lair action): the golem is set on fire. While it burns, everyone climbing it takes 1d4 fire
after every turn in the initiative order, and its sword adds 2d6 fire.
The cage (legendary, 2): an attack roll to grab a character and put them in the cage in its chest.
They're restrained until they deal 20 damage to the cage (which doesn't count toward staggering) or
pass a DC 17 Strength check. While the golem burns, a caged character takes its fire damage.

Every open question in Open Questions (Tepest) is a setting in DEFAULTS. Override them in a stage or
scenario: "mutation_settings": {"wicker_mutation": {"cage_break_dc": 16, ...}}.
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


class WickerMutation(golem.golem_sim.mutations.mutation.Mutation):
    """Tepest's wicker mutation, without the poppets: difficult terrain, burning and the cage; every
    setting is in DEFAULTS."""
    DEFAULTS = {
        # difficult terrain
        # the wicker is hard to climb: climb checks are harder (Joseph)...
        "difficult_terrain": True,
        "terrain_dc": 2,  # ...by this much
        # burning
        "burn": True,
        # lair rounds it lights itself: "even", "odd" or "every" (Quake keeps the rest)
        "burn_rounds": "even",
        "burn_duration": 1,  # rounds it stays alight once lit
        "climber_fire": "1d4",  # fire on each climber...
        # ..."every_turn" in the initiative order, or "golem_turn" only
        "fire_tick": "every_turn",
        "sword_fire": "2d6",  # added to the sword (and sweep) while burning
        "fire_on_sweep": True,
        "fire_on_bolt": False,
        # escalation (2026-12-05): from this round the fire never goes out and spreads
        "spread_round": None,
        # to the wicker on the floor...
        # ...burning each character on the ground (not under the ceiling) at the end of
        "floor_fire": "1d6",
        # their own turn, so a long fight gets deadly instead of just long
        # the cage
        "cage": True,
        "cage_cost": 2,
        "cages_per_round": 1,
        "cage_capacity": 1,  # characters it can hold at once
        "cage_hit": None,  # grab attack bonus (None = the broadsword's)
        # who it can grab: "near" (on the ground in its reach; Joseph), "climber",
        "cage_targets": "near",
        # or "near_or_climber"
        # a climber swatted off onto the floor is picked up for the cage at once if it
        "swat_then_cage": True,
        # has the points (Joseph: a strategy it likes)
        # a prisoner smashes their way out as if the cage were a seal (Joseph)
        "prisoner_smashes": True,
        # damage to the cage that frees its prisoner (not toward stagger)
        "cage_hp": 20,
        "cage_ac": 15,
        "cage_break_dc": 17,  # Strength check from inside (their action)
        "cage_fire": True,  # a caged character burns while the golem does
        "free_caged": True,  # ground allies attack the cage to free a friend
        # a freed character is on the golem at the chest (Torso), climbing-wise (Joseph);
        "freed_to": "chest",
        # "drop": they fall from it (20 ft, no catch)
    }

    def __init__(
        self, fight: "golem.golem_sim.fight.Fight", settings: lib.settings.JsonObject | None = None
    ) -> None:
        super().__init__(fight, settings)
        if self.settings["difficult_terrain"]:
            fight.climb_dc_bonus = self.settings["terrain_dc"]
        self.base_sword: str = fight.st["broadsword"]["dice"]
        self.base_sweep: tuple[str, str] = (
            fight.st["sweep_dice"],
            fight.st["sweep_dice_two_handed"],
        )
        self.base_bolt: str | None = fight.st["bolt"]["dice"] if fight.st["bolt"] else None
        self.burning_until = 0  # last round it's alight
        self.caged: dict[golem.golem_sim.pc.PC, int] = {}  # PC -> damage the cage has taken
        # a climber it just swatted to the floor, to cage next
        self.pickup: golem.golem_sim.pc.PC | None = None
        self.cages = 0
        fight.st["cage_ac"] = self.settings["cage_ac"]

    def burning(self) -> bool:
        now = self.fight.round
        return now <= self.burning_until or (
            self.settings["spread_round"] is not None
            and now >= self.settings["spread_round"]
            and self.burning_until > 0
        )

    def spread(self) -> bool:
        return (
            self.settings["spread_round"] is not None
            and self.fight.round >= self.settings["spread_round"]
            and self.burning()
        )

    def set_fire(self, on: bool) -> None:
        # the bolt carries the fire in its dice; the sword's fire is dealt separately (sword_hit),
        # so a burning poppet can shield its double from it and fire resistance applies
        fight = self.fight
        if self.settings["fire_on_bolt"] and self.base_bolt:
            fight.st["bolt"]["dice"] = self.base_bolt + (
                ("+" + self.settings["sword_fire"]) if on else ""
            )

    def sword_hit(self, pc: golem.golem_sim.pc.PC, crit: bool, saved: bool) -> None:
        if not self.burning() or pc.dead:
            return
        fight = self.fight
        dice = self.settings["sword_fire"]
        if crit:
            dice = "+".join([dice, dice])
        dmg = golem.golem_sim.dice.roll(fight.rng, dice)
        if saved:
            if not self.settings["fire_on_sweep"]:
                return
            dmg //= 2
        fight.burn(pc, dmg, "the burning sword")

    # ---------- burning ----------
    def round_start(self) -> None:
        self.cages = 0
        self.set_fire(self.burning())

    def lair_action(self) -> bool:
        fight = self.fight
        rounds = self.settings["burn_rounds"]
        if self.spread():
            # already burning for good: the lair does something else
            return False
        if not self.settings["burn"] or not (
            rounds == "every" or (rounds == "even") == (fight.round % 2 == 0)
        ):
            return False
        self.burning_until = fight.round + self.settings["burn_duration"] - 1
        self.set_fire(True)
        fight.log("Lair: the wicker golem bursts into flame")
        return True

    def turn_end(self, actor: "golem.golem_sim.fight_base.Actor") -> None:
        fight = self.fight
        # broke out with a Strength check this turn
        if (
            isinstance(actor, golem.golem_sim.pc.PC)
            and actor in self.caged
            and not actor.restrained
        ):
            self.release(actor, "they break out of the cage")
        if not self.burning():
            return
        if (
            self.spread()
            and isinstance(actor, golem.golem_sim.pc.PC)
            and self.floor_fire_reaches(actor)
        ):
            fight.burn(actor, self.settings["floor_fire"], "the burning floor")
        if self.settings["fire_tick"] == "golem_turn" and actor != "golem":
            return
        for climber in fight.climbers():
            fight.burn(climber, self.settings["climber_fire"], "the burning wicker")
        if self.settings["cage_fire"]:
            for prisoner in list(self.caged):
                if not prisoner.dead:
                    fight.burn(prisoner, self.settings["climber_fire"], "burning in the cage")

    def floor_fire_reaches(self, pc: golem.golem_sim.pc.PC) -> bool:
        # a character on the floor, out in the open (not under cover, flying or caged)
        return (
            pc.zone is None
            and pc.up
            and not pc.covered
            and not pc.airborne
            and pc not in self.caged
        )

    # ---------- the cage ----------
    def grabbable(self, pc: golem.golem_sim.pc.PC) -> bool:
        if not pc.up or pc in self.caged or pc.covered:
            return False
        allowed: str = self.settings["cage_targets"]
        climber, near = (
            pc.zone is not None,
            pc.zone is None and (pc.near or self.fight.golem_settings["moves"]),
        )
        return (
            (allowed == "climber" and climber)
            or (allowed == "near" and near)
            or (allowed == "near_or_climber" and (climber or near))
        )

    def can_cage(self) -> bool:
        fight = self.fight
        cage: bool = self.settings["cage"]
        return (
            cage
            and fight.pool >= self.settings["cage_cost"]
            and self.cages < self.settings["cages_per_round"]
            and len(self.caged) < self.settings["cage_capacity"]
        )

    def after_swat(self, pc: golem.golem_sim.pc.PC) -> bool:
        # swat the climber down (1 point); at its next chance (2 points) it picks them up for the
        # cage (Joseph)
        if self.settings["swat_then_cage"]:
            self.pickup = pc
        return False

    def legendary(self) -> bool:
        fight = self.fight
        if not self.can_cage():
            return False
        pc = self.pickup
        self.pickup = None
        if pc is not None and pc.up and pc.zone is None and pc not in self.caged and not pc.covered:
            self.grab(pc)  # the climber it just swatted to the floor
            return True
        targets = [pc for pc in fight.pcs if self.grabbable(pc)]
        if not targets:
            return False
        target = max(
            targets, key=lambda pc: (pc.has_stake, pc.window_dmg, pc.total_dmg, fight.rng.random())
        )
        self.grab(target)
        return True

    def grab(self, target: golem.golem_sim.pc.PC) -> None:
        """Legendary cage: an attack roll to grab target and shut them in the wicker cage in its
        chest, restrained and out of reach of sword and sweep."""
        fight = self.fight
        fight.pool -= self.settings["cage_cost"]
        self.cages += 1
        bonus = (
            self.settings["cage_hit"]
            if self.settings["cage_hit"] is not None
            else fight.st["broadsword"]["hit"]
        )
        hit, _, nat = golem.golem_sim.dice.attack(
            fight.rng, bonus, fight.ac(target), 1 if (target.prone or target.restrained) else 0
        )
        fight.log(
            f"  LEGENDARY: the golem grabs for {target.name}: {nat}+{bonus}"
            f" vs AC {target.data['ac']} -> {'hit' if hit else 'miss'}"
        )
        if hit:
            self.caged[target] = 0
            target.zone, target.restrained, target.restrain_dc = (
                None,
                True,
                self.settings["cage_break_dc"],
            )
            # inside the chest: out of reach of sword and sweep
            target.covered = True
            target.cage_home = (target.near, target.strategy["area"] == "ceiling")
            fight.log(f"  {target.name} is shut in the wicker cage in its chest")

    def ground_target(self, pc: golem.golem_sim.pc.PC) -> str | None:
        if self.caged and self.settings["free_caged"] and pc not in self.caged:
            return "cage"
        return None

    def target_damage(
        self, pc: golem.golem_sim.pc.PC, target: str, physical: int, magic: int
    ) -> tuple[int, int]:
        if target == "cage" and self.caged:
            prisoner = next(iter(self.caged))
            self.caged[prisoner] += physical + magic
            self.fight.log(
                f"  {physical + magic} to the cage"
                f" ({self.caged[prisoner]}/{self.settings['cage_hp']})"
            )
            if self.caged[prisoner] >= self.settings["cage_hp"]:
                prisoner.restrained = False
                self.release(prisoner, "the cage breaks open")
        return physical, magic

    def prisoner_turn(self, pc: golem.golem_sim.pc.PC) -> bool:
        # a prisoner smashes at the cage as if it were a seal (Joseph), unless a Strength check is
        # the better bet
        fight = self.fight
        if pc not in self.caged or not self.settings["prisoner_smashes"]:
            return False
        if max(pc.data["athletics"], pc.data["str_mod"]) + 10.5 >= self.settings["cage_break_dc"]:
            return False  # strong enough: the engine's Strength check
        dmg = max(
            0, golem.golem_sim.dice.roll(fight.rng, fight.rules["smash_dice"]) + pc.data["str_mod"]
        )
        self.caged[pc] += dmg
        fight.log(
            f"  {pc.name} smashes the cage from inside: {dmg}"
            f" ({self.caged[pc]}/{self.settings['cage_hp']})"
        )
        if self.caged[pc] >= self.settings["cage_hp"]:
            pc.restrained = False
            self.release(pc, "they smash the cage open")
        return True

    def pc_turn_start(self, pc: golem.golem_sim.pc.PC) -> None:
        # a prisoner who broke free last turn (restrained cleared by the engine's Strength check)
        # gets out
        if pc in self.caged and not pc.restrained:
            self.release(pc, "they break out of the cage")

    def release(self, pc: golem.golem_sim.pc.PC, why: str) -> None:
        """Free pc from the cage (why is the reason, for the log): out on the golem's chest, or
        dropping out of it, depending on the freed_to setting."""
        fight = self.fight
        self.caged.pop(pc, None)
        near, covered = pc.cage_home
        pc.covered, pc.near = covered, near
        fight.log(f"  {pc.name} is free: {why}")
        if pc.up:
            pc.zone = golem.golem_sim.settings.ZONES.index("Torso")
            pc.near, pc.covered = True, False
            if self.settings["freed_to"] == "drop":
                fight.fall(pc, "dropping out of the cage", catch=False)
            else:
                fight.log(f"  {pc.name} is out on the golem's chest")

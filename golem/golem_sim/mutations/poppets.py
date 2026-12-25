"""Tepest's wicker poppets (The Golem: Tepest smash), as a separate mutation: "poppets". Usually
listed with "wicker_mutation", whose burning they catch.

First lair action: a wicker poppet of each character steps off the golem. After that they act
together on one initiative count of their own. Each fights like a ghoul with maximum hit points
(40); its claws frighten its own double (Joseph: fear instead of the ghoul's paralysis) and no one
else, and it prefers to attack its own double. Poppets can't climb (the doc), unless "climb" is on:
then a poppet climbs after a double who's on the golem. Fire: a poppet close enough to the burning
golem catches fire. While a character's poppet burns, that character is immune to fire: each time
they would take fire damage, the poppet takes 1d4 instead, so it burns until that destroys it. The
DM sets someone's poppet on fire early so the party sees it.

Every open question in Open Questions (Tepest) is a setting in DEFAULTS. Override them in a stage or
scenario: "mutation_settings": {"poppets": {"climb": true, ...}}.
"""

import collections.abc
import dataclasses
import typing

import golem.golem_sim.pc
import golem.golem_sim.mutations.mutation
import golem.golem_sim.dice
import golem.golem_sim.settings
import golem.golem_sim.mutations.wicker_mutation
import lib.settings

if typing.TYPE_CHECKING:
    import golem.golem_sim.fight
    import golem.golem_sim.fight_base


@dataclasses.dataclass(eq=False)
# Accepted until Joseph's refactor (PR #14): a record of one poppet
# pylint: disable-next=too-few-public-methods,too-many-instance-attributes
class Poppet:
    """One character's wicker poppet (their double): its hit points, AC, where it is, and whether it
    burns, grabs or hinders."""
    double: golem.golem_sim.pc.PC
    # the poppets' settings, for its hit points and AC
    settings: dataclasses.InitVar[lib.settings.JsonObject]
    name: str = dataclasses.field(init=False)
    hp: int = dataclasses.field(init=False)
    ac: int = dataclasses.field(init=False)
    zone: int | None = dataclasses.field(default=None, init=False)  # None = on the ground
    burning: bool = dataclasses.field(default=False, init=False)
    # right at the golem (close enough to catch its fire)
    at_feet: bool = dataclasses.field(default=False, init=False)
    # has hold of its double on the ground (ground_grab)
    grabbing: bool = dataclasses.field(default=False, init=False)
    # grappling its climbing double, in the way of their smashes
    hindering: bool = dataclasses.field(default=False, init=False)

    def __post_init__(self, settings: lib.settings.JsonObject) -> None:
        self.name = f"{self.double.name}'s poppet"
        self.hp, self.ac = settings["hp"], settings["ac"]

    @property
    def alive(self) -> bool:
        return self.hp > 0


@dataclasses.dataclass(eq=False)
# Accepted until Joseph's refactor (PR #14): a record of the poppets' shared turn
# pylint: disable-next=too-few-public-methods
class PoppetGroup:
    # the poppets' shared turn in the initiative order
    mutation: "Poppets"
    init: int
    name: str = dataclasses.field(default="poppets", init=False)

    def turn(self) -> None:
        self.mutation.take_turn()


def helps_stake_holder(
    pc: golem.golem_sim.pc.PC, ally: golem.golem_sim.pc.PC, pop: Poppet | None
) -> bool:
    # another character holding a stake, up on the ground, with their poppet alive down there
    return (
        ally is not pc
        and ally.has_stake
        and ally.zone is None
        and ally.up
        and pop is not None
        and pop.alive
        and pop.zone is None
    )


# Accepted until Joseph's refactor (PR #14): the hooks plus the poppets' own steps
# pylint: disable-next=too-many-public-methods
class Poppets(golem.golem_sim.mutations.mutation.Mutation):
    """Tepest's wicker poppets; every setting is in DEFAULTS."""
    DEFAULTS = {
        "spawn_round": 1,  # the lair action of this round brings them out (the first)
        "initiative": 2,  # ghoul Dex +2; one roll for all of them
        "hp": 40,
        "ac": 12,  # ghoul, max HP
        "claws": {"hit": 4, "dice": "2d4", "bonus": 2},
        "bite": {"hit": 2, "dice": "2d6", "bonus": 2},
        "attack": "claws",  # "claws" (its touch effect on the double) or "bite"
        # what the claws do to its own double: "frightened" (Joseph, in place
        "touch_effect": "frightened",
        # of the ghoul's paralysis), "paralyzed", or None
        "touch_save": "wis",  # the save against it: "wis" for fear, "con" for paralysis
        # its DC; the double repeats the save at the end of each of their turns
        "paralysis_dc": 10,
        "elves_immune": True,  # elves are immune to ghoul paralysis (not to fear)
        # double out of reach: attack the nearest "other" character, or "wait"
        "unreachable_double": "other",
        # poppets climb after a double on the golem (the doc: they can't)
        "climb": False,
        "grapple_bonus": 3,  # its grapple: Str +1, proficient (ghoul)
        # advantage grappling a climber (hinder): they're climbing, it only has to hang on
        "grapple_adv_climbing": True,
        # a poppet clinging to its climbing double gives them disadvantage on swat
        "cling_swat_disadvantage": False,
        # knock-off saves (Joseph's option)
        "own_fire": True,  # a burning poppet burns its own double on a hit
        # (Joseph): its own fire gets through the protection it gives
        # a climber's poppet waits at the golem's feet (and so catches its fire);
        "waits_at_feet": True,
        # False: it goes after someone else on the ground
        # (Joseph) a ground character with no poppet of their own to fight attacks the
        "help_shooter": False,
        # stake holder's poppet (while the party still fights poppets)
        # (Joseph) beside its double on the ground and not holding them: it tries to
        "ground_grab": False,
        # grab them (its action, contest) instead of clawing; then holds and claws
        # (Joseph) a burning poppet beside its climbing double burns them at the end of
        "cling_burn": False,
        # every turn, like the burning wicker (its own fire gets through)
        # (Joseph) a poppet beside its climbing double grapples them (contest, not pulling
        "hinder_smash": False,
        # them off); while it holds on, each smash needs an attack roll against the
        # seal's (or crystal's) AC
        "hinder_disadvantage": False,  # (Joseph) ...and that attack roll is at disadvantage
        # False: it latches on as soon as it reaches them, no contest
        "hinder_contest": True,
        # (2026-12-05) a climbing poppet heads for the seal its double is going for and
        "guard_seal": False,
        # clings to it: their smash there needs an attack roll while it's there
        # ...every this many rounds after the first (keep it even: odd lair rounds)
        "respawn_every": 2,
        # (Joseph) on later odd lair rounds (the fire takes the even ones) a new poppet
        "respawn": False,
        # steps off the golem for each living character whose poppet is destroyed
        # (Joseph) the party fights its poppets until someone whose burning poppet is gone
        "lesson": False,
        # gets burned; then the climber's "poppet" strategy becomes after_lesson and the
        # ground stops attacking their own poppets
        # the climber's poppet strategy once they've learned (ignore / shove / ...)
        "after_lesson": "ignore",
        "climb_zones": 1,  # zones a poppet climbs a turn after its double
        "climb_bonus": 1,  # their climb checks (ghoul Str +1)
        # False: wicker poppets scramble up the wicker golem with no checks
        "climb_checks": True,
        # who catches the golem's fire: "at_golem" (climbing it, or waiting at its
        "catch_fire": "at_golem",
        # feet for a climbing double), "all" (any poppet), or "none"
        # the first time the golem burns, the DM lights a poppet if none caught
        "dm_lights_first": True,
        # what a burning poppet takes instead of its double's fire ("full": the same)
        "proxy_fire": "1d4",
        # whose poppet the DM lights first: a "climber"'s, or a "ground" character's
        "dm_lights": "climber",
        "fight_poppets": True,  # ground characters attack the poppet attacking them
    }

    def __init__(
        self, fight: "golem.golem_sim.fight.Fight", settings: lib.settings.JsonObject | None = None
    ) -> None:
        super().__init__(fight, settings)
        self.poppets: dict[str, Poppet] = {}  # double's name -> Poppet
        self.out = False
        self.lit_by_dm = False
        self.learned = False  # the party has seen what killing a poppet does (lesson)
        self.group = PoppetGroup(
            self, golem.golem_sim.dice.roll(fight.rng, "1d20") + self.settings["initiative"]
        )

    def actors(self) -> list[golem.golem_sim.mutations.mutation.Creature]:
        return [self.group]

    def wicker_caged(self) -> dict[golem.golem_sim.pc.PC, int]:
        wicker = self.wicker()
        return wicker.caged if wicker else {}

    def wicker(self) -> golem.golem_sim.mutations.wicker_mutation.WickerMutation | None:
        return next(
            (
                mutation
                for mutation in self.fight.mutations
                if isinstance(mutation, golem.golem_sim.mutations.wicker_mutation.WickerMutation)
            ),
            None,
        )

    def golem_burning(self) -> bool:
        wicker = self.wicker()
        return bool(wicker and wicker.burning())

    # ---------- coming out ----------
    def lair_action(self) -> bool:
        fight = self.fight
        if (
            self.out
            and self.settings["respawn"]
            and fight.round > self.settings["spawn_round"]
            and fight.round % 2 == 1
            and (fight.round - self.settings["spawn_round"]) % self.settings["respawn_every"] == 0
        ):
            gone = [
                pc
                for pc in fight.pcs
                if not pc.dead
                and pc not in self.wicker_caged()
                and not (pc.name in self.poppets and self.poppets[pc.name].alive)
            ]
            for pc in gone:
                self.poppets[pc.name] = Poppet(pc, self.settings)
            if gone:
                fight.log(
                    "Lair: new wicker poppets step off the golem"
                    f" ({', '.join(pc.name for pc in gone)})"
                )
            return bool(gone)
        if self.out or fight.round != self.settings["spawn_round"]:
            return False
        self.out = True
        for pc in fight.pcs:
            if not pc.dead:
                pop = Poppet(pc, self.settings)
                self.poppets[pc.name] = pop
                key = f"poppet:{pc.name}"
                fight.st[key + "_ac"] = pop.ac
                fight.melee_targets.add(key)
        fight.log("Lair: wicker poppets of each character step off the golem")
        return True

    # ---------- the poppets' turn ----------
    def reachable(self, pop: Poppet, pc: golem.golem_sim.pc.PC) -> bool:
        wicker = self.wicker()
        if wicker and pc in wicker.caged:
            return False  # shut in the golem's chest
        return pc.up and (pc.zone == pop.zone if pc.zone is not None else pop.zone is None)

    def take_turn(self) -> None:
        """The poppets' shared turn: each live poppet follows its double (climbing after them when
        allowed), then grabs, hinders or claws, and the burning golem may set them alight."""
        if not self.out:
            return
        for pop in self.poppets.values():
            if pop.alive:
                self.poppet_turn(pop)
        self.ignite()

    def poppet_turn(self, pop: Poppet) -> None:
        """One live poppet's part of the shared turn: follow its double, then hinder, grab or claw
        (its double, or someone else in reach when its double isn't, by setting)."""
        double = pop.double
        pop.at_feet = False
        self.follow_double(pop, double)
        if pop.hindering and (pop.zone != double.zone or not double.up or double.zone is None):
            pop.hindering = False  # they got away from it
        if (
            self.settings["hinder_smash"]
            and not pop.hindering
            and double.up
            and double.zone is not None
            and pop.zone == double.zone
        ):
            self.hinder(pop, double)
            return
        target = self.pick_claw_target(pop, double)
        if pop.grabbing and (double.zone is not None or not double.up):
            pop.grabbing = False  # they climbed away (or dropped)
        if (
            target is double
            and self.settings["ground_grab"]
            and double.zone is None
            and not pop.grabbing
        ):
            self.grab(pop, double)
        elif target is not None:
            self.claw(pop, target)

    def follow_double(self, pop: Poppet, double: golem.golem_sim.pc.PC) -> None:
        """Move the poppet after its double: climb after them (toward their goal seal when it
        guards one), wait at the golem's feet, or climb down when they're back on the ground."""
        if double.up and double.zone is not None:  # double is climbing
            if self.settings["climb"]:
                to = self.fight.goal(double)[0] if self.settings["guard_seal"] else double.zone
                for _ in range(self.settings["climb_zones"]):
                    if pop.zone == to:
                        break
                    self.climb_toward(pop, double, to)
            elif pop.zone is None and self.settings["waits_at_feet"]:
                pop.at_feet = True  # waits at the golem's feet
        elif pop.zone is not None and (double.zone is None or not double.up):
            pop.zone = None  # climbs down after them

    def pick_claw_target(
        self, pop: Poppet, double: golem.golem_sim.pc.PC
    ) -> golem.golem_sim.pc.PC | None:
        """Its double when in reach; otherwise, by setting, a random other character in reach
        (None if there's no one)."""
        fight = self.fight
        target = double if self.reachable(pop, double) else None
        if target is None and self.settings["unreachable_double"] == "other":
            others = [
                other
                for other in fight.pcs
                if other is not double and self.reachable(pop, other)
            ]
            if others:
                target = fight.rng.choice(others)
        return target

    def grab(self, pop: Poppet, double: golem.golem_sim.pc.PC) -> None:
        """Grab its double on the ground: its grapple against their Athletics or Acrobatics. While
        it hangs on, its claws have advantage and their attacks disadvantage (they fight on rather
        than spend turns breaking free)."""
        fight = self.fight
        mine = golem.golem_sim.dice.roll(fight.rng, "1d20") + self.settings["grapple_bonus"]
        if (
            fight.check(
                double,
                max(double.data["athletics"], double.data["acrobatics"]),
                mine,
                f"resist {pop.name}'s grab",
            )
            < 0
        ):
            pop.grabbing = True
            fight.log(f"  {pop.name} grabs hold of {double.name}")

    def grabbed(self, pc: golem.golem_sim.pc.PC) -> bool:
        pop = self.poppets.get(pc.name)
        return bool(pop and pop.alive and pop.grabbing and pc.zone is None)

    def attack_disadvantage(self, pc: golem.golem_sim.pc.PC) -> bool:
        return self.grabbed(pc)

    def own_burn(self, pop: Poppet) -> None:
        """Its own fire gets through: the poppet's shield doesn't cover the poppet itself."""
        if not (self.settings["own_fire"] and pop.burning and pop.alive):
            return
        fight, double = self.fight, pop.double
        wicker = self.wicker()
        dmg = golem.golem_sim.dice.roll(
            fight.rng, wicker.settings["climber_fire"] if wicker else "1d4"
        )
        if "fire" in double.data.get("resist", []):
            dmg //= 2
        fight.hurt(double, dmg, "its own burning poppet")

    def knockoff_adv(self, pc: golem.golem_sim.pc.PC) -> int:
        # a poppet clinging to its climbing double: disadvantage on their swat save
        pop = self.poppets.get(pc.name)
        return (
            -1
            if (
                self.settings["cling_swat_disadvantage"]
                and pop
                and pop.alive
                and pc.zone is not None
                and pop.zone == pc.zone
            )
            else 0
        )

    def climber_action(self, pc: golem.golem_sim.pc.PC) -> bool:
        # the climber turns on their own poppet beside them (strategy "poppet"); held by a hindering
        # poppet (grappled: speed 0), they spend the action breaking free if they need to climb on
        how = self.settings["after_lesson"] if self.learned else pc.strategy.get("poppet", "ignore")
        pop = self.poppets.get(pc.name)
        if not (pop and pop.alive and pc.zone is not None and pop.zone == pc.zone):
            return False
        if how.endswith("_first") and pc.poppet_fought:
            how = "ignore"
        if how == "ignore":
            return self.break_free(pc, pop)
        if how.endswith("_first"):
            pc.poppet_fought = True
        fight = self.fight
        if how.startswith("strike"):
            fight.log(f"  {pc.name} turns on their own poppet")
            fight.hit_target(pc, f"poppet:{pc.name}")
            return True
        theirs = max(pc.data["athletics"], pc.data["str_mod"])
        if (
            fight.check(
                pc,
                theirs,
                golem.golem_sim.dice.roll(fight.rng, "1d20") + self.settings["grapple_bonus"],
                f"shove {pop.name} off the golem",
            )
            >= 0
        ):
            height = golem.golem_sim.settings.HEIGHT[golem.golem_sim.settings.ZONES[pop.zone]]
            dmg = golem.golem_sim.dice.roll(fight.rng, f"{height // 10}d6")
            pop.hp -= dmg
            pop.zone = None
            fight.log(f"  {pc.name} throws {pop.name} off the golem ({dmg}; {max(0, pop.hp)} left)")
            if not pop.alive:
                fight.log(f"  {pop.name} is smashed on the cavern floor")
        return True

    def hinder(self, pop: Poppet, double: golem.golem_sim.pc.PC) -> None:
        """Grapple its climbing double where they are, to get in the way of their smashes."""
        fight = self.fight
        rolls = [
            golem.golem_sim.dice.roll(fight.rng, "1d20")
            for _ in range(2 if self.settings["grapple_adv_climbing"] else 1)
        ]
        mine = max(rolls) + self.settings["grapple_bonus"]
        if (
            not self.settings["hinder_contest"]
            or fight.check(
                double,
                max(double.data["athletics"], double.data["acrobatics"]),
                mine,
                f"resist {pop.name}'s grapple",
            )
            < 0
        ):
            pop.hindering = True
            fight.log(f"  {pop.name} wraps itself around {double.name}, in the way of the stake")

    def break_free(self, pc: golem.golem_sim.pc.PC, pop: Poppet) -> bool:
        """A hindered climber whose next target is elsewhere: Athletics or Acrobatics against its
        grapple (action) -> True if they spent the action trying."""
        fight = self.fight
        if not pop.hindering or fight.goal(pc)[0] == pc.zone:
            return False
        mine = golem.golem_sim.dice.roll(fight.rng, "1d20") + self.settings["grapple_bonus"]
        if (
            fight.check(
                pc,
                max(pc.data["athletics"], pc.data["acrobatics"]),
                mine,
                f"break free of {pop.name}",
            )
            >= 0
        ):
            pop.hindering = False
            fight.log(f"  {pc.name} tears free of {pop.name}")
        return True

    def before_smash(self, pc: golem.golem_sim.pc.PC, target: str) -> bool:
        # a hindering poppet: the smash needs an attack roll -> True if it missed (the action is
        # spent)
        fight, pop = self.fight, self.poppets.get(pc.name)
        guarding = self.settings["guard_seal"] and target != "crystal"
        if not (pop and pop.alive and (pop.hindering or guarding) and pop.zone == pc.zone):
            return False
        seal_ac: int = fight.st["seal_ac"]
        ac: int = fight.st.get(f"{target}_ac", seal_ac)
        adv = -1 if self.settings["hinder_disadvantage"] else 0
        hit, _, nat = golem.golem_sim.dice.attack(fight.rng, pc.data["melee"]["hit"], ac, adv)
        fight.log(
            f"  {pc.name} tries to get the stake past {pop.name}:"
            f" {nat}+{pc.data['melee']['hit']} vs AC {ac} -> {'hit' if hit else 'miss'}"
        )
        return not hit

    def climb_toward(
        self, pop: Poppet, double: golem.golem_sim.pc.PC, to: int | None = None
    ) -> None:
        """Poppet pop climbs one zone toward to (by default its double's zone): freely on wicker,
        else with a climb check, falling on a failure by 5 or more."""
        fight = self.fight
        to = double.zone if to is None else to
        if pop.zone == to:
            return
        dest = golem.golem_sim.settings.route(pop.zone, to)[0]
        if not self.settings["climb_checks"]:  # wicker on wicker: it just climbs
            pop.zone = dest
            fight.log(
                f"  {pop.name} scrambles up the wicker after {double.name} to"
                f" {golem.golem_sim.settings.ZONES[dest] if dest is not None else 'the ground'}"
            )
            return
        _, margin = golem.golem_sim.dice.test(
            fight.rng, self.settings["climb_bonus"], fight.st["climb_dc"]
        )
        if margin >= 0:
            pop.zone = dest
            fight.log(
                f"  {pop.name} climbs after {double.name} to"
                f" {golem.golem_sim.settings.ZONES[dest] if dest is not None else 'the ground'}"
            )
        elif margin <= -5 and pop.zone is not None:
            height = golem.golem_sim.settings.HEIGHT[golem.golem_sim.settings.ZONES[pop.zone]]
            dmg = golem.golem_sim.dice.roll(fight.rng, f"{height // 10}d6")
            pop.hp -= dmg
            pop.zone = None
            fight.log(f"  {pop.name} falls off the golem ({dmg})")

    def claw(self, pop: Poppet, target: golem.golem_sim.pc.PC) -> bool:
        """Poppet pop attacks target with its claws or bite; on a hit its own double may have to
        save against its claws' touch effect (frightened, by default) -> True if it hit."""
        fight = self.fight
        weapon = self.settings[self.settings["attack"]]
        adv = (
            1
            if (
                target.paralyzed
                or target.restrained
                or target.prone
                or (target is pop.double and self.grabbed(target))
            )
            else 0
        )
        hit, crit, nat = golem.golem_sim.dice.attack(
            fight.rng, weapon["hit"], fight.ac(target), adv
        )
        crit = crit or (hit and target.paralyzed)  # within 5 ft of a paralyzed target
        fight.log(
            f"  {pop.name} attacks {target.name}: {nat}+{weapon['hit']}"
            f" vs AC {target.data['ac']} -> {'CRIT' if crit else 'hit' if hit else 'miss'}"
        )
        if not hit:
            return False
        fight.hurt(
            target,
            golem.golem_sim.dice.damage(fight.rng, weapon["dice"], weapon["bonus"], crit),
            pop.name,
        )
        if target is pop.double:
            self.own_burn(pop)
        effect = self.settings["touch_effect"]
        if (
            effect
            and self.settings["attack"] == "claws"
            and target is pop.double
            and self.touch_can_affect(effect, target)
        ):
            save = self.settings["touch_save"]
            if (
                fight.save(
                    target,
                    [save],
                    self.settings["paralysis_dc"],
                    f"{save.title()} save vs its touch ({effect})",
                    self.countercharm(effect, target),
                )
                < 0
            ):
                setattr(target, effect, True)
                fight.log(f"  {target.name} is {effect} by their own poppet")
                if effect == "paralyzed" and target.zone is not None:
                    fight.fall(target, "paralyzed", catch=False)
        return True

    def touch_can_affect(self, effect: str, target: golem.golem_sim.pc.PC) -> bool:
        # up, not already affected, and not immune (elves to paralysis, by setting; the fearless to
        # fright)
        return (
            target.up
            and not getattr(target, effect)
            and not (
                effect == "paralyzed"
                and self.settings["elves_immune"]
                and target.data.get("elf")
            )
            and not (effect == "frightened" and self.fight.fear_immune(target))
        )

    def turn_end(self, actor: "golem.golem_sim.fight_base.Actor") -> None:
        # burning poppets beside their climbing doubles
        if self.settings["cling_burn"]:
            for pop in self.poppets.values():
                double = pop.double
                if (
                    pop.alive
                    and pop.burning
                    and double.up
                    and double.zone is not None
                    and pop.zone == double.zone
                ):
                    self.own_burn(pop)
        # an affected double repeats the save at the end of each of their turns
        effect = self.settings["touch_effect"]
        if (
            effect
            and isinstance(actor, golem.golem_sim.pc.PC)
            and getattr(actor, effect, False)
            and actor.up
        ):
            save = self.settings["touch_save"]
            if (effect == "frightened" and self.fight.fear_immune(actor)) or self.fight.save(
                actor,
                [save],
                self.settings["paralysis_dc"],
                f"{save.title()} save to shake it off",
                self.countercharm(effect, actor),
            ) >= 0:
                setattr(actor, effect, False)
                self.fight.log(f"  {actor.name} is no longer {effect}")

    def countercharm(self, effect: str, target: golem.golem_sim.pc.PC) -> int:
        # a bard's Countercharm gives advantage on saves against being frightened (or charmed)
        return 1 if effect == "frightened" and self.fight.fear_adv(target) else 0

    # ---------- fire ----------
    def ignite(self) -> None:
        """Poppets near the burning golem catch fire (or all of them, by setting); the DM may light
        one first so the party sees it."""
        fight = self.fight
        if not self.golem_burning() or self.settings["catch_fire"] == "none":
            return
        for pop in self.poppets.values():
            near = pop.zone is not None or pop.at_feet
            if pop.alive and not pop.burning and (self.settings["catch_fire"] == "all" or near):
                pop.burning = True
                fight.log(f"  {pop.name} catches fire: {pop.double.name} is now immune to fire")
        if self.settings["dm_lights_first"] and not self.lit_by_dm:
            self.lit_by_dm = True
            if not any(poppet.burning for poppet in self.poppets.values()):
                live = [poppet for poppet in self.poppets.values() if poppet.alive]
                if live:
                    want: collections.abc.Callable[[Poppet], bool] = (
                        (lambda poppet: poppet.double.zone is not None)
                        if self.settings["dm_lights"] == "climber"
                        else (lambda poppet: poppet.double.zone is None)
                    )
                    pop = next((poppet for poppet in live if want(poppet)), live[0])
                    pop.burning = True
                    fight.log(f"  (the DM sets {pop.name} alight so the party sees it)")

    def round_start(self) -> None:
        self.ignite()

    def absorb_fire(self, pc: golem.golem_sim.pc.PC, amount: int = 0) -> bool:
        pop = self.poppets.get(pc.name)
        if self.settings["lesson"] and not self.learned and pop and not pop.alive and pop.burning:
            self.learned = True
            self.fight.log(
                f"  {pc.name} burns now that their poppet is gone: the party stops trying to kill"
                " theirs"
            )
        if pop and pop.alive and pop.burning:
            dmg = (
                amount
                if self.settings["proxy_fire"] == "full"
                else golem.golem_sim.dice.roll(self.fight.rng, self.settings["proxy_fire"])
            )
            pop.hp -= dmg
            self.fight.log(
                f"  {pop.name} burns instead of {pc.name} ({dmg}; {max(0, pop.hp)} left)"
            )
            if not pop.alive:
                self.fight.log(f"  {pop.name} burns away")
            return True
        return False

    # ---------- the party fighting back ----------
    def ground_target(self, pc: golem.golem_sim.pc.PC) -> str | None:
        if not self.settings["fight_poppets"] or pc.zone is not None or self.learned:
            return None
        mine = self.poppets.get(pc.name)
        if mine and mine.alive and mine.zone is None and not mine.at_feet:
            return f"poppet:{pc.name}"
        # theirs is dealt with: help the stake's holder with theirs
        if self.settings["help_shooter"]:
            for ally in self.fight.pcs:
                pop = self.poppets.get(ally.name)
                if helps_stake_holder(pc, ally, pop):
                    return f"poppet:{ally.name}"
        return None

    def target_damage(
        self, pc: golem.golem_sim.pc.PC, target: str, physical: int, magic: int
    ) -> tuple[int, int]:
        if target.startswith("poppet:"):
            pop = self.poppets.get(target[len("poppet:"):])
            if pop and pop.alive:
                pop.hp -= physical + magic
                self.fight.log(f"  {physical + magic} to {pop.name} ({max(0, pop.hp)} left)")
                if not pop.alive:
                    self.fight.log(f"  {pop.name} is torn apart")
        return physical, magic

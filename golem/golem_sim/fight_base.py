"""What every part of Fight shares (fight.py and its topic mixins): the fight's state, with each
attribute's type stated once here, the small helpers they all use, and the methods one mixin calls
on another."""

import abc
import random
import typing

import golem.golem_sim.pc
import golem.golem_sim.mutations.mutation
import lib.events
import lib.settings

if typing.TYPE_CHECKING:
    import golem.golem_sim.fight
    import golem.golem_sim.features.feature

# one entry in the turn order: a character, the golem, the lair, or a mutation's creature
type Actor = (
    golem.golem_sim.pc.PC
    | typing.Literal["golem", "lair"]
    | golem.golem_sim.mutations.mutation.Creature
)


class Golem(lib.events.Publisher, lib.events.Subscriber):
    """The golem itself, as something that publishes events. Its state stays on the fight."""


# The helpers every part of Fight uses, and the methods one part calls on another
# pylint: disable-next=too-many-public-methods
class FightBase(lib.events.Subscriber, metaclass=abc.ABCMeta):
    """The fight's state and the helpers every part of it uses. Fight.__init__ (fight.py) sets every
    attribute, with what it means. The abstract methods at the end are the ones one mixin calls
    on another: each is defined in the mixin its group names."""

    rng: random.Random
    verbose: bool
    log_lines: list[str]
    pcs: list[golem.golem_sim.pc.PC]
    # the golem, for events (lib/events.py)
    monster: Golem
    stage: str
    st: lib.settings.JsonObject
    ground_steps: bool
    seal_steps: bool
    climb_dc_bonus: int
    melee_targets: set[str]
    golem_stunned: golem.golem_sim.pc.PC | None
    stun_fresh: bool
    countercharm_by: golem.golem_sim.pc.PC | None
    turn_id: int
    slowed: golem.golem_sim.pc.PC | None
    rules: lib.settings.JsonObject
    stake_on_ground: int = 0  # Fight.__init__ (fight.py) sets the real value
    cone: list[golem.golem_sim.pc.PC]
    seals: dict[str, int]
    crystal: int
    pool: int
    lr_left: int = 0  # Fight.__init__ (fight.py) sets the real value
    round: int
    body_dmg: int = 0  # Fight.__init__ (fight.py) sets the real value
    sweep_block: bool
    skip_shake: bool
    faerie_fire: str | None
    ff_target: str | None
    bane: str | None
    swats: int = 0  # Fight.__init__ (fight.py) sets the real value
    result: lib.settings.JsonObject
    over: str | None
    mutations: list[golem.golem_sim.mutations.mutation.Mutation]
    bonus_used: bool
    blocked_logged: bool
    start_left: dict[str, lib.settings.JsonObject]
    golem_settings: lib.settings.JsonObject

    def as_fight(self) -> "golem.golem_sim.fight.Fight":
        # every mixin is a part of Fight, so self is the whole fight (for functions that take one)
        return typing.cast("golem.golem_sim.fight.Fight", self)

    def log(self, msg: str) -> None:
        if self.verbose:
            self.log_lines.append(f"R{self.round} {msg}")

    def climbers(self) -> list[golem.golem_sim.pc.PC]:
        return [pc for pc in self.pcs if pc.up and pc.zone is not None]

    def spot(self, pc: golem.golem_sim.pc.PC) -> str:
        # where a ground character stands now (ducking for cover or being blown about changes it)
        return (
            "golem"
            if pc.zone is not None
            else "ceiling" if pc.covered else "sword" if pc.near else "open"
        )

    def together(self, one: golem.golem_sim.pc.PC, other: golem.golem_sim.pc.PC) -> bool:
        # are one and other standing together on the ground? (either one's shares_area lists the
        # other, same area now) the sword's reach and the open count as one stretch of floor
        # (Joseph); the ceiling is apart
        sa, sb = self.spot(one), self.spot(other)
        return (
            one.zone is None
            and other.zone is None
            and not one.airborne
            and not other.airborne
            and (sa == sb or "ceiling" not in (sa, sb))
            and (
                other.name in one.strategy["shares_area"]
                or one.name in other.strategy["shares_area"]
            )
        )

    def groups(self) -> list[list[golem.golem_sim.pc.PC]]:
        """Each conscious ground character with everyone standing with them (downed ones too),
        biggest first by how many are conscious (Joseph: unconscious characters don't count toward
        drawing the Sweep)"""
        found = [
            [pc]
            + [other for other in self.ground() if other is not pc and self.together(pc, other)]
            for pc in self.ground()
            if pc.up
        ]
        return sorted(
            found,
            key=lambda group: (sum(pc.up for pc in group), sum(pc.window_dmg for pc in group)),
            reverse=True,
        )

    def ground(self) -> list[golem.golem_sim.pc.PC]:
        return [pc for pc in self.pcs if not pc.dead and pc.zone is None]

    def end_check(self) -> str | None:
        if self.crystal <= 0:
            self.over = "win"
        elif not any(pc.up for pc in self.pcs):
            self.over = "wipe"
        return self.over

    def hook(self, name: str, *args: object) -> bool:
        # call a mutation hook on every mutation -> True if any returned True
        # every mutation's hook runs
        answers = [getattr(mutation, name)(*args) for mutation in self.mutations]
        return any(answers)

    # The methods one mixin calls on another, so each part of Fight can call the others; the
    # mixin in each group's comment holds the code.
    # pylint: disable=unused-argument

    # characters.py
    @abc.abstractmethod
    def check(
        self, pc: golem.golem_sim.pc.PC, bonus: int, dc: int, what: str, adv: int = 0
    ) -> int:
        ...

    @abc.abstractmethod
    def save(
        self, pc: golem.golem_sim.pc.PC, kinds: list[str], dc: int, what: str, adv: int = 0
    ) -> int:
        ...

    @abc.abstractmethod
    def skill(self, pc: golem.golem_sim.pc.PC, dc: int, what: str, adv: int = 0) -> int:
        ...

    @abc.abstractmethod
    def hurt(
        self, pc: golem.golem_sim.pc.PC, amount: int, source: str, damage_type: str = "untyped"
    ) -> None:
        ...

    @abc.abstractmethod
    def drop_conc(self, pc: golem.golem_sim.pc.PC) -> None:
        ...

    @abc.abstractmethod
    def heal(
        self,
        healer: golem.golem_sim.pc.PC,
        pc: golem.golem_sim.pc.PC,
        amount: int,
        how: str,
    ) -> None:
        ...

    @abc.abstractmethod
    def inspired_roll(self, pc: golem.golem_sim.pc.PC, kind: str) -> int:
        ...

    @abc.abstractmethod
    def spare_slot(self, pc: golem.golem_sim.pc.PC) -> bool:
        ...

    @abc.abstractmethod
    def low(self, pc: golem.golem_sim.pc.PC) -> bool:
        ...

    @abc.abstractmethod
    def drink(
        self, pc: golem.golem_sim.pc.PC, who: golem.golem_sim.pc.PC | None = None
    ) -> None:
        ...

    # climbing.py
    @abc.abstractmethod
    def fall(
        self, pc: golem.golem_sim.pc.PC, why: str, extra_d10: bool = False, catch: bool = True
    ) -> None:
        ...

    @abc.abstractmethod
    def goal(self, pc: golem.golem_sim.pc.PC) -> tuple[int | None, str]:
        ...

    # attacks.py
    @abc.abstractmethod
    def booming(self, part: str) -> None:
        ...

    @abc.abstractmethod
    def palm_up(self) -> bool:
        ...

    @abc.abstractmethod
    def damage_target(  # pylint: disable=too-many-arguments,too-many-positional-arguments
        self,
        pc: golem.golem_sim.pc.PC,
        target: str,
        dmg: int,
        smashed: bool = False,
        magic: int = 0,
        types: tuple[str, str] = ("untyped", "magic"),
    ) -> None:
        """A hit from pc on target (attacks.py)."""

    @abc.abstractmethod
    def hit_target(self, pc: golem.golem_sim.pc.PC, target: str, climber: bool = False) -> None:
        ...

    @abc.abstractmethod
    def pick_target(self, pc: golem.golem_sim.pc.PC) -> str:
        ...

    @abc.abstractmethod
    def threat(self, pc: golem.golem_sim.pc.PC) -> float:
        ...

    # golem.py
    @abc.abstractmethod
    def bane_d4(self) -> int:
        ...

    # feature_hooks.py
    @abc.abstractmethod
    def everyone(self) -> list["golem.golem_sim.features.feature.Feature"]:
        ...

    @abc.abstractmethod
    def golem_part(self, target: str) -> bool:
        ...

    @abc.abstractmethod
    def first(self, pc: golem.golem_sim.pc.PC, hook: str, *args: object) -> bool:
        ...

    @abc.abstractmethod
    def checkless(self, pc: golem.golem_sim.pc.PC, landing: bool = False) -> bool:
        ...

    @abc.abstractmethod
    def dex_half(self, pc: golem.golem_sim.pc.PC, dmg: int, saved: bool) -> int:
        ...

    @abc.abstractmethod
    def aura_bonus(self, pc: golem.golem_sim.pc.PC) -> int:
        ...

    @abc.abstractmethod
    def golem_attack(
        self,
        target: golem.golem_sim.pc.PC,
        weapon: lib.settings.JsonObject,
        adv: int,
        label: str,
    ) -> tuple[bool, bool]:
        ...

    # spellcasting.py
    @abc.abstractmethod
    def ac(self, pc: golem.golem_sim.pc.PC) -> int:
        ...

    @abc.abstractmethod
    def speed(self, pc: golem.golem_sim.pc.PC) -> int:
        ...

    @abc.abstractmethod
    def bless_die(self, pc: golem.golem_sim.pc.PC) -> int:
        ...

    @abc.abstractmethod
    def golem_slowed(self, target: str) -> int:
        ...

    @abc.abstractmethod
    def end_buffs(self, caster: golem.golem_sim.pc.PC) -> None:
        ...

    @abc.abstractmethod
    def can_cast(self, pc: golem.golem_sim.pc.PC) -> bool:
        ...

    @abc.abstractmethod
    def spoke(self, pc: golem.golem_sim.pc.PC) -> None:
        ...

    @abc.abstractmethod
    def feather_fall(self, pc: golem.golem_sim.pc.PC) -> bool:
        ...

"""What every part of Fight shares (fight.py and its topic mixins): the fight's state, with each
attribute's type stated once here, the small helpers they all use, and the methods one mixin calls
on another."""

import random
import typing

import golem.golem_sim.pc
import golem.golem_sim.mutations.mutation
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


# Accepted until Joseph's refactor (PR #14): the helpers, and the methods the mixins call on one
# another
# pylint: disable-next=too-many-public-methods
class FightBase:
    """The fight's state and the helpers every part of it uses. Fight.__init__ (fight.py) sets every
    attribute, with what it means; the methods declared under TYPE_CHECKING are defined in the mixin
    each group names."""

    rng: random.Random
    verbose: bool
    log_lines: list[str]
    pcs: list[golem.golem_sim.pc.PC]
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
    stake_on_ground: int
    cone: list[golem.golem_sim.pc.PC]
    seals: dict[str, int]
    crystal: int
    pool: int
    lr_left: int
    round: int
    body_dmg: int
    sweep_block: bool
    skip_shake: bool
    faerie_fire: str | None
    ff_target: str | None
    bane: str | None
    swats: int
    result: lib.settings.JsonObject
    over: str | None
    mutations: list[golem.golem_sim.mutations.mutation.Mutation]
    bonus_used: bool
    blocked_logged: bool
    start_left: dict[str, lib.settings.JsonObject]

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

    if typing.TYPE_CHECKING:
        # The do-nothing declarations below only give each method's type; the mixins hold the code.
        # pylint: disable=unused-argument

        # characters.py
        def check(
            self, pc: golem.golem_sim.pc.PC, bonus: int, dc: int, what: str, adv: int = 0
        ) -> int:
            ...

        def save(
            self, pc: golem.golem_sim.pc.PC, kinds: list[str], dc: int, what: str, adv: int = 0
        ) -> int:
            ...

        def skill(self, pc: golem.golem_sim.pc.PC, dc: int, what: str, adv: int = 0) -> int:
            ...

        def hurt(self, pc: golem.golem_sim.pc.PC, amount: int, source: str) -> None:
            ...

        def drop_conc(self, pc: golem.golem_sim.pc.PC) -> None:
            ...

        def heal(
            self,
            healer: golem.golem_sim.pc.PC,
            pc: golem.golem_sim.pc.PC,
            amount: int,
            how: str,
        ) -> None:
            ...

        def inspired_roll(self, pc: golem.golem_sim.pc.PC, kind: str) -> int:
            ...

        def spare_slot(self, pc: golem.golem_sim.pc.PC) -> bool:
            ...

        def low(self, pc: golem.golem_sim.pc.PC) -> bool:
            ...

        def drink(
            self, pc: golem.golem_sim.pc.PC, who: golem.golem_sim.pc.PC | None = None
        ) -> None:
            ...

        # climbing.py
        def fall(
            self, pc: golem.golem_sim.pc.PC, why: str, extra_d10: bool = False, catch: bool = True
        ) -> None:
            ...

        def goal(self, pc: golem.golem_sim.pc.PC) -> tuple[int | None, str]:
            ...

        # attacks.py
        def booming(self, part: str) -> None:
            ...

        def palm_up(self) -> bool:
            ...

        def damage_target(
            self,
            pc: golem.golem_sim.pc.PC,
            target: str,
            dmg: int,
            smashed: bool = False,
            magic: int = 0,
        ) -> None:
            ...

        def hit_target(self, pc: golem.golem_sim.pc.PC, target: str, climber: bool = False) -> None:
            ...

        def pick_target(self, pc: golem.golem_sim.pc.PC) -> str:
            ...

        def threat(self, pc: golem.golem_sim.pc.PC) -> float:
            ...

        # golem.py
        def bane_d4(self) -> int:
            ...

        # feature_hooks.py
        def everyone(self) -> list["golem.golem_sim.features.feature.Feature"]:
            ...

        def golem_part(self, target: str) -> bool:
            ...

        def first(self, pc: golem.golem_sim.pc.PC, hook: str, *args: object) -> bool:
            ...

        def checkless(self, pc: golem.golem_sim.pc.PC, landing: bool = False) -> bool:
            ...

        def dex_half(self, pc: golem.golem_sim.pc.PC, dmg: int, saved: bool) -> int:
            ...

        def aura_bonus(self, pc: golem.golem_sim.pc.PC) -> int:
            ...

        def golem_attack(
            self,
            target: golem.golem_sim.pc.PC,
            weapon: lib.settings.JsonObject,
            adv: int,
            label: str,
        ) -> tuple[bool, bool]:
            ...

        # spellcasting.py
        def ac(self, pc: golem.golem_sim.pc.PC) -> int:
            ...

        def speed(self, pc: golem.golem_sim.pc.PC) -> int:
            ...

        def bless_die(self, pc: golem.golem_sim.pc.PC) -> int:
            ...

        def golem_slowed(self, target: str) -> int:
            ...

        def end_buffs(self, caster: golem.golem_sim.pc.PC) -> None:
            ...

        def can_cast(self, pc: golem.golem_sim.pc.PC) -> bool:
            ...

        def spoke(self, pc: golem.golem_sim.pc.PC) -> None:
            ...

        def feather_fall(self, pc: golem.golem_sim.pc.PC) -> bool:
            ...

    # last: after this line mypy reads the name golem in this class body as the attribute, not as
    # the golem package the hints above go through
    golem: lib.settings.JsonObject

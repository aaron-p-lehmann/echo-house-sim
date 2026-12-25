"""The base stage mutation class, Mutation (see the package docstring), and Creature, the kind of
object a mutation adds to the initiative order."""

import typing

import golem.golem_sim.pc
import lib.settings

if typing.TYPE_CHECKING:
    import golem.golem_sim.fight
    import golem.golem_sim.fight_base


# a protocol only names what the fight uses of a creature, so it has few methods
# pylint: disable-next=too-few-public-methods
class Creature(typing.Protocol):
    """A mutation's extra creature in the initiative order (e.g. the wicker poppets)."""
    name: str
    init: int

    def turn(self) -> None:
        ...


# Accepted until Joseph's refactor (PR #14): one method per hook, by design
# pylint: disable-next=too-many-public-methods
class Mutation:
    """The base stage mutation: every hook leaves the fight as it is until a subclass overrides it;
    settings override DEFAULTS."""

    # Each hook takes what a mutation's own version needs; these do-nothing versions use none of it.
    # pylint: disable=unused-argument
    # every setting, overridable per stage or scenario under
    # "mutation_settings": {"<mutation name>": {...}}
    DEFAULTS: typing.ClassVar[lib.settings.JsonObject] = {}

    def __init__(
        self,
        fight: "golem.golem_sim.fight.Fight",
        settings: lib.settings.JsonObject | None = None,
    ) -> None:
        self.fight = fight
        self.settings = {**self.DEFAULTS, **(settings or {})}

    def round_start(self) -> None:
        pass  # top of each round

    def golem_turn_start(self) -> None:
        pass  # after the legendary pool refills, before shake-off

    def pc_turn_start(self, pc: golem.golem_sim.pc.PC) -> None:
        # start of a conscious character's turn (e.g. a save against the web)
        pass

    def lair_action(self) -> bool:
        return False  # True = it used this round's lair action (instead of the Quake)

    def legendary(self) -> bool:
        return False  # after a creature's turn; True = it spent legendary actions

    def target_damage(
        self, pc: golem.golem_sim.pc.PC, target: str, physical: int, magic: int
    ) -> tuple[int, int]:
        # damage about to hit a seal, the crystal or the body -> (physical, magic)
        return physical, magic

    def attack_disadvantage(self, pc: golem.golem_sim.pc.PC) -> bool:
        # True = pc's attacks are at disadvantage (e.g. its poppet has hold of them)
        return False

    def turn_end(self, actor: "golem.golem_sim.fight_base.Actor") -> None:
        # after any creature's turn (a PC, the golem, or a mutation's creature)
        pass

    def ground_target(self, pc: golem.golem_sim.pc.PC) -> str | None:
        # a ground character's target instead of the usual one (e.g. "cage")
        return None

    def swat_focus(self) -> golem.golem_sim.pc.PC | None:
        return None  # a ground character the golem swats prone before any climber

    def climb_dc_extra(self, pc: golem.golem_sim.pc.PC) -> int:
        # added to this climber's climb DC (e.g. the Heart: pieces carried)
        return 0

    def climber_skips(self, pc: golem.golem_sim.pc.PC, seal: str) -> bool:
        # a climber leaves this seal alone (e.g. the Heart: no piece in hand)
        return False

    def sword_hit(self, pc: golem.golem_sim.pc.PC, crit: bool, saved: bool) -> None:
        # after the sword hits pc (an attack, or a sweep; saved = they made the save)
        pass

    def blown(self, pc: golem.golem_sim.pc.PC, how: str) -> bool:
        # True = a slow fall (flying, Feather Fall, Slow Fall) is blown away instead
        return False

    def heal_amount(
        self, healer: golem.golem_sim.pc.PC, pc: golem.golem_sim.pc.PC, amount: int
    ) -> int:
        return amount  # healing about to land on pc (e.g. the mist damps it)

    def absorb_fire(self, pc: golem.golem_sim.pc.PC, amount: int = 0) -> bool:
        # True = this mutation takes fire damage meant for pc (a burning poppet)
        return False

    def obscures(self, pc: golem.golem_sim.pc.PC, target: str) -> bool:
        # True = pc can't see target from where they are (ground attacks at disadvantage)
        return False

    def before_smash(self, pc: golem.golem_sim.pc.PC, target: str) -> bool:
        # True = a climber spends their action on something first (finding a seal)
        return False

    def knockoff_adv(self, pc: golem.golem_sim.pc.PC) -> int:
        return 0  # -1: pc has disadvantage on the swat's knock-off save

    def after_swat(self, pc: golem.golem_sim.pc.PC) -> bool:
        return False  # pc was just swatted off the golem onto the ground

    def prisoner_turn(self, pc: golem.golem_sim.pc.PC) -> bool:
        # True = pc, held by this mutation, spent their turn on it (smashing out of a cage)
        return False

    def climber_action(self, pc: golem.golem_sim.pc.PC) -> bool:
        # True = a climber spent their action on this mutation first (fighting their poppet)
        return False

    def spot_turn(self, pc: golem.golem_sim.pc.PC) -> bool:
        # True = pc spent their turn on this mutation's job (marking seals in the blood)
        return False

    def submerges(self, pc: golem.golem_sim.pc.PC) -> bool:
        # True = pc is under something they can't speak in (prone in deep blood)
        return False

    def actors(self) -> list[Creature]:
        # extra creatures (e.g. wicker poppets)
        return []

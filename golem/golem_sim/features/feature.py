"""The base plugin class, Feature, whose hooks the package docstring lists, and is_spell."""

import typing

import golem.golem_sim.pc
import lib.settings

if typing.TYPE_CHECKING:
    import golem.golem_sim.fight


# Accepted until Joseph's refactor (PR #14): one method per hook, by design
# pylint: disable-next=too-many-public-methods
class Feature:
    """The base plugin for one character's features: every hook changes nothing until a subclass
    overrides it."""

    # Each hook takes what a plugin's own version needs; these do-nothing versions use none of it.
    # pylint: disable=unused-argument

    def __init__(self, fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC) -> None:
        self.fight, self.pc = fight, pc

    def on(self, feature: str, switch: str | None = None) -> bool:
        # pc has the feature and (if named) its strategy switch is on
        return self.pc.has(feature) and (switch is None or self.pc.strategy[switch])

    def log(self, msg: str) -> None:
        self.fight.log(msg)

    def reaction_free(self) -> bool:
        return self.pc.up and self.pc.reaction_round != self.fight.round

    def use_reaction(self) -> None:
        self.pc.reaction_round = self.fight.round

    # own hooks
    def clear_condition(self) -> bool:
        return False

    def turn_start(self) -> bool:
        return False

    def turn_end(self) -> None:
        pass

    def extra_move(self, needed: int, move: int, base: int) -> int:
        return 0

    def attacks(self, weapon: lib.settings.JsonObject) -> int | None:
        return None

    def attack_mod(self, weapon: lib.settings.JsonObject, target: str) -> tuple[int, int]:
        return 0, 0

    def on_hit(self, weapon: lib.settings.JsonObject, target: str, crit: bool) -> tuple[int, int]:
        return 0, 0

    def after_hit(self, weapon: lib.settings.JsonObject, target: str) -> None:
        pass

    def after_attack(self, weapon: lib.settings.JsonObject, target: str, melee: bool) -> bool:
        return False

    def fall_damage(self, dmg: int) -> int:
        return dmg

    def dex_half(self, dmg: int, saved: bool) -> int | None:
        return None

    def checkless(self) -> bool:
        return False

    def no_climb_fall(self) -> bool:
        return False

    def on_inspire(self, target: golem.golem_sim.pc.PC) -> None:
        pass

    def ground_action(self) -> bool:
        return False

    # hooks for anyone
    def save_bonus(self, ally: golem.golem_sim.pc.PC) -> int:
        return 0

    def fear_immune(self, ally: golem.golem_sim.pc.PC) -> bool:
        return False

    def fear_adv(self, ally: golem.golem_sim.pc.PC) -> bool:
        return False

    def help_check(self, ally: golem.golem_sim.pc.PC, margin: int) -> int:
        return 0

    def before_golem_attack(self, ally: golem.golem_sim.pc.PC) -> int:
        return 0

    def turn_aside(self, ally: golem.golem_sim.pc.PC, margin: int) -> int:
        return margin


def is_spell(weapon: lib.settings.JsonObject) -> bool:
    return bool(weapon.get("magic") or weapon.get("cantrip"))

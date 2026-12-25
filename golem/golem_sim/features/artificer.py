"""Artificer (2014 / Tasha's): Flash of Genius."""

import typing

import golem.golem_sim.pc
import golem.golem_sim.features.feature

if typing.TYPE_CHECKING:
    import golem.golem_sim.fight


class Artificer(golem.golem_sim.features.feature.Feature):
    """The artificer's Flash of Genius."""
    def __init__(self, fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC) -> None:
        super().__init__(fight, pc)
        pool = pc.data.get("pools", {}).get("flash_of_genius", {})
        self.flash_uses: int = pool.get("size", 0) if pc.has("flash_of_genius") else 0

    def help_check(self, ally: golem.golem_sim.pc.PC, margin: int) -> int:
        # reaction: add Int to a failed check or save it would turn into a success
        mod: int = self.pc.data.get("spell_mod", 0)
        if self.flash_uses and self.reaction_free() and -margin <= mod:
            self.flash_uses -= 1
            self.use_reaction()
            return mod
        return 0

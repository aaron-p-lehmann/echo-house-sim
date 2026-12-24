"""Artificer (2014 / Tasha's): Flash of Genius."""

import golem.golem_sim.features.feature


class Artificer(golem.golem_sim.features.feature.Feature):
    """The artificer's Flash of Genius."""
    def __init__(self, fight, pc):
        super().__init__(fight, pc)
        pool = pc.data.get("pools", {}).get("flash_of_genius", {})
        self.flash_uses = pool.get("size", 0) if pc.has("flash_of_genius") else 0

    def help_check(self, ally, margin):
        # reaction: add Int to a failed check or save it would turn into a success
        mod = self.pc.data.get("spell_mod", 0)
        if self.flash_uses and self.reaction_free() and -margin <= mod:
            self.flash_uses -= 1
            self.use_reaction()
            return mod
        return 0

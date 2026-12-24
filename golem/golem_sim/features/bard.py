"""Bard (2014): Countercharm. (Bardic Inspiration is given by the support moves; its die grows by
level in the character file.)"""

from . import Feature


class Bard(Feature):
    """The bard's Countercharm."""
    def ground_action(self):
        # Countercharm: the action, while an ally is frightened; lasts until the start of her next
        # turn
        f, pc = self.f, self.pc
        if self.on("countercharm", "countercharm") and any(
            p.frightened and p.up and p is not pc for p in f.pcs
        ):
            f.countercharm_by = pc
            self.log(f"  {pc.name} performs a Countercharm: allies have advantage against fear")
            return True
        return False

    def fear_adv(self, ally):
        return self.f.countercharm_by is self.pc and self.pc.up

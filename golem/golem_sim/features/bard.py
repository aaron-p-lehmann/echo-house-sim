"""Bard (2014): Countercharm. (Bardic Inspiration is given by the support moves; its die grows by
level in the character file.)"""

import golem.golem_sim.pc
import golem.golem_sim.features.feature


class Bard(golem.golem_sim.features.feature.Feature):
    """The bard's Countercharm."""
    def ground_action(self) -> bool:
        # Countercharm: the action, while an ally is frightened; lasts until the start of her next
        # turn
        fight, pc = self.fight, self.pc
        if self.on("countercharm", "countercharm") and any(
            ally.frightened and ally.up and ally is not pc for ally in fight.pcs
        ):
            fight.countercharm_by = pc
            self.log(f"  {pc.name} performs a Countercharm: allies have advantage against fear")
            return True
        return False

    def fear_adv(self, ally: golem.golem_sim.pc.PC) -> bool:
        return self.fight.countercharm_by is self.pc and self.pc.up

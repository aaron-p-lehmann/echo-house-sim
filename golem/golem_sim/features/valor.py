"""College of Valor: Combat Inspiration (used on AC). Extra Attack is in common.py."""

import golem.golem_sim.pc
import golem.golem_sim.features.feature
import golem.golem_sim.dice


class Valor(golem.golem_sim.features.feature.Feature):
    """The College of Valor's Combat Inspiration, used on AC."""
    def on_inspire(self, target: golem.golem_sim.pc.PC) -> None:
        target.inspired_valor = self.on("combat_inspiration")

    def turn_aside(self, ally: golem.golem_sim.pc.PC, margin: int) -> int:
        # an ally holding this bard's die spends it on AC when it could turn the hit
        if ally.inspired and ally.inspired_valor and 0 <= margin < int(ally.inspired.split("d")[1]):
            bonus = golem.golem_sim.dice.roll(self.fight.rng, ally.inspired)
            ally.inspired = None
            self.log(f"  {ally.name} spends Combat Inspiration: +{bonus} AC")
            return margin - bonus
        return margin

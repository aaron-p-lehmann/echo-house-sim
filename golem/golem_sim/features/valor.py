"""College of Valor: Combat Inspiration (used on AC). Extra Attack is in common.py."""

from .feature import Feature
from ..dice import roll


class Valor(Feature):
    """The College of Valor's Combat Inspiration, used on AC."""
    def on_inspire(self, target):
        target.inspired_valor = self.on("combat_inspiration")

    def turn_aside(self, ally, margin):
        # an ally holding this bard's die spends it on AC when it could turn the hit
        if ally.inspired and ally.inspired_valor and 0 <= margin < int(ally.inspired.split("d")[1]):
            bonus = roll(self.fight.rng, ally.inspired)
            ally.inspired = None
            self.log(f"  {ally.name} spends Combat Inspiration: +{bonus} AC")
            return margin - bonus
        return margin

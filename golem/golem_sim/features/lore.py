"""College of Lore: Cutting Words."""

from .feature import Feature
from ..dice import roll


class Lore(Feature):
    """The College of Lore's Cutting Words."""
    def turn_aside(self, ally, margin):
        # reaction: spend Bardic Inspiration, roll it off the golem's attack roll when it could turn
        # a hit
        fight, pc = self.fight, self.pc
        die = pc.data["inspiration_die"]
        if (
            0 <= margin < int(die.split("d")[1])
            and self.on("cutting_words", "cutting_words")
            and pc.bi_uses
            and self.reaction_free()
        ):
            pc.bi_uses -= 1
            self.use_reaction()
            cut = roll(fight.rng, die)
            self.log(f"  {pc.name} uses Cutting Words: -{cut} ({pc.bi_uses} left)")
            return margin - cut
        return margin

"""College of Lore: Cutting Words."""

import golem.golem_sim.pc
import golem.golem_sim.features.feature
import golem.golem_sim.dice


class Lore(golem.golem_sim.features.feature.Feature):
    """The College of Lore's Cutting Words."""
    def turn_aside(self, ally: golem.golem_sim.pc.PC, margin: int) -> int:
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
            cut = golem.golem_sim.dice.roll(fight.rng, die)
            self.log(f"  {pc.name} uses Cutting Words: -{cut} ({pc.bi_uses} left)")
            return margin - cut
        return margin

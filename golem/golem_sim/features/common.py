"""Features anyone can have: Extra Attack, and the Shield spell."""

import golem.golem_sim.pc
import golem.golem_sim.features.feature
import lib.settings


class Common(golem.golem_sim.features.feature.Feature):
    """Features anyone can have: Extra Attack, and the Shield spell."""
    def attacks(self, weapon: lib.settings.JsonObject) -> int | None:
        # Extra Attack (monk, paladin, Valor, Battle Smith): two weapon attacks, not with cantrips
        return 2 if self.on("extra_attack") and not weapon.get("cantrip") else None

    def turn_aside(self, ally: golem.golem_sim.pc.PC, margin: int) -> int:
        # Shield (reaction, a slot): +5 AC; the sim counts it for this attack only
        pc = self.pc
        shield_ready = (
            ally is pc
            and "shield" in pc.data.get("spells_always", [])
            and pc.strategy["shield"]
            and pc.slots
        )
        if (
            shield_ready
            and self.fight.can_cast(pc)
            and self.fight.spare_slot(pc)
            and self.reaction_free()
            and 0 <= margin < 5
        ):
            pc.spend_slot()
            self.use_reaction()
            self.log(f"  {pc.name} casts Shield (+5 AC)")
            return margin - 5
        return margin

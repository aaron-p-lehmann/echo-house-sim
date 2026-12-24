"""Oath of Vengeance: Vow of Enmity, Hunter's Mark."""

import golem.golem_sim.features.feature
import golem.golem_sim.dice
import lib.settings


class Vengeance(golem.golem_sim.features.feature.Feature):
    """The Oath of Vengeance's Vow of Enmity and Hunter's Mark."""
    vow = False

    def turn_start(self) -> bool:
        fight, pc = self.fight, self.pc
        if self.on("vow_of_enmity", "vow_of_enmity") and not self.vow and not fight.bonus_used:
            # bonus action, 1 minute: longer than any fight here
            self.vow = fight.bonus_used = True
            self.log(f"  {pc.name} swears a Vow of Enmity against the golem (advantage on attacks)")
        else:
            # the oath spell, a bonus action (spellcasting.py)
            fight.hunters_mark(pc)
        return False

    def attack_mod(self, weapon: lib.settings.JsonObject, target: str) -> tuple[int, int]:
        return 0, (1 if self.vow and self.fight.golem_part(target) else 0)

    def on_hit(self, weapon: lib.settings.JsonObject, target: str, crit: bool) -> tuple[int, int]:
        if self.pc.conc == "hunters_mark" and not golem.golem_sim.features.feature.is_spell(weapon):
            return golem.golem_sim.dice.damage(self.fight.rng, "1d6", 0, crit), 0
        return 0, 0

"""Paladin (2014): Divine Smite, Aura of Protection, Aura of Courage. (Lay on Hands is a heal; see
the moves.)"""

import golem.golem_sim.pc
import golem.golem_sim.features.feature
import golem.golem_sim.dice
import lib.settings


class Paladin(golem.golem_sim.features.feature.Feature):
    """The paladin's Divine Smite, Aura of Protection and Aura of Courage."""
    def smite_dice(self) -> int:
        """Divine Smite on a melee hit -> the number of d8s (0 = none). 2014: a slot, no bonus
        action, 2d8 + 1d8 per slot level above 1st (max 5d8); 2024: a bonus action, one free a
        day."""
        fight, pc = self.fight, self.pc
        bonus_action = pc.data.get("smite_bonus_action", True)
        if "divine_smite" not in pc.data.get("spells", []) or (bonus_action and fight.bonus_used):
            return 0
        if pc.free_smite:
            pc.free_smite -= 1
            level = 1
        else:
            if not fight.spare_slot(pc):
                return 0
            level = pc.spend_slot()
            if not level:
                return 0
        if bonus_action:
            fight.bonus_used = True
        return min(5, 1 + level)

    def on_hit(self, weapon: lib.settings.JsonObject, target: str, crit: bool) -> tuple[int, int]:
        if weapon is not self.pc.data.get("melee") or target == "body":
            return 0, 0
        dice = self.smite_dice()
        if not dice:
            return 0, 0
        extra = golem.golem_sim.dice.damage(self.fight.rng, f"{dice}d8", 0, crit)
        self.log(f"  {self.pc.name} smites (+{extra})")
        return 0, extra

    def save_bonus(self, ally: golem.golem_sim.pc.PC) -> int:
        # Aura of Protection: Cha mod to the saves of anyone within 10 ft while he's conscious
        if self.on("aura_of_protection") and self.pc.up and self.fight.close(self.pc, ally):
            bonus: int = self.pc.data.get("spell_mod", 0)
            return bonus
        return 0

    def fear_immune(self, ally: golem.golem_sim.pc.PC) -> bool:
        # Aura of Courage: no one within 10 ft can be frightened
        return self.on("aura_of_courage") and self.pc.up and self.fight.close(self.pc, ally)

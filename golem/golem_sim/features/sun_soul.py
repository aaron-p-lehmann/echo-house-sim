"""Way of the Sun Soul: Radiant Sun Bolt's bonus-action volley, Searing Arc Strike. (The Sun Bolt
itself is Thun's ranged attack in his character file.)"""

import golem.golem_sim.features.feature
import golem.golem_sim.dice
import lib.settings


class SunSoul(golem.golem_sim.features.feature.Feature):
    """The Way of the Sun Soul's Radiant Sun Bolt volley and Searing Arc Strike."""
    def after_attack(self, weapon: lib.settings.JsonObject, target: str, melee: bool) -> bool:
        fight, pc = self.fight, self.pc
        if fight.bonus_used or not pc.ki:
            return False
        if (
            not melee
            and weapon.get("name") == "Radiant Sun Bolt"
            and pc.strategy["sun_bolt_bonus"]
            and fight.target_hp(target) > 0
        ):
            fight.bonus_used = True  # 1 ki: two more Sun Bolts
            pc.ki -= 1
            self.log(f"  {pc.name} spends 1 ki for two more Sun Bolts (ki left {pc.ki})")
            for _ in range(2):
                if fight.target_hp(target) > 0:
                    fight.weapon_attack(pc, weapon, target)
            return True
        if (
            self.on("searing_arc_strike", "searing_arc_strike")
            and pc.ki >= 2
            and pc.zone is None
            and pc.near
            and not pc.covered
        ):
            # 2 ki: Burning Hands at the golem's legs (its body)
            fight.bonus_used = True
            pc.ki -= 2
            dmg = golem.golem_sim.dice.roll(fight.rng, "3d6")
            saved = golem.golem_sim.dice.roll(fight.rng, "1d20") + fight.st[
                "dex_save"
            ] >= pc.data.get("ki_dc", 13)
            dmg = dmg // 2 if saved else dmg
            self.log(
                f"  {pc.name} uses Searing Arc Strike (ki left {pc.ki}): {dmg} fire"
                + (" (saved)" if saved else "")
            )
            fight.damage_target(pc, "body", 0, magic=dmg, types=("untyped", "fire"))
            return True
        return False

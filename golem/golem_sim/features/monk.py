"""Monk (2014): Martial Arts, Flurry of Blows, Step of the Wind, Slow Fall, Stunning Strike,
Evasion, Stillness of Mind, Unarmored Movement up walls."""

import golem.golem_sim.features.feature
import golem.golem_sim.dice
import lib.settings


class Monk(golem.golem_sim.features.feature.Feature):
    """The monk's features: Martial Arts, Flurry of Blows, Step of the Wind, Slow Fall, Stunning
    Strike, Evasion, Stillness of Mind and Unarmored Movement."""
    def clear_condition(self) -> bool:
        pc = self.pc
        if pc.frightened and self.on("stillness_of_mind", "stillness_of_mind"):
            pc.frightened = False  # the action ends it
            self.log(f"  {pc.name} uses Stillness of Mind: no longer frightened")
            return True
        return False

    def extra_move(self, needed: int, move: int, base: int) -> int:
        # Step of the Wind: 1 ki to Dash as a bonus action when the climb needs it
        pc = self.pc
        if needed > move // 15 and pc.strategy["ki_dash"] and pc.ki:
            pc.ki -= 1
            self.log(f"  {pc.name} uses Step of the Wind to Dash (ki left {pc.ki})")
            return base
        return 0

    def after_attack(self, weapon: lib.settings.JsonObject, target: str, melee: bool) -> bool:
        # Martial Arts: an unarmed strike as a bonus action; Flurry of Blows (1 ki) on the body
        fight, pc = self.fight, self.pc
        if not (melee and "bonus_attack" in pc.data and fight.target_hp(target) > 0):
            return False
        fight.bonus_used = True
        flurry = pc.ki and (target == "body" or fight.rules["allow_flurry_on_seals"])
        if flurry:
            pc.ki -= 1
            self.log(f"  {pc.name} uses Flurry of Blows (ki left {pc.ki})")
        for _ in range(2 if flurry else 1):
            if fight.target_hp(target) > 0:
                fight.weapon_attack(pc, pc.data["bonus_attack"], target)
        return True

    def after_hit(self, weapon: lib.settings.JsonObject, target: str) -> None:
        # Stunning Strike: after a melee weapon hit on the golem's body once every seal is broken, 1
        # ki: Con save or stunned until the end of the monk's next turn (Joseph: punching a seal,
        # covering or the crystal doesn't stun it)
        fight, pc = self.fight, self.pc
        melee = weapon is pc.data.get("melee") or weapon is pc.data.get("bonus_attack")
        if not (
            melee
            and self.on("stunning_strike", "stunning_strike")
            and pc.ki
            and not fight.golem_stunned
            and target == "body"
            and not any(hp > 0 for hp in fight.seals.values())
        ):
            return
        pc.ki -= 1
        total = golem.golem_sim.dice.roll(fight.rng, "1d20") + fight.st["con_save"]
        dc = pc.data.get("ki_dc", 13)
        self.log(
            f"  {pc.name} uses Stunning Strike (ki left {pc.ki}): golem's Con save {total} vs DC"
            f" {dc}"
        )
        if total < dc and not fight.legendary_resist("Stunning Strike"):
            fight.golem_stunned, fight.stun_fresh = pc, True
            self.log("  THE GOLEM IS STUNNED until the end of " + pc.name + "'s next turn")

    def fall_damage(self, dmg: int) -> int:
        # Slow Fall: reaction, 5 x monk level
        pc = self.pc
        if self.on("slow_fall") and self.reaction_free():
            self.use_reaction()
            cut: int = 5 * pc.data.get("level", 2)
            self.log(f"  {pc.name} uses Slow Fall (-{cut})")
            return max(0, dmg - cut)
        return dmg

    def dex_half(self, dmg: int, saved: bool) -> int | None:
        # Evasion: none on a save, half on a failure
        if self.on("evasion") and not self.pc.paralyzed:
            return 0 if saved else dmg // 2
        return None

    def no_climb_fall(self) -> bool:
        # Unarmored Movement (9): moves along vertical surfaces without falling (Joseph: still rolls
        # to climb, a miss by 5 or more just spends the movement)
        return self.on("vertical_movement")

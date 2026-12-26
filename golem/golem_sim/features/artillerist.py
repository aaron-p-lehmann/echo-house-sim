"""Artillerist: Eldritch Cannon (Force Ballista or Protector), Explosive Cannon. Shield is in
common.py."""

import golem.golem_sim.features.feature
import golem.golem_sim.dice


class Artillerist(golem.golem_sim.features.feature.Feature):
    """The artillerist's Eldritch Cannon (Force Ballista or Protector) and Explosive Cannon."""
    cannon: str | None = None

    def turn_start(self) -> bool:
        pc = self.pc
        if (
            self.on("eldritch_cannon")
            and pc.strategy["cannon"]
            and self.cannon is None
            and pc.zone is None
        ):
            self.cannon = pc.strategy["cannon"]  # the action, free once a day
            self.log(f"  {pc.name} builds an Eldritch Cannon ({self.cannon})")
            return True
        return False

    def turn_end(self) -> None:
        fight, pc = self.fight, self.pc
        if not self.cannon or fight.bonus_used:
            return
        fight.bonus_used = True  # the bonus action fires it
        # temp HP to him and whoever stands with him
        if self.cannon == "protector":
            amt = golem.golem_sim.dice.roll(fight.rng, "1d8") + pc.data["spell_mod"]
            for ally in [
                friend
                for friend in fight.pcs
                if friend.up and (friend is pc or fight.together(friend, pc))
            ]:
                ally.temp = max(ally.temp, amt)
            self.log(f"  {pc.name}'s cannon (Protector) gives {amt} temp HP to those near it")
            return
        target = fight.pick_target(pc)
        if fight.target_hp(target) <= 0:
            return
        dice = "3d8" if self.on("explosive_cannon") else "2d8"  # Explosive Cannon: +1d8
        weapon = {
            "name": "Force Ballista",
            "hit": pc.data["spell_dc"] - 8,
            "dmg": dice,
            "type": "force",
            "magic": True,
        }
        fight.weapon_attack(pc, weapon, target)

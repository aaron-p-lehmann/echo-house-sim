"""Oath of Devotion: Sacred Weapon."""

from .feature import Feature, is_spell


class Devotion(Feature):
    """The Oath of Devotion's Sacred Weapon."""
    sacred = False

    def turn_start(self):
        # Channel Divinity, the action, 1 minute: +Cha to weapon attack rolls
        pc = self.pc
        if self.on("sacred_weapon", "sacred_weapon") and not self.sacred and pc.zone is None:
            self.sacred = True
            self.log(
                f"  {pc.name} channels Sacred Weapon (+{pc.data['spell_mod']} to weapon attacks)"
            )
            return True
        return False

    def attack_mod(self, weapon, target):
        return (self.pc.data["spell_mod"] if self.sacred and not is_spell(weapon) else 0), 0

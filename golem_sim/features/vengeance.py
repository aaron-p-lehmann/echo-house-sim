"""Oath of Vengeance: Vow of Enmity, Hunter's Mark."""
from . import Feature, is_spell
from ..dice import damage


class Vengeance(Feature):
    vow = False

    def turn_start(self):
        f, pc = self.f, self.pc
        if self.on("vow_of_enmity", "vow_of_enmity") and not self.vow and not f.bonus_used:
            self.vow = f.bonus_used = True                 # bonus action, 1 minute: longer than any fight here
            self.log(f"  {pc.name} swears a Vow of Enmity against the golem (advantage on attacks)")
        elif ("hunters_mark" in pc.d.get("spells_always", []) and pc.s["hunters_mark"] and not pc.conc
              and pc.slots and not f.bonus_used and f.can_cast(pc) and f.spare_slot(pc)):
            pc.spend_slot()
            pc.conc, f.bonus_used = "Hunter's Mark", True
            self.log(f"  {pc.name} casts Hunter's Mark on the golem (+1d6 on weapon hits)")
        return False

    def attack_mod(self, weapon, target):
        return 0, (1 if self.vow and self.f.golem_part(target) else 0)

    def on_hit(self, weapon, target, crit):
        if self.pc.conc == "Hunter's Mark" and not is_spell(weapon):
            return damage(self.f.rng, "1d6", 0, crit), 0
        return 0, 0

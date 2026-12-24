"""Artillerist: Eldritch Cannon (Force Ballista or Protector), Explosive Cannon. Shield is in
common.py."""

from . import Feature
from ..dice import roll


class Artillerist(Feature):
    """The artillerist's Eldritch Cannon (Force Ballista or Protector) and Explosive Cannon."""
    cannon = None

    def turn_start(self):
        pc = self.pc
        if (
            self.on("eldritch_cannon")
            and pc.s["cannon"]
            and self.cannon is None
            and pc.zone is None
        ):
            self.cannon = pc.s["cannon"]  # the action, free once a day
            self.log(f"  {pc.name} builds an Eldritch Cannon ({self.cannon})")
            return True
        return False

    def turn_end(self):
        f, pc = self.f, self.pc
        if not self.cannon or f.bonus_used:
            return
        f.bonus_used = True  # the bonus action fires it
        # temp HP to him and whoever stands with him
        if self.cannon == "protector":
            amt = roll(f.rng, "1d8") + pc.d["spell_mod"]
            for p in [q for q in f.pcs if q.up and (q is pc or f.together(q, pc))]:
                p.temp = max(p.temp, amt)
            self.log(f"  {pc.name}'s cannon (Protector) gives {amt} temp HP to those near it")
            return
        target = f.pick_target(pc)
        if f.target_hp(target) <= 0:
            return
        dice = "3d8" if self.on("explosive_cannon") else "2d8"  # Explosive Cannon: +1d8
        weapon = {"name": "Force Ballista", "hit": pc.d["spell_dc"] - 8, "dmg": dice, "magic": True}
        f.weapon_attack(pc, weapon, target)

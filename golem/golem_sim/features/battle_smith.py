"""Battle Smith: Steel Defender (Force-Empowered Rend, Deflect Attack), Arcane Jolt. Extra Attack
and Shield are in common.py."""

from . import Feature
from ..dice import damage


class BattleSmith(Feature):
    """The Battle Smith's Steel Defender and Arcane Jolt."""
    def __init__(self, fight, pc):
        super().__init__(fight, pc)
        self.defender_hp = (
            2 + pc.d.get("spell_mod", 0) + 5 * pc.d.get("level", 2)
            if pc.has("steel_defender")
            else 0
        )
        self.defender_round = 0  # the round its reaction was last used
        self.jolts = pc.d.get("spell_mod", 0) if pc.has("arcane_jolt") else 0
        self.jolt_turn = None  # Arcane Jolt: once a turn

    def defender_ready(self):
        return self.on("steel_defender", "steel_defender") and self.defender_hp > 0

    def turn_end(self):
        # bonus action: Force-Empowered Rend at the legs: the knee seal if there is one, else the
        # body
        f, pc = self.f, self.pc
        if f.bonus_used or not self.defender_ready():
            return
        f.bonus_used = True
        target = "knee" if f.seals.get("knee", 0) > 0 and not f.rules["stake"] else "body"
        weapon = {
            "name": "Steel Defender's Rend",
            "hit": pc.d["spell_dc"] - 8,
            "dmg": f"1d8+{pc.d['proficiency_bonus']}",
            "magic": True,
            "defender": True,
        }
        f.weapon_attack(pc, weapon, target)

    def on_hit(self, weapon, target, crit):
        # Arcane Jolt: +2d6 force on a hit with a magic weapon or the defender, once a turn
        f, pc = self.f, self.pc
        if (
            self.on("arcane_jolt", "arcane_jolt")
            and self.jolts
            and self.jolt_turn != f.turn_id
            and (weapon.get("magic_weapon") or weapon.get("defender"))
        ):
            self.jolts -= 1
            self.jolt_turn = f.turn_id
            extra = damage(f.rng, "2d6", 0, crit)
            self.log(f"  {pc.name} adds an Arcane Jolt ({self.jolts} left)")
            return 0, extra
        return 0, 0

    def before_golem_attack(self, ally):
        # Deflect Attack: disadvantage on one attack a round at someone in the sword's reach (where
        # it stands)
        f = self.f
        if (
            ally.zone is None
            and ally.near
            and not ally.covered
            and self.defender_ready()
            and self.pc.up
            and self.defender_round != f.round
        ):
            self.defender_round = f.round
            self.log(
                f"  {self.pc.name}'s steel defender deflects the attack on {ally.name}"
                " (disadvantage)"
            )
            return -1
        return 0

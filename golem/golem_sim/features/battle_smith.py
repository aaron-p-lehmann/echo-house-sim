"""Battle Smith: Steel Defender (Force-Empowered Rend, Deflect Attack), Arcane Jolt. Extra Attack
and Shield are in common.py."""

import typing

import golem.golem_sim.pc
import golem.golem_sim.features.feature
import golem.golem_sim.dice
import lib.settings

if typing.TYPE_CHECKING:
    import golem.golem_sim.fight


class BattleSmith(golem.golem_sim.features.feature.Feature):
    """The Battle Smith's Steel Defender and Arcane Jolt."""
    def __init__(self, fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC) -> None:
        super().__init__(fight, pc)
        self.defender_hp: int = (
            2 + pc.data.get("spell_mod", 0) + 5 * pc.data.get("level", 2)
            if pc.has("steel_defender")
            else 0
        )
        self.defender_round = 0  # the round its reaction was last used
        self.jolts: int = pc.data.get("spell_mod", 0) if pc.has("arcane_jolt") else 0
        self.jolt_turn: int | None = None  # Arcane Jolt: once a turn

    def defender_ready(self) -> bool:
        return self.on("steel_defender", "steel_defender") and self.defender_hp > 0

    def turn_end(self) -> None:
        # bonus action: Force-Empowered Rend at the legs: the knee seal if there is one, else the
        # body
        fight, pc = self.fight, self.pc
        if fight.bonus_used or not self.defender_ready():
            return
        fight.bonus_used = True
        target = "knee" if fight.seals.get("knee", 0) > 0 and not fight.rules["stake"] else "body"
        weapon = {
            "name": "Steel Defender's Rend",
            "hit": pc.data["spell_dc"] - 8,
            "dmg": f"1d8+{pc.data['proficiency_bonus']}",
            "type": "force",
            "magic": True,
            "defender": True,
        }
        fight.weapon_attack(pc, weapon, target)

    def on_hit(self, weapon: lib.settings.JsonObject, target: str, crit: bool) -> tuple[int, int]:
        # Arcane Jolt: +2d6 force on a hit with a magic weapon or the defender, once a turn
        fight, pc = self.fight, self.pc
        if (
            self.on("arcane_jolt", "arcane_jolt")
            and self.jolts
            and self.jolt_turn != fight.turn_id
            and (weapon.get("magic_weapon") or weapon.get("defender"))
        ):
            self.jolts -= 1
            self.jolt_turn = fight.turn_id
            extra = golem.golem_sim.dice.damage(fight.rng, "2d6", 0, crit)
            self.log(f"  {pc.name} adds an Arcane Jolt ({self.jolts} left)")
            return 0, extra
        return 0, 0

    def before_golem_attack(self, ally: golem.golem_sim.pc.PC) -> int:
        # Deflect Attack: disadvantage on one attack a round at someone in the sword's reach (where
        # it stands)
        fight = self.fight
        in_reach = ally.zone is None and ally.near and not ally.covered
        if (
            in_reach
            and self.defender_ready()
            and self.pc.up
            and self.defender_round != fight.round
        ):
            self.defender_round = fight.round
            self.log(
                f"  {self.pc.name}'s steel defender deflects the attack on {ally.name}"
                " (disadvantage)"
            )
            return -1
        return 0

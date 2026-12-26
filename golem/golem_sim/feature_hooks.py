"""Where the fight asks the characters' feature plugins (golem_sim/features/) for help. Part of
Fight."""

import abc

import golem.golem_sim.dice
import golem.golem_sim.fight_base
import golem.golem_sim.pc
import golem.golem_sim.features.feature
import golem.golem_sim.features.feature_list
import lib.events
import lib.settings


# abstract: one part of Fight, which the other parts complete
class FeatureMixin(golem.golem_sim.fight_base.FightBase, metaclass=abc.ABCMeta):
    """Fight's calls to the characters' feature plugins: a character's own features, and help or
    reactions from anyone."""
    def add_features(self) -> None:
        for pc in self.pcs:
            pc.feats = golem.golem_sim.features.feature_list.features_for(self.as_fight(), pc)

    def feature[FeatureKind: golem.golem_sim.features.feature.Feature](
        self, pc: golem.golem_sim.pc.PC, kind: type[FeatureKind]
    ) -> FeatureKind:
        # pc's plugin of this class (tests and reports)
        return next(ft for ft in pc.feats if isinstance(ft, kind))

    def everyone(self) -> list[golem.golem_sim.features.feature.Feature]:
        return [ft for pc in self.pcs for ft in pc.feats]

    def golem_part(self, target: str) -> bool:
        return target in ("body", "crystal", "knee") or target in self.seals

    # ---------- the character's own ----------
    def first(self, pc: golem.golem_sim.pc.PC, hook: str, *args: object) -> bool:
        # the first plugin of pc's that does it -> True
        return any(getattr(ft, hook)(*args) for ft in pc.feats)

    def checkless(self, pc: golem.golem_sim.pc.PC, landing: bool = False) -> bool:
        # no climb check for this move? A flyer crosses zones freely but lands on the seal with a
        # check, since the golem dodges about (Joseph)
        flies = pc.data["fly"] and self.rules["flyers_fly_to_seals"] and not landing
        return (
            pc.strategy["checkless_climb"]
            or "spider_climb" in pc.fx
            or self.first(pc, "checkless")
            or flies
        )

    def dex_half(self, pc: golem.golem_sim.pc.PC, dmg: int, saved: bool) -> int:
        # damage from a Dex save for half -> what pc takes (Evasion changes it)
        for ft in pc.feats:
            taken = ft.dex_half(dmg, saved)
            if taken is not None:
                return taken
        return dmg // 2 if saved else dmg

    # ---------- help from anyone ----------
    def aura_bonus(self, pc: golem.golem_sim.pc.PC) -> int:
        return max([ft.save_bonus(pc) for ft in self.everyone()] or [0])

    def fear_immune(self, pc: golem.golem_sim.pc.PC) -> bool:
        return any(ft.fear_immune(pc) for ft in self.everyone())

    def fear_adv(self, pc: golem.golem_sim.pc.PC) -> bool:
        return any(ft.fear_adv(pc) for ft in self.everyone())

    def before_golem_attack(self, target: golem.golem_sim.pc.PC) -> int:
        for ft in self.everyone():
            adv_change = ft.before_golem_attack(target)
            if adv_change:
                return adv_change
        return 0

    def turn_aside(self, target: golem.golem_sim.pc.PC, margin: int) -> bool:
        # a hit by `margin` over AC: reactions that can make it miss -> still a hit?
        for ft in self.everyone():
            margin = ft.turn_aside(target, margin)
            if margin < 0:
                return False
        return True

    def golem_attack(
        self, target: golem.golem_sim.pc.PC, weapon: lib.settings.JsonObject, adv: int, label: str
    ) -> tuple[bool, bool]:
        """The golem's attack roll at target, with Bane and everyone's reactions -> (hit, crit)."""
        bane = self.bane_d4()
        adv = max(-1, min(1, adv + self.before_golem_attack(target)))
        ac = self.ac(target)
        hit, crit, nat = golem.golem_sim.dice.attack(self.rng, weapon["hit"] - bane, ac, adv)
        total = nat + weapon["hit"] - bane
        self.log(
            f"  {label} at {target.name}: {nat}+{weapon['hit']}{f'-{bane} bane' if bane else ''}"
            f" vs AC {ac} -> {'CRIT' if crit else 'hit' if hit else 'miss'}"
        )
        if hit and not crit:
            hit = self.turn_aside(target, total - ac)
        if hit:
            # the damage comes after, from the attack's own code: a change to it listens for
            # "damage"
            target.publish("hit", {"attacker": self.monster, "weapon": label, "crit": crit})
        return hit, crit

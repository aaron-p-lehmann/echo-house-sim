"""Where the fight asks the characters' feature plugins (golem_sim/features/) for help. Part of
Fight."""

import golem.golem_sim.dice
import golem.golem_sim.features.feature_list


class FeatureMixin:
    """Fight's calls to the characters' feature plugins: a character's own features, and help or
    reactions from anyone."""
    def add_features(self):
        for pc in self.pcs:
            pc.feats = golem.golem_sim.features.feature_list.features_for(self, pc)

    def feature(self, pc, kind):
        # pc's plugin of this class (tests and reports)
        return next(ft for ft in pc.feats if isinstance(ft, kind))

    def everyone(self):
        return [ft for pc in self.pcs for ft in pc.feats]

    def golem_part(self, target):
        return target in ("body", "crystal", "knee") or target in self.seals

    # ---------- the character's own ----------
    def first(self, pc, hook, *args):
        # the first plugin of pc's that does it -> True
        return any(getattr(ft, hook)(*args) for ft in pc.feats)

    def checkless(self, pc, landing=False):
        # no climb check for this move? A flyer crosses zones freely but lands on the seal with a
        # check, since the golem dodges about (Joseph)
        flies = pc.data["fly"] and self.rules["flyers_fly_to_seals"] and not landing
        return (
            pc.strategy["checkless_climb"]
            or "spider_climb" in pc.fx
            or self.first(pc, "checkless")
            or flies
        )

    def dex_half(self, pc, dmg, saved):
        # damage from a Dex save for half -> what pc takes (Evasion changes it)
        for ft in pc.feats:
            taken = ft.dex_half(dmg, saved)
            if taken is not None:
                return taken
        return dmg // 2 if saved else dmg

    # ---------- help from anyone ----------
    def aura_bonus(self, pc):
        return max([ft.save_bonus(pc) for ft in self.everyone()] or [0])

    def fear_immune(self, pc):
        return any(ft.fear_immune(pc) for ft in self.everyone())

    def fear_adv(self, pc):
        return any(ft.fear_adv(pc) for ft in self.everyone())

    def before_golem_attack(self, target):
        for ft in self.everyone():
            adv_change = ft.before_golem_attack(target)
            if adv_change:
                return adv_change
        return 0

    def turn_aside(self, target, margin):
        # a hit by `margin` over AC: reactions that can make it miss -> still a hit?
        for ft in self.everyone():
            margin = ft.turn_aside(target, margin)
            if margin < 0:
                return False
        return True

    def golem_attack(self, target, weapon, adv, label):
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
        return hit, crit

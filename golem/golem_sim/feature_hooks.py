"""Where the fight asks the characters' feature plugins (golem_sim/features/) for help. Part of
Fight."""

from .dice import attack
from .features import features_for


class FeatureMixin:
    """Fight's calls to the characters' feature plugins: a character's own features, and help or
    reactions from anyone."""
    def add_features(self):
        for p in self.pcs:
            p.feats = features_for(self, p)

    def feature(self, pc, kind):
        # pc's plugin of this class (tests and reports)
        return next(ft for ft in pc.feats if isinstance(ft, kind))

    def everyone(self):
        return [ft for p in self.pcs for ft in p.feats]

    def golem_part(self, target):
        return target in ("body", "crystal", "knee") or target in self.seals

    # ---------- the character's own ----------
    def first(self, pc, hook, *args):
        # the first plugin of pc's that does it -> True
        return any(getattr(ft, hook)(*args) for ft in pc.feats)

    def checkless(self, pc, landing=False):
        # no climb check for this move? A flyer crosses zones freely but lands on the seal with a
        # check, since the golem dodges about (Joseph)
        flies = pc.d["fly"] and self.rules["flyers_fly_to_seals"] and not landing
        return (
            pc.s["checkless_climb"]
            or "spider_climb" in pc.fx
            or self.first(pc, "checkless")
            or flies
        )

    def dex_half(self, pc, dmg, saved):
        # damage from a Dex save for half -> what pc takes (Evasion changes it)
        for ft in pc.feats:
            v = ft.dex_half(dmg, saved)
            if v is not None:
                return v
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
            d = ft.before_golem_attack(target)
            if d:
                return d
        return 0

    def turn_aside(self, target, margin):
        # a hit by `margin` over AC: reactions that can make it miss -> still a hit?
        for ft in self.everyone():
            margin = ft.turn_aside(target, margin)
            if margin < 0:
                return False
        return True

    def golem_attack(self, target, w, adv, label):
        """The golem's attack roll at target, with Bane and everyone's reactions -> (hit, crit)."""
        b = self.bane_d4()
        adv = max(-1, min(1, adv + self.before_golem_attack(target)))
        ac = self.ac(target)
        hit, crit, nat = attack(self.rng, w["hit"] - b, ac, adv)
        total = nat + w["hit"] - b
        self.log(
            f"  {label} at {target.name}: {nat}+{w['hit']}{f'-{b} bane' if b else ''} vs AC {ac} ->"
            f" {'CRIT' if crit else 'hit' if hit else 'miss'}"
        )
        if hit and not crit:
            hit = self.turn_aside(target, total - ac)
        return hit, crit

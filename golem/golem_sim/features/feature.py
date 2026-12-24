"""The base plugin class, Feature, whose hooks the package docstring lists, and is_spell."""


# Accepted until Joseph's refactor (PR #14): one method per hook, by design
# pylint: disable-next=too-many-public-methods
class Feature:
    """The base plugin for one character's features: every hook changes nothing until a subclass
    overrides it."""

    # Each hook takes what a plugin's own version needs; these do-nothing versions use none of it.
    # pylint: disable=unused-argument

    def __init__(self, fight, pc):
        self.fight, self.pc = fight, pc

    def on(self, feature, switch=None):
        # pc has the feature and (if named) its strategy switch is on
        return self.pc.has(feature) and (switch is None or self.pc.strategy[switch])

    def log(self, msg):
        self.fight.log(msg)

    def reaction_free(self):
        return self.pc.up and self.pc.reaction_round != self.fight.round

    def use_reaction(self):
        self.pc.reaction_round = self.fight.round

    # own hooks
    def clear_condition(self):
        return False

    def turn_start(self):
        return False

    def turn_end(self):
        pass

    def extra_move(self, needed, move, base):
        return 0

    def attacks(self, weapon):
        return None

    def attack_mod(self, weapon, target):
        return 0, 0

    def on_hit(self, weapon, target, crit):
        return 0, 0

    def after_hit(self, weapon, target):
        pass

    def after_attack(self, weapon, target, melee):
        return False

    def fall_damage(self, dmg):
        return dmg

    def dex_half(self, dmg, saved):
        return None

    def checkless(self):
        return False

    def no_climb_fall(self):
        return False

    def on_inspire(self, target):
        pass

    def ground_action(self):
        return False

    # hooks for anyone
    def save_bonus(self, ally):
        return 0

    def fear_immune(self, ally):
        return False

    def fear_adv(self, ally):
        return False

    def help_check(self, ally, margin):
        return 0

    def before_golem_attack(self, ally):
        return 0

    def turn_aside(self, ally, margin):
        return margin


def is_spell(weapon):
    return bool(weapon.get("magic") or weapon.get("cantrip"))

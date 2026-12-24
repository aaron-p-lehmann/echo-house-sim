"""Class and subclass features as plugins (RULES.md sections 15-16).

Each character gets one plugin for every entry in FEATURES that matches them: "common" (everyone),
their class (data "class") and their subclass (data "subclass"). A plugin overrides only the hooks
it needs; the fight calls every plugin's hook at that moment. Adding a subclass = one file here plus
one line in FEATURES.

Hooks for the plugin's own character (self.pc):
    clear_condition()            start of turn: True if it spent the turn ending a condition
                                 (Stillness of Mind)
    turn_start()                 before the role's turn: True if it took the action (Sacred Weapon,
                                 the cannon)
    turn_end()                   after the turn, with the bonus action if still free (cannon, steel
                                 defender)
    extra_move(needed, move, base) -> extra feet of movement this turn (Step of the Wind)
    attacks(weapon)              -> attacks in the Attack action, or None (Extra Attack)
    attack_mod(weapon, target)   -> (to-hit bonus, advantage) (Sacred Weapon, Vow of Enmity)
    on_hit(weapon, target, crit) -> (extra physical, extra magic) (smite, Hunter's Mark, Arcane
    Jolt)
    after_hit(weapon, target)    after a hit has been dealt (Stunning Strike)
    after_attack(weapon, target, melee) -> True if it used the bonus action (Martial Arts, Sun
    Bolts)
    fall_damage(dmg)             -> dmg (Slow Fall)
    dex_half(dmg, saved)         -> damage, or None for the usual half (Evasion)
    checkless()                  -> True if they climb the golem with no checks
    no_climb_fall()              -> True if a climb check missed by 5+ doesn't make them fall
                                 (vertical movement)
    on_inspire(target)           after giving Bardic Inspiration (Combat Inspiration)
    ground_action()              -> True if it took the ground character's action (Countercharm)
Hooks that help anyone (`ally`), from wherever the plugin's character is:
    save_bonus(ally)             -> bonus on ally's saves (Aura of Protection)
    fear_immune(ally)            -> True if ally can't be frightened (Aura of Courage)
    fear_adv(ally)               -> True if ally has advantage on saves against fear (Countercharm)
    help_check(ally, margin)     -> bonus added to ally's failed check, using a reaction (Flash of
                                 Genius)
    before_golem_attack(ally)    -> -1 to impose disadvantage on the golem's attack (Deflect Attack)
    turn_aside(ally, margin)     -> the hit's new margin over AC; below 0 = a miss (Cutting Words,
                                 Shield)
"""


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


from .common import Common  # noqa: E402
from .monk import Monk  # noqa: E402
from .sun_soul import SunSoul  # noqa: E402
from .paladin import Paladin  # noqa: E402
from .devotion import Devotion  # noqa: E402
from .vengeance import Vengeance  # noqa: E402
from .bard import Bard  # noqa: E402
from .lore import Lore  # noqa: E402
from .valor import Valor  # noqa: E402
from .artificer import Artificer  # noqa: E402
from .artillerist import Artillerist  # noqa: E402
from .battle_smith import BattleSmith  # noqa: E402
from .sorcerer import Sorcerer  # noqa: E402

# subclass plugins come before their class's, so a subclass's bonus action (Sun Bolts) wins the
# choice
FEATURES = {
    "sun_soul": SunSoul,
    "devotion": Devotion,
    "vengeance": Vengeance,
    "lore": Lore,
    "valor": Valor,
    "artillerist": Artillerist,
    "battle_smith": BattleSmith,
    "monk": Monk,
    "paladin": Paladin,
    "bard": Bard,
    "artificer": Artificer,
    "sorcerer": Sorcerer,
}


def features_for(fight, pc):
    # pc -> their plugins: subclass, class, then common
    names = [pc.data.get("subclass"), pc.data.get("class")]
    return [FEATURES[name](fight, pc) for name in names if name in FEATURES] + [Common(fight, pc)]

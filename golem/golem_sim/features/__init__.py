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

from .common import Common
from .monk import Monk
from .sun_soul import SunSoul
from .paladin import Paladin
from .devotion import Devotion
from .vengeance import Vengeance
from .bard import Bard
from .lore import Lore
from .valor import Valor
from .artificer import Artificer
from .artillerist import Artillerist
from .battle_smith import BattleSmith
from .sorcerer import Sorcerer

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

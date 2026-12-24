"""Which feature plugin each class and subclass gets (FEATURES), and features_for(), which builds
a character's plugins. The hooks a plugin can override are listed in this package's __init__.py."""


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

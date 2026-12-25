"""Which feature plugin each class and subclass gets (FEATURES), and features_for(), which builds
a character's plugins. The hooks a plugin can override are listed in this package's __init__.py."""


import typing

import golem.golem_sim.pc
import golem.golem_sim.features.feature
import golem.golem_sim.features.common
import golem.golem_sim.features.monk
import golem.golem_sim.features.sun_soul
import golem.golem_sim.features.paladin
import golem.golem_sim.features.devotion
import golem.golem_sim.features.vengeance
import golem.golem_sim.features.bard
import golem.golem_sim.features.lore
import golem.golem_sim.features.valor
import golem.golem_sim.features.artificer
import golem.golem_sim.features.artillerist
import golem.golem_sim.features.battle_smith
import golem.golem_sim.features.sorcerer

if typing.TYPE_CHECKING:
    import golem.golem_sim.fight

# subclass plugins come before their class's, so a subclass's bonus action (Sun Bolts) wins the
# choice
FEATURES: dict[str, type[golem.golem_sim.features.feature.Feature]] = {
    "sun_soul": golem.golem_sim.features.sun_soul.SunSoul,
    "devotion": golem.golem_sim.features.devotion.Devotion,
    "vengeance": golem.golem_sim.features.vengeance.Vengeance,
    "lore": golem.golem_sim.features.lore.Lore,
    "valor": golem.golem_sim.features.valor.Valor,
    "artillerist": golem.golem_sim.features.artillerist.Artillerist,
    "battle_smith": golem.golem_sim.features.battle_smith.BattleSmith,
    "monk": golem.golem_sim.features.monk.Monk,
    "paladin": golem.golem_sim.features.paladin.Paladin,
    "bard": golem.golem_sim.features.bard.Bard,
    "artificer": golem.golem_sim.features.artificer.Artificer,
    "sorcerer": golem.golem_sim.features.sorcerer.Sorcerer,
}


def features_for(
    fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC
) -> list[golem.golem_sim.features.feature.Feature]:
    # pc -> their plugins: subclass, class, then common
    names = [pc.data.get("subclass"), pc.data.get("class")]
    return [FEATURES[name](fight, pc) for name in names if name in FEATURES] + [
        golem.golem_sim.features.common.Common(fight, pc)
    ]

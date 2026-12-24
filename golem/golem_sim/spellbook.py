"""Spell loadouts from a character's tactics (RULES.md section 19).

CATALOG holds the spells the sim can play that matter against the golem (2014 PHB, Tasha's
artificer): each one's level, the classes that can learn it, and its tactic. Spells the golem shrugs
off (charm, psychic damage, Hold Person) aren't here. TACTICS ranks each tactic's spells by their
worth against the golem.

loadout(): from level 3 on (level 2 is the real character sheets), a caster's known or prepared
spells are the useful ones from their choices file, then the best spells of their first tactic they
can cast, then the next tactic's, until their class's limit is full. Spells their subclass always
has don't count.
"""

import typing

import lib.settings


class Spell(typing.TypedDict):
    """One CATALOG entry: the spell's level, the classes that can learn it, and its tactic."""
    level: int
    classes: list[str]
    tactic: str


CATALOG: dict[str, Spell] = {
    # heal
    "healing_word": {"level": 1, "classes": ["bard", "druid"], "tactic": "heal"},
    "cure_wounds": {
        "level": 1,
        "classes": ["bard", "druid", "paladin", "artificer"],
        "tactic": "heal",
    },
    "aura_of_vitality": {"level": 3, "classes": ["paladin"], "tactic": "heal"},
    # bards: Magical Secrets
    "mass_healing_word": {"level": 3, "classes": ["cleric"], "tactic": "heal"},
    "mass_cure_wounds": {"level": 5, "classes": ["bard", "druid"], "tactic": "heal"},
    # support
    "haste": {"level": 3, "classes": ["artificer", "sorcerer"], "tactic": "support"},
    "spider_climb": {"level": 2, "classes": ["artificer", "sorcerer"], "tactic": "support"},
    "aid": {"level": 2, "classes": ["paladin", "artificer"], "tactic": "support"},
    "bless": {"level": 1, "classes": ["paladin"], "tactic": "support"},
    "enhance_ability": {
        "level": 2,
        "classes": ["bard", "druid", "artificer", "sorcerer"],
        "tactic": "support",
    },
    "heroism": {"level": 1, "classes": ["bard", "paladin"], "tactic": "support"},
    "longstrider": {"level": 1, "classes": ["bard", "druid", "artificer"], "tactic": "support"},
    "shield_of_faith": {"level": 1, "classes": ["paladin"], "tactic": "support"},
    "feather_fall": {"level": 1, "classes": ["bard", "artificer", "sorcerer"], "tactic": "support"},
    # debuff
    "faerie_fire": {"level": 1, "classes": ["bard", "druid", "artificer"], "tactic": "debuff"},
    "slow": {"level": 3, "classes": ["bard", "sorcerer"], "tactic": "debuff"},
    "bane": {"level": 1, "classes": ["bard"], "tactic": "debuff"},
    # attack
    "shatter": {"level": 2, "classes": ["bard", "sorcerer"], "tactic": "attack"},
    "divine_favor": {"level": 1, "classes": ["paladin"], "tactic": "attack"},
    "thunderwave": {"level": 1, "classes": ["bard", "druid", "sorcerer"], "tactic": "attack"},
}
TACTICS = {
    tactic: [spell for spell, info in CATALOG.items() if info["tactic"] == tactic]
    for tactic in ("heal", "support", "debuff", "attack")
}

# default tactics for each role, when a character has no "tactics" of their own
ROLE_TACTICS = {
    "attack": ["attack", "support", "heal", "debuff"],
    "seals": ["attack", "support", "heal", "debuff"],
    "body": ["attack", "support", "heal", "debuff"],
    "spot": ["attack", "support", "heal", "debuff"],
    "support": ["support", "heal", "debuff", "attack"],
    "heal": ["heal", "support", "debuff", "attack"],
    "debuff": ["debuff", "support", "heal", "attack"],
    "climb": ["support", "heal", "attack", "debuff"],
}


def limit(data: lib.settings.JsonObject) -> int:
    """How many spells the class knows or prepares at this level."""
    lvl, mod = data.get("level", 2), data.get("spell_mod", 0)
    by_class: dict[str | None, int] = {
        "bard": data.get("spells_known", 0) + 2 * secrets(data),
        "paladin": max(1, mod + lvl // 2),
        "artificer": max(1, mod + lvl // 2),
        "druid": max(1, mod + lvl),
        "sorcerer": data.get("spells_known", 0),
    }
    return by_class.get(data.get("class"), 0)


def secrets(data: lib.settings.JsonObject) -> int:
    # Magical Secrets: two spells from any class (Lore at 6, every bard at 10)
    features = data.get("features", {})
    return bool(features.get("additional_magical_secrets")) + bool(features.get("magical_secrets"))


def loadout(data: lib.settings.JsonObject, tactics: list[str]) -> list[str]:
    """Character data + tactics -> their spell list (class features in "spells" are kept)."""
    always = set(data.get("spells_always", []))
    # Lay on Hands, Divine Smite, ...
    keep = [spell for spell in data.get("spells", []) if spell not in CATALOG]
    top = max(
        (int(level) for level, count in data.get("slot_levels", {}).items() if count), default=0
    )
    picks = {"secret": 2 * secrets(data)}  # Magical Secrets picks left

    def castable(spell: str) -> bool:
        if CATALOG[spell]["level"] > top:
            return False
        if data.get("class") in CATALOG[spell]["classes"]:
            return True
        if picks["secret"]:  # take it with Magical Secrets
            picks["secret"] -= 1
            return True
        return False

    chosen = [
        spell
        for spell, on in data.get("choices", {}).get("spells", {}).items()
        if on and spell in CATALOG and spell not in always
    ]
    for tactic in tactics:
        for spell in TACTICS.get(tactic, []):
            if len(chosen) >= limit(data):
                break
            if spell not in chosen and spell not in always and castable(spell):
                chosen.append(spell)
    return keep + chosen[: max(limit(data), 0)] + sorted(always)

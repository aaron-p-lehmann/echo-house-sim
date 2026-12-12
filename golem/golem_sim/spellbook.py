"""Spell loadouts from a character's tactics (RULES.md section 19).

CATALOG holds the spells the sim can play that matter against the golem (2014 PHB, Tasha's artificer):
each one's level, the classes that can learn it, and its tactic. Spells the golem shrugs off (charm,
psychic damage, Hold Person) aren't here. TACTICS ranks each tactic's spells by their worth against the golem.

loadout(): from level 3 on (level 2 is the real character sheets), a caster's known or prepared spells are
the useful ones from their choices file, then the best spells of their first tactic they can cast, then the
next tactic's, until their class's limit is full. Spells their subclass always has don't count.
"""
CATALOG = {
    # heal
    "healing_word":     {"level": 1, "classes": ["bard", "druid"], "tactic": "heal"},
    "cure_wounds":      {"level": 1, "classes": ["bard", "druid", "paladin", "artificer"], "tactic": "heal"},
    "aura_of_vitality": {"level": 3, "classes": ["paladin"], "tactic": "heal"},
    "mass_healing_word": {"level": 3, "classes": ["cleric"], "tactic": "heal"},   # bards: Magical Secrets
    "mass_cure_wounds": {"level": 5, "classes": ["bard", "druid"], "tactic": "heal"},
    # support
    "haste":            {"level": 3, "classes": ["artificer", "sorcerer"], "tactic": "support"},
    "spider_climb":     {"level": 2, "classes": ["artificer", "sorcerer"], "tactic": "support"},
    "aid":              {"level": 2, "classes": ["paladin", "artificer"], "tactic": "support"},
    "bless":            {"level": 1, "classes": ["paladin"], "tactic": "support"},
    "enhance_ability":  {"level": 2, "classes": ["bard", "druid", "artificer", "sorcerer"], "tactic": "support"},
    "heroism":          {"level": 1, "classes": ["bard", "paladin"], "tactic": "support"},
    "longstrider":      {"level": 1, "classes": ["bard", "druid", "artificer"], "tactic": "support"},
    "shield_of_faith":  {"level": 1, "classes": ["paladin"], "tactic": "support"},
    "feather_fall":     {"level": 1, "classes": ["bard", "artificer", "sorcerer"], "tactic": "support"},
    # debuff
    "faerie_fire":      {"level": 1, "classes": ["bard", "druid", "artificer"], "tactic": "debuff"},
    "slow":             {"level": 3, "classes": ["bard", "sorcerer"], "tactic": "debuff"},
    "bane":             {"level": 1, "classes": ["bard"], "tactic": "debuff"},
    # attack
    "shatter":          {"level": 2, "classes": ["bard", "sorcerer"], "tactic": "attack"},
    "divine_favor":     {"level": 1, "classes": ["paladin"], "tactic": "attack"},
    "thunderwave":      {"level": 1, "classes": ["bard", "druid", "sorcerer"], "tactic": "attack"},
}
TACTICS = {t: [s for s, v in CATALOG.items() if v["tactic"] == t] for t in ("heal", "support", "debuff", "attack")}

# default tactics for each role, when a character has no "tactics" of their own
ROLE_TACTICS = {
    "attack": ["attack", "support", "heal", "debuff"], "seals": ["attack", "support", "heal", "debuff"],
    "body": ["attack", "support", "heal", "debuff"], "spot": ["attack", "support", "heal", "debuff"],
    "support": ["support", "heal", "debuff", "attack"], "heal": ["heal", "support", "debuff", "attack"],
    "debuff": ["debuff", "support", "heal", "attack"], "climb": ["support", "heal", "attack", "debuff"],
}


def limit(d):
    # how many spells the class knows or prepares at this level
    lvl, mod = d.get("level", 2), d.get("spell_mod", 0)
    return {"bard": d.get("spells_known", 0) + 2 * secrets(d), "paladin": max(1, mod + lvl // 2),
            "artificer": max(1, mod + lvl // 2), "druid": max(1, mod + lvl),
            "sorcerer": d.get("spells_known", 0)}.get(d.get("class"), 0)


def secrets(d):
    # Magical Secrets: two spells from any class (Lore at 6, every bard at 10)
    f = d.get("features", {})
    return bool(f.get("additional_magical_secrets")) + bool(f.get("magical_secrets"))


def loadout(d, tactics):
    # character data + tactics -> their spell list (class features in "spells" are kept)
    always = set(d.get("spells_always", []))
    keep = [s for s in d.get("spells", []) if s not in CATALOG]           # Lay on Hands, Divine Smite, ...
    top = max((int(k) for k, v in d.get("slot_levels", {}).items() if v), default=0)
    picks = {"secret": 2 * secrets(d)}                 # Magical Secrets picks left

    def castable(s):
        if CATALOG[s]["level"] > top:
            return False
        if d.get("class") in CATALOG[s]["classes"]:
            return True
        if picks["secret"]:                            # take it with Magical Secrets
            picks["secret"] -= 1
            return True
        return False
    chosen = [s for s, on in d.get("choices", {}).get("spells", {}).items()
              if on and s in CATALOG and s not in always]
    for t in tactics:
        for s in TACTICS.get(t, []):
            if len(chosen) >= limit(d):
                break
            if s not in chosen and s not in always and castable(s):
                chosen.append(s)
    return keep + chosen[:max(limit(d), 0)] + sorted(always)

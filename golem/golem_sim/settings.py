"""The golem's body (zones, heights, seals) and how a fight reads its settings. The settings are in
lib/configs: fights/golem.defaults.json holds the golem's shared rules, the same in every fight
(Joseph: fights stay as similar as possible), and each smash's file (fights/golem_<smash>) only
what's its own. Rules and their sources: RULES.md. What each setting means: CONFIG.md."""


import lib.settings
import lib.statblock

# ---------- the golem's body ----------
# climbing zones (RULES §0 Q1, TG zone table)
ZONES = ["Legs", "Torso", "Shoulders", "Palm", "Blade", "Head"]
PARENT = {
    "Legs": None,
    "Torso": "Legs",
    "Shoulders": "Torso",
    "Head": "Shoulders",
    "Palm": "Shoulders",
    "Blade": "Palm",
}
# feet (Q6)
HEIGHT = {"Head": 35, "Legs": 10, "Torso": 20, "Shoulders": 30, "Palm": 25, "Blade": 30}
# J: no falling across the body
CATCH = {
    "Head": ["Shoulders", "Torso", "Legs"],
    "Blade": ["Legs"],
    "Palm": ["Legs"],
    "Shoulders": ["Torso", "Legs"],
    "Torso": ["Legs"],
    "Legs": [],
}
SEAL_ZONE = {
    "knee": "Legs",
    "shoulder": "Shoulders",
    "palm": "Palm",
    "forehead": "Head",
    "back": "Torso",
    "chest": "Torso",
}  # lower back and chest share the torso zone
# out of melee reach from the ground
HIGH = ("shoulder", "palm", "forehead", "back", "chest", "crystal")
HIDDEN_FROM_COVER = ("back",)  # the golem's body blocks the shot from under the ceiling (Joseph)
# parts that move willingly: swing, swat, walking (Joseph)
BB_TRIGGERS = ("crystal", "palm", "knee", "body")

# ---------- a fight's settings ----------
# Every setting is in lib/configs (Joseph, Dec 25, issue #30): the golem in
# monsters/crystal_golem.*, each smash in fights/golem_*.defaults.json (on fights/golem.*), and a
# character's strategy in strategies/golem.*. What each setting does: CONFIG.md.
MONSTER = "monsters/crystal_golem"
POPPET = "monsters/wicker_poppet"
STRATEGY = "strategies/golem"
# rules.retreat_heals_left takes a number or one of these
RETREAT_WORDS = ("fewer_than_down", "no_rescue")


def fight(
    key: str, changes: lib.settings.JsonObject | None = None, level: int = 0
) -> lib.settings.JsonObject:
    """A golem fight's settings (lib/configs/fights/<key>.defaults.json and what it inherits), as a
    plain dict, checked like any fight's (lib.settings.fight): by_level's changes for a party whose
    highest level is level, then changes on top. Raises SettingError (or SchemaError for a file
    that's missing or isn't JSON)."""
    by_level: lib.settings.JsonObject = {}
    for entry in lib.settings.fight(key).by_level:
        if entry["from_level"] <= level <= entry["to_level"]:
            by_level = lib.settings.merge(by_level, entry["changes"])
    values = lib.settings.fight(key, lib.settings.merge(by_level, changes or {})).as_dict()
    low = values["rules"]["retreat_heals_left"]
    if isinstance(low, str) and low not in RETREAT_WORDS:
        raise lib.settings.SettingError(
            "rules.retreat_heals_left",
            low,
            "should be a number or one of: " + ", ".join(RETREAT_WORDS),
        )
    golem_entry(values)
    mutation_settings(values)  # checks the poppet, a monster
    return values


def golem_entry(fight_settings: lib.settings.JsonObject) -> lib.settings.JsonObject:
    """The golem in a golem fight's settings: its one group's one monster ("inherits" and what the
    fight changes). Raises SettingError when the groups hold anything else."""
    groups = fight_settings["groups"]
    if len(groups) != 1 or len(groups[0]["monsters"]) != 1:
        raise lib.settings.SettingError(
            "groups", groups, "should be one group holding one monster, the golem"
        )
    entry: lib.settings.JsonObject = groups[0]["monsters"][0]["monster"]
    if MONSTER not in lib.settings.monster_of(entry, "golem")[1]:
        raise lib.settings.SettingError(
            "groups[0].monsters[0].monster", entry, f"should inherit {MONSTER!r}: the golem"
        )
    return entry


def golem_numbers(entry: lib.settings.JsonObject) -> lib.settings.JsonObject:
    """The golem's numbers as the fight uses them (Fight.st), from a fight's golem (golem_entry:
    "inherits" and what the fight changes): its own settings, and what its stat block says (DC,
    AC, initiative, saves, legendary actions, Broadsword and Crystal Bolt; no Crystal Bolt action:
    no bolt)."""
    block = lib.settings.monster_of(entry, "golem")[0].as_dict()
    own = set(lib.settings.load_schema(lib.settings.schema_file(MONSTER))["properties"])
    own -= set(lib.settings.load_schema(lib.settings.schema_file("monster"))["properties"])
    names = {action["name"] for action in block["actions"]}
    return {
        **{key: block[key] for key in sorted(own - {"save_dc"})},
        "dc": block["save_dc"],  # shake-off, swat, sweep, quake
        "body_ac": block["ac"],
        "initiative": lib.statblock.save(block, "dex"),
        "legendary_pool": block["legendary"]["count"],
        "broadsword": lib.statblock.weapon(block, "Broadsword"),
        "bolt": (
            lib.statblock.weapon(block, "Crystal Bolt") if "Crystal Bolt" in names else None
        ),
        "con_save": lib.statblock.save(block, "con"),  # vs Stunning Strike (CON 20)
        "dex_save": lib.statblock.save(block, "dex"),  # vs Searing Arc Strike (DEX 6)
        "wis_save": lib.statblock.save(block, "wis"),  # vs Slow (WIS 7)
    }


def mutation_settings(fight_settings: lib.settings.JsonObject) -> lib.settings.JsonObject:
    """Each mutation's settings as the fight uses them, from a fight's mutation_settings: the
    poppets' with their poppet's numbers in place of the monster (poppet_numbers)."""
    out = dict(fight_settings["mutation_settings"])
    poppets = dict(out["poppets"])
    out["poppets"] = {**poppets, **poppet_numbers(poppets.pop("poppet"))}
    del out["poppets"]["poppet"]
    return out


def poppet_numbers(entry: lib.settings.JsonObject) -> lib.settings.JsonObject:
    """A poppet's numbers as the poppets use them, from its monster ("inherits" and what the fight
    changes): HP, AC, initiative (Dex), climbing (Str), Claws, Bite, and its own settings. Raises
    SettingError if it isn't a wicker poppet."""
    try:
        block, kinds = lib.settings.monster_of(entry, "poppet")
    except lib.settings.SettingError as error:
        raise lib.settings.SettingError(
            f"mutation_settings.poppets.poppet.{error.setting}", error.value, error.why
        ) from None
    if POPPET not in kinds:
        raise lib.settings.SettingError(
            "mutation_settings.poppets.poppet", entry, f"should inherit {POPPET!r}"
        )
    values = block.as_dict()
    own = set(lib.settings.load_schema(lib.settings.schema_file(POPPET))["properties"])
    own -= set(lib.settings.load_schema(lib.settings.schema_file("monster"))["properties"])
    return {
        **{key: values[key] for key in sorted(own)},
        "hp": values["hp"],
        "ac": values["ac"],
        "initiative": lib.statblock.save(values, "dex"),  # one roll for all of them
        "climb_bonus": lib.statblock.save(values, "str"),
        "claws": lib.statblock.weapon(values, "Claws"),
        "bite": lib.statblock.weapon(values, "Bite"),
    }


def strategy(name: str, changes: lib.settings.JsonObject | None = None) -> lib.settings.JsonObject:
    """A character's strategy (strategies/golem.defaults.json with changes, the scenario's for
    them) as a plain dict, checked. A bad one raises SettingError naming the character."""
    try:
        settings = lib.settings.checked({"inherits": STRATEGY}, changes, where=STRATEGY)[0]
    except lib.settings.SettingError as error:
        raise lib.settings.SettingError(
            f"strategies.{name}.{error.setting}", error.value, error.why
        ) from None
    return settings.as_dict()


def lineage(zone: str | None) -> list[str | None]:
    # zone name (or None = ground) -> [None, "Legs", ..., zone]
    return [None] if zone is None else lineage(PARENT[zone]) + [zone]


def route(start: int | None, end: int | None) -> list[int | None]:
    # zone indices (None = ground) -> list of zone indices to step through, ending at end
    la = lineage(None if start is None else ZONES[start])
    lb = lineage(None if end is None else ZONES[end])
    shared = 0
    while shared < min(len(la), len(lb)) and la[shared] == lb[shared]:
        shared += 1
    steps = la[shared - 1:-1][::-1] + lb[shared:]  # up to the common zone, then down to end
    return [None if zone is None else ZONES.index(zone) for zone in steps]

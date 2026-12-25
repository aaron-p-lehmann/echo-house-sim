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
STRATEGY = "strategies/golem"
# rules.retreat_heals_left takes a number or one of these
RETREAT_WORDS = ("fewer_than_down", "no_rescue")


def fight(
    key: str, changes: lib.settings.JsonObject | None = None, level: int = 0
) -> lib.settings.JsonObject:
    """A golem fight's settings (lib/configs/fights/<key>.defaults.json and what it inherits), as a
    plain dict, checked: by_level's changes for a party whose highest level is level, then changes
    on top. Raises SettingError (or SchemaError for a file that's missing or isn't JSON)."""
    where = f"fights/{key}"
    values, schema_name, _ = lib.settings.build({"inherits": where}, where=where)
    schema = lib.settings.load_schema(lib.settings.schema_file(schema_name))
    settings = lib.settings.Settings(values, schema)
    for entry in settings.by_level:
        if entry["from_level"] <= level <= entry["to_level"]:
            settings = lib.settings.Settings(settings.as_dict(), schema, entry["changes"])
    values = lib.settings.Settings(settings.as_dict(), schema, changes).as_dict()
    low = values["rules"]["retreat_heals_left"]
    if isinstance(low, str) and low not in RETREAT_WORDS:
        raise lib.settings.SettingError(
            "rules.retreat_heals_left",
            low,
            "should be a number or one of: " + ", ".join(RETREAT_WORDS),
        )
    return values


def golem_numbers(golem_entry: lib.settings.JsonObject) -> lib.settings.JsonObject:
    """The golem's numbers as the fight uses them (Fight.st), from a fight's golem (a monster
    object: "inherits" and what the fight changes): its own settings, and what its stat block says
    (DC, AC, initiative, saves, legendary actions, Broadsword and Crystal Bolt; no Crystal Bolt
    action: no bolt)."""
    block = lib.settings.monster_of(golem_entry, "golem")[0].as_dict()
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

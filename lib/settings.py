"""Checked settings for the sims: a Settings object built from a plain dict (read from JSON or
anything else) and checked against a schema. A bad value raises SettingError, which names the
setting, the value and what's allowed.

    s = Settings({"ac": 13, "hp": 48}, SCHEMA)     s.ac -> 13      s.as_dict() -> {"ac": 13, "hp":
    48}

A schema uses a small part of JSON Schema, so the real JSON Schema tools could read it later:
    {"type": "object", "properties": {"ac": {"type": "integer", "minimum": 1, "description": "..."},
    ...}}
The keywords, where each goes and what values it takes are in lib/README.md, "Schema keywords".
Every setting listed in "properties" must be given (the defaults file gives them all), and no others
(Joseph, Dec 24: every schema field is required; what a thing lacks gets a value that means none,
like 0 or empty text).

A schema file can start from another (Joseph, Dec 23): "inherits": "monster" at its top gives it
every setting of lib/configs/monster.schema.json, and its own "properties" add to them ("inherits":
"" at the root). It's built the same way as data (Joseph, Dec 24): the chain is read leaf first and
merged, so a setting a file gives again refines the inherited one (Joseph, Dec 23: a schema can
shadow what it inherits). The name is the other file's path under lib/configs without ".schema.json"
("monster", or "monsters/scarecrow" to build on a scarecrow). A chain of them works; a name with no
file, or a loop, raises SchemaError.

Data (Joseph, Dec 24): every data object, a defaults file or a monster in a fight, says what it
"inherits": the name of a defaults file under lib/configs without ".defaults.json"
("monsters/scarecrow"), or "" at the root. build() follows the chain from the object to the root,
reads each file, and merges each object onto the one it inherits from (functools.reduce over the
list, leaf first; merge: inside a group of settings, only what's named changes). Some object in the
chain names its "schema" (the plain monster's root names "monster", the scarecrow's file names
"monsters/scarecrow"); the one nearest the object is used, and the merged values, without "inherits"
and "schema", are checked against it. So a monster in a fight needs only "inherits" and what it
changes. A name with no file, a loop or no schema raises SchemaError. Every monster follows
monster.schema.json too, whatever its chain (monster() checks it).

Files: load(data_file, changes) builds a data file and returns the checked Settings;
load_defaults(file) builds one without checking it; load_schema(file) reads and checks a schema
file, with what it inherits. A schema that uses anything else, or a file that isn't JSON, raises
SchemaError, which names the file and where in it.
"""

import collections.abc
import functools
import json
import os
import typing

import lib.house  # lib/house.py: the rooms

# any value as read from JSON (a number, text, true or false, a list, a group or null), before
# or without a check of what it is
type JsonValue = typing.Any
# a JSON object as read from a file, before or without a check of what's in it
type JsonObject = dict[str, JsonValue]

# the defaults and schema files
CONFIGS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "configs")

KEYWORDS = {
    "type",
    "enum",
    "minimum",
    "maximum",
    "items",
    "minItems",
    "maxItems",
    "format",
    "description",
    "properties",
    "title",
    "$schema",
    "inherits",
}
TYPES = {
    "boolean": (bool,),
    "integer": (int,),
    "number": (int, float),
    "string": (str,),
    "array": (list, tuple),
    "object": (dict,),
    "null": (type(None),),
}
NAMES = {
    "boolean": "true or false",
    "integer": "a whole number",
    "number": "a number",
    "string": "text",
    "array": "a list",
    "object": "a group of settings",
    "null": "null (none)",
}


class SettingError(ValueError):
    """A setting with a value it can't have. .setting is its name (a dotted path inside lists and
    groups), .value what it was given, .why what's wrong."""

    def __init__(self, setting: str, value: object, why: str) -> None:
        self.setting, self.value, self.why = setting, value, why
        super().__init__(
            f"{setting}: {value!r} {why}" if value is not MISSING else f"{setting}: {why}"
        )


MISSING = object()


def has_type(value: object, kind: str) -> bool:
    """Whether value is of the JSON Schema type named kind ("integer", "string", "array" and so on,
    as in TYPES).

    One catch: in Python, True and False count as the whole numbers 1 and 0 (isinstance(True, int)
    is True). Without the first line, a defaults file with "hp": true would pass as hp 1. Here true
    and false are only ever "boolean".
    """
    if kind in ("integer", "number") and isinstance(value, bool):
        return False
    return isinstance(value, TYPES[kind])


def check(name: str, value: JsonValue, rule: JsonObject) -> JsonValue:
    """Raises SettingError if value breaks rule (one setting's part of a schema); returns value if
    not."""
    check_type(name, value, rule)
    if "enum" in rule and value not in rule["enum"]:
        raise SettingError(
            name, value, "should be one of: " + ", ".join(repr(choice) for choice in rule["enum"])
        )
    if has_type(value, "number"):
        check_range(name, value, rule)
    if has_type(value, "array"):
        check_items(name, value, rule)
    if (
        rule.get("format") == "uri"
        and has_type(value, "string")
        and value
        and not value.startswith(("http://", "https://"))
    ):
        raise SettingError(
            name, value, "should be a web address starting http:// or https://, or empty"
        )
    if has_type(value, "object") and "properties" in rule:
        check_all(value, rule, prefix=name + ".")
    return value


def check_type(name: str, value: JsonValue, rule: JsonObject) -> None:
    """Raises SettingError if value isn't of (one of) the rule's types."""
    kinds = rule.get("type")
    if kinds is not None:
        kinds = [kinds] if isinstance(kinds, str) else kinds
        if not any(has_type(value, kind) for kind in kinds):
            raise SettingError(
                name, value, "should be " + " or ".join(NAMES[kind] for kind in kinds)
            )


def check_range(name: str, value: JsonValue, rule: JsonObject) -> None:
    """Raises SettingError if the number value is under the rule's minimum or over its maximum."""
    if "minimum" in rule and value < rule["minimum"]:
        raise SettingError(name, value, f"is under the minimum of {rule['minimum']}")
    if "maximum" in rule and value > rule["maximum"]:
        raise SettingError(name, value, f"is over the maximum of {rule['maximum']}")


def check_items(name: str, value: JsonValue, rule: JsonObject) -> None:
    """Raises SettingError if the list value has too few or too many items, or an item breaks the
    rule's items rule."""
    if "minItems" in rule and len(value) < rule["minItems"]:
        raise SettingError(name, value, f"has fewer than {rule['minItems']} items")
    if "maxItems" in rule and len(value) > rule["maxItems"]:
        raise SettingError(name, value, f"has more than {rule['maxItems']} items")
    for index, item in enumerate(value):
        if "items" in rule:
            check(f"{name}[{index}]", item, rule["items"])


def check_all(data: JsonValue, schema: JsonObject, prefix: str = "") -> None:
    """Every setting in schema["properties"] given and good, and nothing else."""
    if not isinstance(data, dict):
        raise SettingError(prefix.rstrip(".") or "settings", data, "should be a group of settings")
    props = schema.get("properties", {})
    for key in data:
        if key not in props:
            raise SettingError(
                prefix + key,
                data[key],
                "is not a setting here; the settings are: " + ", ".join(sorted(props)),
            )
    for key, rule in props.items():
        if key in data:
            check(prefix + key, data[key], rule)
        else:
            raise SettingError(
                prefix + key, MISSING, "is missing (the defaults file gives every setting a value)"
            )


def merge(base: JsonObject, over: JsonObject) -> JsonObject:
    """base with over on top. A group of settings (a dict, like a speed or the abilities) in both is
    merged the same way, so over changes only what it names inside it; anything else (a list too) is
    replaced whole.
    """
    out = dict(base)
    for key, value in over.items():
        out[key] = (
            merge(base[key], value)
            if isinstance(value, dict) and isinstance(base.get(key), dict)
            else value
        )
    return out


class Settings:
    """One set of checked settings. Built from a plain dict and a schema; raises SettingError if any
    value is bad. changes (optional) are applied on top of data first (merge: a change to a group
    changes only what it names), so they're checked the same way."""

    def __init__(
        self, data: JsonValue, schema: JsonObject, changes: JsonObject | None = None
    ) -> None:
        if not isinstance(data, dict):
            raise SettingError("settings", data, "should be a group of settings")
        merged = merge(data, changes or {})
        check_all(merged, schema)
        self._values: JsonObject = merged
        self._schema = schema

    def __getattr__(self, key: str) -> JsonValue:
        try:
            return self.__dict__["_values"][key]
        except KeyError:
            raise AttributeError(f"no setting called {key!r}") from None

    def __getitem__(self, key: str) -> JsonValue:
        return self._values[key]

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Settings) and self._values == other._values

    def as_dict(self) -> JsonObject:
        """A plain dict of the values: what the fights that don't use Settings yet read (their
        SCENE)."""
        return dict(self._values)

    def changed(self, **changes: JsonValue) -> "Settings":
        """A new Settings with some values changed, checked again."""
        return Settings(self._values, self._schema, changes)


class SchemaError(ValueError):
    """A schema file (or a defaults file) that can't be used: not JSON, or a schema this checker
    doesn't understand."""


def _read(path: str, what: str) -> JsonValue:
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        raise SchemaError(f"{path}: no such {what} file") from None
    except json.JSONDecodeError as error:
        raise SchemaError(
            f"{path}: not JSON ({error.msg}, line {error.lineno}, column {error.colno})"
        ) from None


def check_schema(schema: JsonValue, where: str = "schema") -> JsonObject:
    """Raises SchemaError if schema uses keywords, types or values this checker doesn't
    understand."""
    if not isinstance(schema, dict):
        raise SchemaError(f"{where}: should be a JSON object")
    unknown = set(schema) - KEYWORDS
    if unknown:
        raise SchemaError(
            f"{where}: unknown keyword(s) {', '.join(sorted(unknown))}; known:"
            f" {', '.join(sorted(KEYWORDS))}"
        )
    if "inherits" in schema:
        check_inherits(schema, where)
    if "$schema" in schema and where != "schema":
        raise SchemaError(f"{where}: $schema only goes at the top of a schema file")
    for key in ("title", "description", "$schema"):
        if key in schema and not has_type(schema[key], "string"):
            raise SchemaError(f"{where}: {key} should be text")
    if "type" in schema:
        check_types(schema["type"], where)
    if "enum" in schema and not (isinstance(schema["enum"], list) and schema["enum"]):
        raise SchemaError(f"{where}: enum should be a list with at least one value")
    check_limits(schema, where)
    if "format" in schema and schema["format"] != "uri":
        raise SchemaError(f"{where}: the only format is 'uri'")
    if "items" in schema:
        check_schema(schema["items"], where + ".items")
    props = schema.get("properties", {})
    if not isinstance(props, dict):
        raise SchemaError(f"{where}: properties should be a JSON object")
    for name, rule in props.items():
        check_schema(rule, f"{where}.{name}")
    return schema


def check_types(kinds: JsonValue, where: str) -> None:
    """Raises SchemaError if kinds isn't a type's name or a list of them (TYPES)."""
    names = [kinds] if has_type(kinds, "string") else kinds
    if not (isinstance(names, list) and names and all(has_type(kind, "string") for kind in names)):
        raise SchemaError(f"{where}: type should be a type's name, or a list of them")
    for kind in names:
        if kind not in TYPES:
            raise SchemaError(f"{where}: unknown type {kind!r}; known: {', '.join(TYPES)}")


def check_inherits(schema: JsonObject, where: str) -> None:
    """Raises SchemaError if inherits is anywhere but the top of a schema file, or isn't a name."""
    if where != "schema":
        raise SchemaError(f"{where}: inherits only goes at the top of a schema file")
    if not has_type(schema["inherits"], "string"):
        raise SchemaError(f"{where}: inherits should be the name of a schema file")


def check_limits(schema: JsonObject, where: str) -> None:
    """Raises SchemaError if minimum or maximum isn't a number, or minItems or maxItems isn't a
    whole number of 0 or more."""
    for key in ("minimum", "maximum"):
        if key in schema and not has_type(schema[key], "number"):
            raise SchemaError(f"{where}: {key} should be a number")
    for key in ("minItems", "maxItems"):
        if key in schema and not (has_type(schema[key], "integer") and schema[key] >= 0):
            raise SchemaError(f"{where}: {key} should be a whole number, 0 or more")


def schema_file(name: str, folder: str | None = None) -> str:
    """The file of the schema called name ("monster" -> lib/configs/monster.schema.json)."""
    return os.path.join(folder or CONFIGS, *name.split("/")) + ".schema.json"


def load_schema(path: str, folder: str | None = None) -> JsonObject:
    """A schema file, read and checked, built the same way as data (Joseph, Dec 24): the chain of
    schema files it inherits, leaf first, each merged onto the one it inherits from. A setting a
    file gives again refines the inherited one (its own minimum, say), in the same place."""

    def checked_file(obj: JsonValue, here: str) -> JsonObject:
        try:
            return check_schema(obj)
        except SchemaError as error:
            raise SchemaError(f"{here}: {error}") from None

    objs, names = _chain(
        checked_file(_read(path, "schema"), path), folder, path, schema_file, "schema"
    )
    for name, obj in zip(names, objs[1:]):
        checked_file(obj, schema_file(name, folder))
    merged = functools.reduce(lambda child, parent: merge(parent, child), objs)
    return {key: value for key, value in merged.items() if key != "inherits"}


def defaults_file(name: str, folder: str | None = None) -> str:
    """The file of the defaults called name ("monster" -> lib/configs/monster.defaults.json)."""
    return os.path.join(folder or CONFIGS, *name.split("/")) + ".defaults.json"


# what a data object says about where it comes from, not a setting
BOOKKEEPING = ("inherits", "schema")


def _chain(
    obj: JsonValue,
    folder: str | None,
    where: str,
    file_of: collections.abc.Callable[[str, str | None], str],
    what: str,
) -> tuple[list[JsonObject], list[str]]:
    """[obj, what it inherits, ..., the root], leaf first, and the names of the files read, the same
    for data and schemas (file_of: defaults_file or schema_file). Raises SchemaError, naming where,
    for an object with no inherits, a name with no file or a loop."""
    objs: list[JsonObject] = [obj]
    names: list[str] = []
    while True:
        last = objs[-1]
        here = file_of(names[-1], folder) if names else where
        if not isinstance(last, dict):
            raise SchemaError(f"{here}: should be a JSON object")
        if not has_type(last.get("inherits"), "string"):
            raise SchemaError(
                f'{here}: inherits should be the name of a {what} file, or "" at the root'
            )
        name = last["inherits"]
        if not name: return objs, names  # noqa: E701  # pylint: disable=multiple-statements
        if name in names:
            raise SchemaError(f"{here}: inherits {name!r}, which leads back to it")
        path = file_of(name, folder)
        if not os.path.exists(path):
            raise SchemaError(f"{here}: inherits {name!r}, but there is no {path}")
        objs.append(_read(path, what))
        names.append(name)


def lineage(
    obj: JsonValue, folder: str | None = None, where: str = "settings"
) -> tuple[list[JsonObject], list[str]]:
    """[obj, the data it inherits, ..., the root], leaf first, and the names of the files read
    ("monsters/scarecrow", "monster")."""
    return _chain(obj, folder, where, defaults_file, "defaults")


def build(
    obj: JsonValue, folder: str | None = None, where: str = "settings"
) -> tuple[JsonObject, str, list[str]]:
    """obj merged onto everything it inherits, -> (values without inherits and schema, the schema's
    name, the names of the files it inherits, nearest first)."""
    objs, names = lineage(obj, folder, where)
    merged = functools.reduce(lambda child, parent: merge(parent, child), objs)
    schema = next((layer["schema"] for layer in objs if layer.get("schema")), None)
    if not schema:
        raise SchemaError(f"{where}: nothing it inherits names a schema (the root should)")
    return {key: value for key, value in merged.items() if key not in BOOKKEEPING}, schema, names


def checked(
    obj: JsonValue,
    changes: JsonObject | None = None,
    folder: str | None = None,
    where: str = "settings",
) -> tuple[Settings, list[str]]:
    """build(obj), checked against its schema, with changes on top: -> (Settings, the names of the
    files it inherits)."""
    values, schema, names = build(obj, folder, where)
    return Settings(values, load_schema(schema_file(schema, folder), folder), changes), names


def load_defaults(path: str, folder: str | None = None) -> JsonObject:
    """A data file, built with what it inherits, as a plain dict (not checked)."""
    return build(_read(path, "defaults"), folder, path)[0]


def load(path: str, changes: JsonObject | None = None, folder: str | None = None) -> Settings:
    """The checked Settings of a data file (and what it inherits), with changes (a plain dict) on
    top."""
    return checked(_read(path, "defaults"), changes, folder, path)[0]


def monster_files(key: str) -> tuple[str, str]:
    """The defaults and schema files of one monster type's settings
    (lib/configs/monsters/<key>.*.json)."""
    base = os.path.join(CONFIGS, "monsters", key)
    return base + ".defaults.json", base + ".schema.json"


def monster_schema(key: str) -> JsonObject:
    """A monster type's schema, with what it inherits (the scarecrow's inherits "monster",
    lib/configs/monster.schema.json)."""
    return load_schema(monster_files(key)[1])


def monster(key: str, changes: JsonObject | None = None) -> Settings:
    """A monster type's checked Settings: its defaults file, with changes (a plain dict) on top."""
    return monster_of(dict(changes or {}, inherits=f"monsters/{key}"))[0]


def monster_of(obj: JsonObject, where: str = "monster") -> tuple[Settings, list[str]]:
    """A monster from a data object (a fight's {"inherits": "monsters/scarecrow", "ac": 13}): its
    checked Settings, and the names of the files it inherits ("monsters/scarecrow", "monster"). Its
    stat block is checked against monster.schema.json too (Joseph, Dec 24: every monster follows
    it), so a monster's own schema can't loosen a stat block rule."""
    monster_settings, names = checked(obj, where=where)
    common = load_schema(schema_file("monster"))
    check_all(
        {
            key: value
            for key, value in monster_settings.as_dict().items()
            if key in common["properties"]
        },
        common,
    )
    return monster_settings, names


def fight_files(key: str) -> tuple[str, str]:
    """The defaults and schema files of one fight's settings (lib/configs/fights/<key>.*.json)."""
    base = os.path.join(CONFIGS, "fights", key)
    return base + ".defaults.json", base + ".schema.json"


OUTDOORS = "outdoors"  # a fight's room on open ground outside the house, sized by its area


def fight_height(fight_settings: Settings) -> int | None:
    """How many 5-ft squares of air a fight's room has, floor to the top of what it's open to, or
    None outdoors, where there's no ceiling. Raises SettingError for a room that isn't in lib/rooms,
    or an area that doesn't fit the room (Joseph, Dec 25: Iago's grave is outdoors, not placed)."""
    room, area = fight_settings.room, fight_settings.area
    if room == OUTDOORS:
        if min(area) < 1:
            raise SettingError("area", area, "should be at least 1 square each way outdoors")
        return None
    if room not in lib.house.ROOMS:
        raise SettingError("room", room, f"is not a room in lib/rooms or {OUTDOORS!r}")
    if area != [0, 0]:
        raise SettingError("area", area, f"is only for {OUTDOORS!r}: [0, 0] in a room")
    return lib.house.height(room) // 5


def fight(key: str, changes: JsonObject | None = None) -> Settings:
    """A fight's checked Settings: its defaults file (and what it inherits), with changes (a plain
    dict) on top. Each monster in its groups is built and checked as a monster too, so a bad one
    names where it is (groups[1].monsters[0].monster.ac)."""
    fight_settings = checked({"inherits": f"fights/{key}"}, changes, where=f"fights/{key}")[0]
    high = fight_height(fight_settings)
    for group_index, group in enumerate(fight_settings.groups):
        for monster_index, entry in enumerate(group["monsters"]):
            here = f"groups[{group_index}].monsters[{monster_index}]"
            pos = entry["position"]
            # z: 5-ft squares up from the floor; the Foyer and the tower span floors (Joseph, Dec
            # 24)
            offset_x, offset_y, offset_z = pos["offset"]
            if pos["from"] == "room" and min(offset_x, offset_y) < 0:
                raise SettingError(
                    here + ".position.offset",
                    pos["offset"],
                    "should be a square in the room, with no part under 0",
                )
            if high is None and offset_z < 0:
                raise SettingError(
                    here + ".position.offset",
                    pos["offset"],
                    "should have a z of 0 or more: outdoors has no ceiling",
                )
            if high is not None and not 0 <= offset_z < high:
                raise SettingError(
                    here + ".position.offset",
                    pos["offset"],
                    f"should have a z from 0 to {high - 1}: Room {fight_settings.room} is"
                    f" {high * 5} ft high",
                )
            try:
                monster_of(entry["monster"], where=here + ".monster")
            except SettingError as error:
                raise SettingError(
                    f"{here}.monster.{error.setting}", error.value, error.why
                ) from None
            except SchemaError as error:
                raise SettingError(
                    f"{here}.monster", entry["monster"], f"can't be built: {error}"
                ) from None
    return fight_settings

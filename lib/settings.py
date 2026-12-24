"""Checked settings for the sims: a Settings object built from a plain dict (read from JSON or anything else) and
checked against a schema. A bad value raises SettingError, which names the setting, the value and what's allowed.

    s = Settings({"ac": 13, "hp": 48}, SCHEMA)     s.ac -> 13      s.as_dict() -> {"ac": 13, "hp": 48}

A schema uses a small part of JSON Schema, so the real JSON Schema tools could read it later:
    {"type": "object", "properties": {"ac": {"type": "integer", "minimum": 1, "description": "..."}, ...}}
Every setting listed in "properties" must be given (the defaults file gives them all), and no others, unless the schema
has "required": a list of the settings that must be given; the rest may be left out (a stat block's optional parts).
For one setting:
    type          "boolean", "integer", "number", "string", "array", "object" or "null", or a list of them
    enum          the only values allowed
    minimum, maximum               for numbers
    items, minItems, maxItems      for arrays: what each item must be, and how many
    format "uri"  a web address (http:// or https://); an empty string means none
    description   what it's for, and Joseph's ruling (not checked)

A schema file can start from another (Joseph, Dec 23): "inherits": "monster" at its top gives it every setting of
lib/configs/monster.schema.json, and its own "properties" add to them. A setting it gives that the other file also has
takes the other's place (Joseph, Dec 23: a schema can shadow what it inherits). The name is the other file's path under
lib/configs without ".schema.json" ("monster", or "monsters/scarecrow" to build on a scarecrow). A chain of them works;
a name with no file, or a loop, raises SchemaError.

A defaults file can start from another the same way (Joseph, Dec 24): "inherits": "monster" at its top gives it every
value in lib/configs/monster.defaults.json, and a value it gives itself takes the other's place (inside a group of
settings, only the ones it names). A monster's defaults may start from those, from another monster's or from none;
whatever they start from, every monster follows monster.schema.json (monster() checks it).

Files: load(defaults_file, schema_file, changes) reads a defaults file and a schema file (JSON) and returns the
checked Settings; load_defaults(file) reads a defaults file alone, with what it inherits; load_schema(file) reads and checks a schema file alone, with what it inherits. A schema that uses anything else, or a file
that isn't JSON, raises SchemaError, which names the file and where in it."""

import json, os

CONFIGS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "configs")   # the defaults and schema files

KEYWORDS = {"type", "enum", "minimum", "maximum", "items", "minItems", "maxItems", "format", "description",
            "properties", "title", "$schema", "inherits", "required"}
TYPES = {"boolean": (bool,), "integer": (int,), "number": (int, float), "string": (str,), "array": (list, tuple),
         "object": (dict,), "null": (type(None),)}
NAMES = {"boolean": "true or false", "integer": "a whole number", "number": "a number", "string": "text",
         "array": "a list", "object": "a group of settings", "null": "null (none)"}


class SettingError(ValueError):
    """A setting with a value it can't have. .setting is its name (a dotted path inside lists and groups), .value what
    it was given, .why what's wrong."""
    def __init__(s, setting, value, why):
        s.setting, s.value, s.why = setting, value, why
        super().__init__(f"{setting}: {value!r} {why}" if value is not MISSING else f"{setting}: {why}")


MISSING = object()


def has_type(value, kind):
    """Whether value is of the JSON Schema type named kind ("integer", "string", "array" and so on, as in TYPES).

    One catch: in Python, True and False count as the whole numbers 1 and 0 (isinstance(True, int) is True). Without
    the first line, a defaults file with "hp": true would pass as hp 1. Here true and false are only ever "boolean"."""
    if kind in ("integer", "number") and isinstance(value, bool): return False
    return isinstance(value, TYPES[kind])


def check(name, value, rule):
    """Raises SettingError if value breaks rule (one setting's part of a schema); returns value if not."""
    kinds = rule.get("type")
    if kinds is not None:
        kinds = [kinds] if isinstance(kinds, str) else kinds
        if not any(has_type(value, k) for k in kinds):
            raise SettingError(name, value, "should be " + " or ".join(NAMES[k] for k in kinds))
    if "enum" in rule and value not in rule["enum"]:
        raise SettingError(name, value, "should be one of: " + ", ".join(repr(v) for v in rule["enum"]))
    if has_type(value, "number"):
        if "minimum" in rule and value < rule["minimum"]: raise SettingError(name, value, f"is under the minimum of {rule['minimum']}")
        if "maximum" in rule and value > rule["maximum"]: raise SettingError(name, value, f"is over the maximum of {rule['maximum']}")
    if has_type(value, "array"):
        if "minItems" in rule and len(value) < rule["minItems"]: raise SettingError(name, value, f"has fewer than {rule['minItems']} items")
        if "maxItems" in rule and len(value) > rule["maxItems"]: raise SettingError(name, value, f"has more than {rule['maxItems']} items")
        for i, item in enumerate(value):
            if "items" in rule: check(f"{name}[{i}]", item, rule["items"])
    if rule.get("format") == "uri" and has_type(value, "string") and value and not value.startswith(("http://", "https://")):
        raise SettingError(name, value, "should be a web address starting http:// or https://, or empty")
    if has_type(value, "object") and "properties" in rule: check_all(value, rule, prefix=name + ".")
    return value


def check_all(data, schema, prefix=""):
    """Every setting in schema["properties"] good, every required one given (all of them, without "required"), and
    nothing else."""
    if not isinstance(data, dict): raise SettingError(prefix.rstrip(".") or "settings", data, "should be a group of settings")
    props = schema.get("properties", {})
    needed = set(schema.get("required", props))
    for key in data:
        if key not in props: raise SettingError(prefix + key, data[key], "is not a setting here; the settings are: " + ", ".join(sorted(props)))
    for key, rule in props.items():
        if key in data: check(prefix + key, data[key], rule)
        elif key in needed: raise SettingError(prefix + key, MISSING, "is missing (the defaults file gives every setting a value)")


def merge(base, over):
    """base with over on top. A group of settings (a dict, like a speed or the abilities) in both is merged the same
    way, so over changes only what it names inside it; anything else (a list too) is replaced whole."""
    out = dict(base)
    for k, v in over.items():
        out[k] = merge(base[k], v) if isinstance(v, dict) and isinstance(base.get(k), dict) else v
    return out


class Settings:
    """One set of checked settings. Built from a plain dict and a schema; raises SettingError if any value is bad.
    changes (optional) are applied on top of data first (merge: a change to a group changes only what it names), so
    they're checked the same way."""
    def __init__(s, data, schema, changes=None):
        if not isinstance(data, dict): raise SettingError("settings", data, "should be a group of settings")
        merged = merge(data, changes or {})
        check_all(merged, schema)
        s._values, s._schema = merged, schema
    def __getattr__(s, key):
        try: return s.__dict__["_values"][key]
        except KeyError: raise AttributeError(f"no setting called {key!r}") from None
    def __getitem__(s, key): return s._values[key]
    def __eq__(s, other): return isinstance(other, Settings) and s._values == other._values
    def as_dict(s):
        """A plain dict of the values: what the fights that don't use Settings yet read (their SCENE)."""
        return dict(s._values)
    def changed(s, **changes):
        """A new Settings with some values changed, checked again."""
        return Settings(s._values, s._schema, changes)


class SchemaError(ValueError):
    """A schema file (or a defaults file) that can't be used: not JSON, or a schema this checker doesn't understand."""


def _read(path, what):
    try:
        with open(path, encoding="utf-8") as fh: return json.load(fh)
    except FileNotFoundError: raise SchemaError(f"{path}: no such {what} file") from None
    except json.JSONDecodeError as e: raise SchemaError(f"{path}: not JSON ({e.msg}, line {e.lineno}, column {e.colno})") from None


def check_schema(schema, where="schema"):
    """Raises SchemaError if schema uses keywords, types or values this checker doesn't understand."""
    if not isinstance(schema, dict): raise SchemaError(f"{where}: should be a JSON object")
    unknown = set(schema) - KEYWORDS
    if unknown: raise SchemaError(f"{where}: unknown keyword(s) {', '.join(sorted(unknown))}; known: {', '.join(sorted(KEYWORDS))}")
    if "inherits" in schema:
        if where != "schema": raise SchemaError(f"{where}: inherits only goes at the top of a schema file")
        if not has_type(schema["inherits"], "string") or not schema["inherits"]: raise SchemaError(f"{where}: inherits should be the name of a schema file")
    kinds = schema.get("type")
    for k in ([kinds] if isinstance(kinds, str) else kinds or []):
        if k not in TYPES: raise SchemaError(f"{where}: unknown type {k!r}; known: {', '.join(TYPES)}")
    if "enum" in schema and not isinstance(schema["enum"], list): raise SchemaError(f"{where}: enum should be a list")
    for key in ("minimum", "maximum"):
        if key in schema and not has_type(schema[key], "number"): raise SchemaError(f"{where}: {key} should be a number")
    for key in ("minItems", "maxItems"):
        if key in schema and not has_type(schema[key], "integer"): raise SchemaError(f"{where}: {key} should be a whole number")
    if "format" in schema and schema["format"] != "uri": raise SchemaError(f"{where}: the only format is 'uri'")
    if "required" in schema:
        req = schema["required"]
        if not isinstance(req, list) or not all(has_type(r, "string") for r in req): raise SchemaError(f"{where}: required should be a list of setting names")
        unknown = [r for r in req if r not in schema.get("properties", {})]
        if unknown and "inherits" not in schema: raise SchemaError(f"{where}: required names {', '.join(unknown)}, which is not in properties")
    if "items" in schema: check_schema(schema["items"], where + ".items")
    props = schema.get("properties", {})
    if not isinstance(props, dict): raise SchemaError(f"{where}: properties should be a JSON object")
    for name, rule in props.items(): check_schema(rule, f"{where}.{name}")
    return schema


def schema_file(name, folder=CONFIGS):
    """The file of the schema called name ("monster" -> lib/configs/monster.schema.json)."""
    return os.path.join(folder, *name.split("/")) + ".schema.json"


def load_schema(path, folder=CONFIGS, _from=()):
    """A schema file, read and checked, with the settings of the schema it inherits (looked up in folder) first. A setting
    the file gives again replaces the inherited one, in the same place."""
    schema = _read(path, "schema")
    try: check_schema(schema)
    except SchemaError as e: raise SchemaError(f"{path}: {e}") from None
    if "inherits" not in schema: return schema
    name = schema["inherits"]; parent_path = schema_file(name, folder)
    if os.path.abspath(parent_path) in _from + (os.path.abspath(path),):
        raise SchemaError(f"{path}: inherits {name!r}, which leads back to this file")
    if not os.path.exists(parent_path): raise SchemaError(f"{path}: inherits {name!r}, but there is no {parent_path}")
    parent = load_schema(parent_path, folder, _from + (os.path.abspath(path),))
    mine, theirs = schema.get("properties", {}), parent.get("properties", {})
    own = {k: v for k, v in schema.items() if k != "inherits"}
    merged = {**parent, **own, "properties": {**theirs, **mine}}
    if "required" in parent or "required" in schema:   # each file's required settings (all its own, without "required")
        needed = list(parent.get("required", theirs)) + [k for k in schema.get("required", mine) if k not in parent.get("required", theirs)]
        unknown = [r for r in needed if r not in merged["properties"]]
        if unknown: raise SchemaError(f"{path}: required names {', '.join(unknown)}, which is not a setting here")
        merged["required"] = needed
    return merged


def defaults_file(name, folder=CONFIGS):
    """The file of the defaults called name ("monster" -> lib/configs/monster.defaults.json)."""
    return os.path.join(folder, *name.split("/")) + ".defaults.json"


def load_defaults(path, folder=CONFIGS, _from=()):
    """A defaults file, read, as a plain dict, with the values of the defaults it inherits (looked up in folder) under
    its own: a value the file gives itself replaces the inherited one, and inside a group only what it names
    ("speed": {"walk": 25} keeps the plain monster's fly, climb, swim and burrow of 0)."""
    data = _read(path, "defaults")
    if not isinstance(data, dict): raise SchemaError(f"{path}: should be a JSON object")
    if "inherits" not in data: return data
    name = data["inherits"]
    if not has_type(name, "string") or not name: raise SchemaError(f"{path}: inherits should be the name of a defaults file")
    parent_path = defaults_file(name, folder)
    if os.path.abspath(parent_path) in _from + (os.path.abspath(path),):
        raise SchemaError(f"{path}: inherits {name!r}, which leads back to this file")
    if not os.path.exists(parent_path): raise SchemaError(f"{path}: inherits {name!r}, but there is no {parent_path}")
    parent = load_defaults(parent_path, folder, _from + (os.path.abspath(path),))
    return merge(parent, {k: v for k, v in data.items() if k != "inherits"})


def load(defaults_path, schema_path, changes=None, folder=CONFIGS):
    """The Settings from a defaults file and a schema file, with changes (a plain dict) on top. folder is where the
    defaults and schemas they inherit are."""
    return Settings(load_defaults(defaults_path, folder), load_schema(schema_path, folder), changes)


def monster_files(key):
    """The defaults and schema files of one monster type's settings (lib/configs/monsters/<key>.*.json)."""
    base = os.path.join(CONFIGS, "monsters", key)
    return base + ".defaults.json", base + ".schema.json"


def monster_schema(key):
    """A monster type's schema, with what it inherits (the scarecrow's inherits "monster", lib/configs/monster.schema.json)."""
    return load_schema(monster_files(key)[1])


def monster(key, changes=None):
    """A monster type's checked Settings: its defaults file, with a fight's changes (a plain dict) on top. Its stat block
    is checked against monster.schema.json too (Joseph, Dec 24: every monster follows it), so a monster's own schema
    can't leave out a stat block setting or loosen its rule."""
    s = Settings(load_defaults(monster_files(key)[0]), monster_schema(key), changes)
    common = load_schema(schema_file("monster"))
    check_all({k: v for k, v in s.as_dict().items() if k in common["properties"]}, common)
    return s


def fight_files(key):
    """The defaults and schema files of one fight's settings (lib/configs/fights/<key>.*.json)."""
    base = os.path.join(CONFIGS, "fights", key)
    return base + ".defaults.json", base + ".schema.json"


def fight(key, changes=None):
    """A fight's checked Settings: its defaults file, with changes (a plain dict) on top. Each monster's changes are
    checked against that monster's own schema too, so a bad one names where it is (monsters[2].changes.ac)."""
    s = Settings(load_defaults(fight_files(key)[0]), load_schema(fight_files(key)[1]), changes)
    for i, m in enumerate(s.monsters):
        if ("at" in m) == ("near" in m) or ("near" in m) != ("offset" in m):
            raise SettingError(f"monsters[{i}]", MISSING, "needs either at (a square) or near and offset, not both")
        if not os.path.exists(monster_files(m["monster"])[0]):
            raise SettingError(f"monsters[{i}].monster", m["monster"], "is not a monster with settings (lib/configs/monsters)")
        try: monster(m["monster"], m["changes"])
        except SettingError as e: raise SettingError(f"monsters[{i}].changes.{e.setting}", e.value, e.why) from None
    return s

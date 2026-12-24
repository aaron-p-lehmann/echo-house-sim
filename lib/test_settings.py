"""python3 -m pytest lib/test_settings.py   (lib/settings.py: checking values against a schema)"""
import glob, json, os
import pytest
from settings import Settings, SettingError, SchemaError, check, check_schema, load, load_defaults, load_schema

pytestmark = [pytest.mark.settings]

SCHEMA = {"type": "object", "properties": {
    "ac": {"type": "integer", "minimum": 1, "maximum": 30},
    "hp": {"type": ["integer", "null"], "minimum": 1},
    "hidden": {"type": "boolean"},
    "glare": {"type": "string", "enum": ["as now", "every turn", "out of reach", "never"]},
    "save_bonus": {"type": "number"},
    "at": {"type": "array", "items": {"type": "integer", "minimum": 0}, "minItems": 2, "maxItems": 2},
    "source": {"type": "string", "format": "uri"},
}}
GOOD = dict(ac=13, hp=48, hidden=True, glare="as now", save_bonus=0.5, at=[11, 7], source="")


# One value against one rule: (rule, value) pairs that pass, and those that fail with their message.
PASS = [
    ({"type": "integer"}, 3), ({"type": "number"}, 2.5), ({"type": "number"}, 2), ({"type": "boolean"}, False),
    ({"type": "string"}, "x"), ({"type": "null"}, None), ({"type": ["integer", "null"]}, None),
    ({"type": "array"}, [1, 2]), ({"type": "object"}, {}), ({"enum": ["a", "b"]}, "b"),
    ({"minimum": 1}, 1), ({"maximum": 5}, 5), ({"minItems": 1, "maxItems": 2}, [1, 2]),
    ({"items": {"type": "integer"}}, [1, 2]), ({"format": "uri"}, "https://www.dndbeyond.com/monsters/x"),
    ({"format": "uri"}, ""), ({"description": "anything"}, object()),
]
FAIL = [
    ({"type": "integer"}, 2.5, "x: 2.5 should be a whole number"),
    ({"type": "integer"}, True, "x: True should be a whole number"),   # True isn't 1 here
    ({"type": "number"}, "3", "x: '3' should be a number"),
    ({"type": "boolean"}, 1, "x: 1 should be true or false"),
    ({"type": "string"}, None, "x: None should be text"),
    ({"type": ["integer", "null"]}, "a", "x: 'a' should be a whole number or null (none)"),
    ({"type": "array"}, "ab", "x: 'ab' should be a list"),
    ({"type": "object"}, [], "x: [] should be a group of settings"),
    ({"enum": ["a", "b"]}, "c", "x: 'c' should be one of: 'a', 'b'"),
    ({"minimum": 1}, 0, "x: 0 is under the minimum of 1"),
    ({"maximum": 5}, 6, "x: 6 is over the maximum of 5"),
    ({"minItems": 2}, [1], "x: [1] has fewer than 2 items"),
    ({"maxItems": 1}, [1, 2], "x: [1, 2] has more than 1 items"),
    ({"items": {"type": "integer"}}, [1, "b"], "x[1]: 'b' should be a whole number"),
    ({"format": "uri"}, "dndbeyond.com", "x: 'dndbeyond.com' should be a web address starting http:// or https://, or empty"),
    ({"type": "object", "properties": {"y": {"type": "integer"}}}, {"y": "z"}, "x.y: 'z' should be a whole number"),
]


class TestCheck:
    @pytest.mark.parametrize("rule, value", PASS)
    def test_a_good_value_passes(self, rule, value):
        assert check("x", value, rule) is value
    @pytest.mark.parametrize("rule, value, message", FAIL)
    def test_a_bad_value_raises_setting_error_with_a_message(self, rule, value, message):
        with pytest.raises(SettingError) as e: check("x", value, rule)
        assert str(e.value) == message
    def test_the_error_carries_the_setting_value_and_why(self):
        with pytest.raises(SettingError) as e: check("ac", 0, {"minimum": 1})
        assert (e.value.setting, e.value.value, e.value.why) == ("ac", 0, "is under the minimum of 1")
    def test_setting_error_is_a_value_error(self):
        assert issubclass(SettingError, ValueError)


class TestObject:
    def test_built_from_a_plain_dict(self):
        s = Settings(GOOD, SCHEMA)
        assert (s.ac, s["glare"]) == (13, "as now") and s.as_dict() == GOOD
    def test_as_dict_is_a_copy(self):
        s = Settings(GOOD, SCHEMA); d = s.as_dict(); d["ac"] = 99
        assert s.ac == 13
    def test_changes_are_checked_like_the_rest(self):
        assert Settings(GOOD, SCHEMA, {"ac": 15}).ac == 15
        with pytest.raises(SettingError) as e: Settings(GOOD, SCHEMA, {"ac": 0})
        assert e.value.setting == "ac"
    def test_changed_makes_a_new_checked_copy(self):
        s = Settings(GOOD, SCHEMA); t = s.changed(hp=None)
        assert (s.hp, t.hp) == (48, None)
        with pytest.raises(SettingError): s.changed(hidden="yes")
    def test_a_missing_setting(self):
        data = dict(GOOD); del data["hp"]
        with pytest.raises(SettingError) as e: Settings(data, SCHEMA)
        assert str(e.value) == "hp: is missing (the defaults file gives every setting a value)"
    def test_an_unknown_setting(self):   # a typo shouldn't quietly do nothing
        with pytest.raises(SettingError) as e: Settings(GOOD, SCHEMA, {"acc": 13})
        assert str(e.value).startswith("acc: 13 is not a setting here; the settings are: ac, at, glare")
    def test_not_a_dict(self):
        with pytest.raises(SettingError): Settings([1, 2], SCHEMA)
    def test_unknown_name_as_an_attribute(self):
        with pytest.raises(AttributeError): Settings(GOOD, SCHEMA).speed
    def test_equal_when_the_values_are(self):
        assert Settings(GOOD, SCHEMA) == Settings(dict(GOOD), SCHEMA) and Settings(GOOD, SCHEMA) != GOOD


@pytest.fixture
def write(tmp_path):
    """write(name, data): a file in a fresh folder, JSON unless data is already text; gives its path."""
    def write(name, data):
        path = tmp_path / name
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        return str(path)
    return write


class TestFiles:
    def test_defaults_and_schema_files_make_settings(self, write):
        s = load(write("d.json", GOOD), write("s.json", SCHEMA), {"ac": 14})
        assert (s.ac, s.glare) == (14, "as now")
    def test_a_bad_default_raises_setting_error(self, write):
        with pytest.raises(SettingError) as e: load(write("d.json", dict(GOOD, ac="13")), write("s.json", SCHEMA))
        assert e.value.setting == "ac"
    def test_a_missing_file_names_it(self, tmp_path):
        path = str(tmp_path / "nope.json")
        with pytest.raises(SchemaError) as e: load_schema(path)
        assert str(e.value) == f"{path}: no such schema file"
    def test_a_file_that_isnt_json_says_where(self, write):
        path = write("s.json", '{"type": "object",\n "properties": }')
        with pytest.raises(SchemaError) as e: load_schema(path)
        assert str(e.value) == f"{path}: not JSON (Expecting value, line 2, column 16)"
    def test_a_schema_file_is_checked_and_named(self, write):
        path = write("s.json", {"properties": {"ac": {"type": "int"}}})
        with pytest.raises(SchemaError) as e: load_schema(path)
        assert str(e.value).startswith(f"{path}: schema.ac: unknown type 'int'")


# Schemas this checker can't use, and the start of what it says (the file's name comes first when it's from a file).
BAD_SCHEMAS = [
    ([], "schema: should be a JSON object"),
    ({"pattern": "^a"}, "schema: unknown keyword(s) pattern; known: "),
    ({"type": "int"}, "schema: unknown type 'int'"),
    ({"type": ["integer", "decimal"]}, "schema: unknown type 'decimal'"),
    ({"enum": "a"}, "schema: enum should be a list"),
    ({"minimum": "1"}, "schema: minimum should be a number"),
    ({"maxItems": 1.5}, "schema: maxItems should be a whole number"),
    ({"format": "email"}, "schema: the only format is 'uri'"),
    ({"items": {"type": "x"}}, "schema.items: unknown type 'x'"),
    ({"properties": []}, "schema: properties should be a JSON object"),
    ({"properties": {"ac": {"minimum": "a"}}}, "schema.ac: minimum should be a number"),
    ({"inherits": 5}, "schema: inherits should be the name of a schema file"),
    ({"inherits": ""}, "schema: inherits should be the name of a schema file"),
    ({"properties": {"ac": {"inherits": "monster"}}}, "schema.ac: inherits only goes at the top of a schema file"),
    ({"required": "ac", "properties": {"ac": {}}}, "schema: required should be a list of setting names"),
    ({"required": ["ac", "hp"], "properties": {"ac": {}}}, "schema: required names hp, which is not in properties"),
]


class TestSchemaChecks:
    def test_the_test_schema_is_fine(self):
        assert check_schema(SCHEMA) is SCHEMA
    @pytest.mark.parametrize("schema, start", BAD_SCHEMAS)
    def test_a_bad_schema(self, schema, start):
        with pytest.raises(SchemaError) as e: check_schema(schema)
        assert str(e.value).startswith(start), str(e.value)


def props(**rules): return {"type": "object", "properties": rules}
WHOLE = {"type": "integer", "minimum": 1}


class TestInherits:   # Joseph, Dec 23: the scarecrow's schema says "inherits": "monster"
    def test_it_gets_the_settings_of_the_schema_it_inherits(self, write, tmp_path):
        write("monster.schema.json", props(ac=WHOLE, hp=WHOLE))
        s = load_schema(write("scarecrow.schema.json", dict(props(hidden={"type": "boolean"}), title="Scarecrow", inherits="monster")), str(tmp_path))
        assert list(s["properties"]) == ["ac", "hp", "hidden"] and s["title"] == "Scarecrow" and "inherits" not in s
    def test_the_inherited_rules_are_checked(self, write, tmp_path):
        write("monster.schema.json", props(ac=WHOLE))
        schema = write("x.schema.json", dict(props(hidden={"type": "boolean"}), inherits="monster"))
        assert load(write("d.json", {"ac": 3, "hidden": True}), schema, folder=str(tmp_path)).ac == 3
        with pytest.raises(SettingError) as e: load(write("d.json", {"ac": 0, "hidden": True}), schema, folder=str(tmp_path))
        assert str(e.value) == "ac: 0 is under the minimum of 1"
        with pytest.raises(SettingError) as e: load(write("d.json", {"hidden": True}), schema, folder=str(tmp_path))
        assert str(e.value) == "ac: is missing (the defaults file gives every setting a value)"
    def test_a_chain(self, write, tmp_path):
        write("creature.schema.json", props(abilities={"type": "object"}))
        write("monster.schema.json", dict(props(ac=WHOLE), inherits="creature"))
        s = load_schema(write("x.schema.json", dict(props(hidden={"type": "boolean"}), inherits="monster")), str(tmp_path))
        assert list(s["properties"]) == ["abilities", "ac", "hidden"]
    def test_a_name_in_a_folder(self, write, tmp_path):
        (tmp_path / "monsters").mkdir(); write("monsters/scarecrow.schema.json", props(ac=WHOLE))
        s = load_schema(write("teddy.schema.json", dict(props(hugs=WHOLE), inherits="monsters/scarecrow")), str(tmp_path))
        assert list(s["properties"]) == ["ac", "hugs"]
    def test_a_setting_given_again_shadows_the_inherited_one(self, write, tmp_path):   # Joseph, Dec 23
        write("monster.schema.json", props(ac=WHOLE, hp=WHOLE))
        schema = write("x.schema.json", dict(props(ac={"type": "integer", "minimum": 20}, hidden={"type": "boolean"}), inherits="monster"))
        assert list(load_schema(schema, str(tmp_path))["properties"]) == ["ac", "hp", "hidden"]   # in the inherited place
        assert load(write("d.json", {"ac": 25, "hp": 5, "hidden": True}), schema, folder=str(tmp_path)).ac == 25
        with pytest.raises(SettingError) as e: load(write("d.json", {"ac": 5, "hp": 5, "hidden": True}), schema, folder=str(tmp_path))
        assert str(e.value) == "ac: 5 is under the minimum of 20"   # its own rule, not the inherited minimum of 1
    def test_a_name_with_no_file(self, write, tmp_path):
        path = write("x.schema.json", dict(props(), inherits="monstr"))
        with pytest.raises(SchemaError) as e: load_schema(path, str(tmp_path))
        assert str(e.value) == f"{path}: inherits 'monstr', but there is no {tmp_path / 'monstr.schema.json'}"
    def test_a_loop(self, write, tmp_path):
        write("a.schema.json", dict(props(), inherits="b")); path = write("b.schema.json", dict(props(), inherits="a"))
        with pytest.raises(SchemaError) as e: load_schema(path, str(tmp_path))
        assert str(e.value) == f"{tmp_path / 'a.schema.json'}: inherits 'b', which leads back to this file"
    def test_itself(self, write, tmp_path):
        path = write("a.schema.json", dict(props(), inherits="a"))
        with pytest.raises(SchemaError) as e: load_schema(path, str(tmp_path))
        assert str(e.value) == f"{path}: inherits 'a', which leads back to this file"


class TestInheritedDefaults:   # Joseph, Dec 24: a defaults file can start from another (the scarecrow's from monster.defaults.json)
    def test_it_gets_the_values_it_leaves_out(self, write, tmp_path):
        write("monster.defaults.json", {"ac": 10, "hp": 4, "languages": ""})
        d = load_defaults(write("x.defaults.json", {"inherits": "monster", "hp": 48}), str(tmp_path))
        assert d == {"ac": 10, "hp": 48, "languages": ""}   # its own value shadows the inherited one, and "inherits" goes
    def test_a_group_takes_only_what_it_names(self, write, tmp_path):   # the carrionette's speed keeps fly 0 and the rest
        write("monster.defaults.json", {"speed": {"walk": 30, "fly": 0}, "traits": ["a"]})
        d = load_defaults(write("x.defaults.json", {"inherits": "monster", "speed": {"walk": 25}, "traits": []}), str(tmp_path))
        assert d == {"speed": {"walk": 25, "fly": 0}, "traits": []}   # a list is replaced whole
    def test_load_checks_the_whole(self, write, tmp_path):
        write("monster.defaults.json", {"ac": 0}); schema = write("s.schema.json", props(ac=WHOLE, hp=WHOLE))
        assert load(write("x.defaults.json", {"inherits": "monster", "ac": 3, "hp": 5}), schema, folder=str(tmp_path)).ac == 3
        with pytest.raises(SettingError) as e: load(write("x.defaults.json", {"inherits": "monster", "hp": 5}), schema, folder=str(tmp_path))
        assert str(e.value) == "ac: 0 is under the minimum of 1"
    def test_a_chain_in_a_folder(self, write, tmp_path):
        (tmp_path / "monsters").mkdir()
        write("monster.defaults.json", {"ac": 10, "hp": 4, "name": "Monster"})
        write("monsters/scarecrow.defaults.json", {"inherits": "monster", "ac": 11, "name": "Scarecrow"})
        d = load_defaults(write("teddy.defaults.json", {"inherits": "monsters/scarecrow", "name": "Teddy"}), str(tmp_path))
        assert d == {"ac": 11, "hp": 4, "name": "Teddy"}
    @pytest.mark.parametrize("data, why", [
        ({"inherits": "monstr"}, "inherits 'monstr', but there is no {folder}/monstr.defaults.json"),
        ({"inherits": 5}, "inherits should be the name of a defaults file"),
        ({"inherits": ""}, "inherits should be the name of a defaults file"),
        ({"inherits": "x"}, "inherits 'x', which leads back to this file"),
    ])
    def test_a_bad_inherits(self, write, tmp_path, data, why):
        path = write("x.defaults.json", data)
        with pytest.raises(SchemaError) as e: load_defaults(path, str(tmp_path))
        assert str(e.value) == f"{path}: " + why.format(folder=tmp_path)
    def test_a_loop(self, write, tmp_path):
        write("a.defaults.json", {"inherits": "b"}); path = write("b.defaults.json", {"inherits": "a"})
        with pytest.raises(SchemaError) as e: load_defaults(path, str(tmp_path))
        assert str(e.value) == f"{tmp_path / 'a.defaults.json'}: inherits 'b', which leads back to this file"
    def test_not_an_object(self, write, tmp_path):
        path = write("x.defaults.json", [1, 2])
        with pytest.raises(SchemaError) as e: load_defaults(path, str(tmp_path))
        assert str(e.value) == f"{path}: should be a JSON object"


def test_a_change_to_a_group_changes_only_what_it_names():
    schema = props(speed={"type": "object", "properties": {"walk": WHOLE, "fly": WHOLE}})
    assert Settings({"speed": {"walk": 30, "fly": 1}}, schema, {"speed": {"fly": 50}}).speed == {"walk": 30, "fly": 50}


class TestRequired:   # what may be left out: a fight's monster with no team or goes_for, an action with no to_hit
    SCHEMA = {"type": "object", "required": ["ac"], "properties": {"ac": WHOLE, "languages": {"type": "string"}}}
    def test_an_optional_setting_may_be_left_out(self):
        s = Settings({"ac": 11}, self.SCHEMA)
        assert s.as_dict() == {"ac": 11}
        with pytest.raises(AttributeError): s.languages
    def test_an_optional_setting_given_is_checked(self):
        assert Settings({"ac": 11, "languages": "Common"}, self.SCHEMA).languages == "Common"
        with pytest.raises(SettingError) as e: Settings({"ac": 11, "languages": 5}, self.SCHEMA)
        assert str(e.value) == "languages: 5 should be text"
    def test_a_required_setting_left_out(self):
        with pytest.raises(SettingError) as e: Settings({"languages": "Common"}, self.SCHEMA)
        assert str(e.value) == "ac: is missing (the defaults file gives every setting a value)"
    def test_inside_a_group(self):
        schema = props(speed={"type": "object", "required": [], "properties": {"walk": WHOLE, "fly": WHOLE}})
        assert Settings({"speed": {"walk": 30}}, schema).speed == {"walk": 30}
    def test_inherited_each_file_keeps_its_own(self, write, tmp_path):
        write("monster.schema.json", {"type": "object", "required": ["ac"], "properties": {"ac": WHOLE, "languages": {"type": "string"}}})
        schema = load_schema(write("x.schema.json", dict(props(hidden={"type": "boolean"}), inherits="monster")), str(tmp_path))
        assert schema["required"] == ["ac", "hidden"]   # its own settings are all required, as it has no list of its own
        assert Settings({"ac": 11, "hidden": True}, schema).as_dict() == {"ac": 11, "hidden": True}
        with pytest.raises(SettingError) as e: Settings({"ac": 11}, schema)
        assert str(e.value) == "hidden: is missing (the defaults file gives every setting a value)"



LIB = os.path.dirname(os.path.abspath(__file__))
JSON_FILES = sorted(glob.glob(os.path.join(LIB, "configs", "**", "*.json"), recursive=True)) + sorted(glob.glob(os.path.join(LIB, "monsters", "*.json")))


@pytest.mark.parametrize("path", JSON_FILES, ids=lambda p: os.path.relpath(p, LIB))
def test_json_files_are_indented_two_spaces(path):   # Joseph, Dec 23: the settings and stat block files
    raw = open(path, encoding="utf-8").read()
    assert raw == json.dumps(json.loads(raw), indent=2, ensure_ascii=not any(ord(c) > 127 for c in raw)) + "\n"

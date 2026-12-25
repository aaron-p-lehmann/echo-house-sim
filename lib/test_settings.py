"""python3 -m pytest lib/test_settings.py   (lib/settings.py: checking values against a schema)"""

import collections.abc
import json
import pathlib

import pytest
import lib.settings

pytestmark = [pytest.mark.settings]

# the write fixture: write(name, data) -> the path of the file it wrote
type Writer = collections.abc.Callable[[str, lib.settings.JsonValue], str]

SCHEMA = {
    "type": "object",
    "properties": {
        "ac": {"type": "integer", "minimum": 1, "maximum": 30},
        "hp": {"type": ["integer", "null"], "minimum": 1},
        "hidden": {"type": "boolean"},
        "glare": {"type": "string", "enum": ["as now", "every turn", "out of reach", "never"]},
        "save_bonus": {"type": "number"},
        "at": {
            "type": "array",
            "items": {"type": "integer", "minimum": 0},
            "minItems": 2,
            "maxItems": 2,
        },
        "source": {"type": "string", "format": "uri"},
    },
}
GOOD = {
    "ac": 13,
    "hp": 48,
    "hidden": True,
    "glare": "as now",
    "save_bonus": 0.5,
    "at": [11, 7],
    "source": "",
}


# One value against one rule: (rule, value) pairs that pass, and those that fail with their message.
PASS = [
    ({"type": "integer"}, 3),
    ({"type": "number"}, 2.5),
    ({"type": "number"}, 2),
    ({"type": "boolean"}, False),
    ({"type": "string"}, "x"),
    ({"type": "null"}, None),
    ({"type": ["integer", "null"]}, None),
    ({"type": "array"}, [1, 2]),
    ({"type": "object"}, {}),
    ({"enum": ["a", "b"]}, "b"),
    ({"minimum": 1}, 1),
    ({"maximum": 5}, 5),
    ({"minItems": 1, "maxItems": 2}, [1, 2]),
    ({"items": {"type": "integer"}}, [1, 2]),
    ({"format": "uri"}, "https://www.dndbeyond.com/monsters/x"),
    ({"format": "uri"}, ""),
    ({"description": "anything"}, object()),
]
FAIL = [
    ({"type": "integer"}, 2.5, "x: 2.5 should be a whole number"),
    ({"type": "integer"}, True, "x: True should be a whole number"),  # True isn't 1 here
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
    (
        {"format": "uri"},
        "dndbeyond.com",
        "x: 'dndbeyond.com' should be a web address starting http:// or https://, or empty",
    ),
    (
        {"type": "object", "properties": {"y": {"type": "integer"}}},
        {"y": "z"},
        "x.y: 'z' should be a whole number",
    ),
]


class TestCheck:
    """Checking one value against one schema rule, and the SettingError a bad value raises."""
    @pytest.mark.parametrize("rule, value", PASS)
    def test_a_good_value_passes(
        self, rule: lib.settings.JsonObject, value: lib.settings.JsonValue
    ) -> None:
        assert lib.settings.check("x", value, rule) is value

    @pytest.mark.parametrize("rule, value, message", FAIL)
    def test_a_bad_value_raises_setting_error_with_a_message(
        self, rule: lib.settings.JsonObject, value: lib.settings.JsonValue, message: str
    ) -> None:
        with pytest.raises(lib.settings.SettingError) as raised:
            lib.settings.check("x", value, rule)
        assert str(raised.value) == message

    def test_the_error_carries_the_setting_value_and_why(self) -> None:
        with pytest.raises(lib.settings.SettingError) as raised:
            lib.settings.check("ac", 0, {"minimum": 1})
        assert (
            (raised.value.setting, raised.value.value, raised.value.why)
            == ("ac", 0, "is under the minimum of 1")
        )

    def test_setting_error_is_a_value_error(self) -> None:
        assert issubclass(lib.settings.SettingError, ValueError)


class TestObject:
    """The Settings object: built from a dict and a schema, with every value checked."""
    def test_built_from_a_plain_dict(self) -> None:
        built = lib.settings.Settings(GOOD, SCHEMA)
        assert (built.ac, built["glare"]) == (13, "as now") and built.as_dict() == GOOD

    def test_as_dict_is_a_copy(self) -> None:
        built = lib.settings.Settings(GOOD, SCHEMA)
        plain = built.as_dict()
        plain["ac"] = 99
        assert built.ac == 13

    def test_changes_are_checked_like_the_rest(self) -> None:
        assert lib.settings.Settings(GOOD, SCHEMA, {"ac": 15}).ac == 15
        with pytest.raises(lib.settings.SettingError) as raised:
            lib.settings.Settings(GOOD, SCHEMA, {"ac": 0})
        assert raised.value.setting == "ac"

    def test_changed_makes_a_new_checked_copy(self) -> None:
        built = lib.settings.Settings(GOOD, SCHEMA)
        changed = built.changed(hp=None)
        assert (built.hp, changed.hp) == (48, None)
        with pytest.raises(lib.settings.SettingError):
            built.changed(hidden="yes")

    def test_a_missing_setting(self) -> None:
        data = dict(GOOD)
        del data["hp"]
        with pytest.raises(lib.settings.SettingError) as raised:
            lib.settings.Settings(data, SCHEMA)
        assert str(raised.value) == "hp: is missing (the defaults file gives every setting a value)"

    def test_an_unknown_setting(self) -> None:  # a typo shouldn't quietly do nothing
        with pytest.raises(lib.settings.SettingError) as raised:
            lib.settings.Settings(GOOD, SCHEMA, {"acc": 13})
        assert str(raised.value).startswith(
            "acc: 13 is not a setting here; the settings are: ac, at, glare"
        )

    def test_not_a_dict(self) -> None:
        with pytest.raises(lib.settings.SettingError):
            lib.settings.Settings([1, 2], SCHEMA)

    def test_unknown_name_as_an_attribute(self) -> None:
        with pytest.raises(AttributeError):
            _ = lib.settings.Settings(GOOD, SCHEMA).speed

    def test_equal_when_the_values_are(self) -> None:
        assert (
            lib.settings.Settings(GOOD, SCHEMA) == lib.settings.Settings(dict(GOOD), SCHEMA)
            and lib.settings.Settings(GOOD, SCHEMA) != GOOD
        )


@pytest.fixture(name="write")
def write_fixture(tmp_path: pathlib.Path) -> Writer:
    """write(name, data): a file in a fresh folder, JSON unless data is already text; gives its
    path."""

    def write(name: str, data: lib.settings.JsonValue) -> str:
        path = tmp_path / name
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        return str(path)

    return write


class TestFiles:
    """Loading settings and schemas from files, and errors that name the file."""
    def test_a_data_file_and_the_schema_it_names_make_settings(
        self, write: Writer, tmp_path: pathlib.Path
    ) -> None:
        write("s.schema.json", dict(SCHEMA, inherits=""))
        built = lib.settings.load(
            write("d.defaults.json", dict(GOOD, inherits="", schema="s")), {"ac": 14}, str(tmp_path)
        )
        assert (
            (built.ac, built.glare) == (14, "as now")
            and "inherits" not in built.as_dict()
            and "schema" not in built.as_dict()
        )

    def test_a_bad_default_raises_setting_error(
        self, write: Writer, tmp_path: pathlib.Path
    ) -> None:
        write("s.schema.json", dict(SCHEMA, inherits=""))
        with pytest.raises(lib.settings.SettingError) as raised:
            lib.settings.load(
                write("d.defaults.json", dict(GOOD, ac="13", inherits="", schema="s")),
                folder=str(tmp_path),
            )
        assert raised.value.setting == "ac"

    def test_a_missing_file_names_it(self, tmp_path: pathlib.Path) -> None:
        path = str(tmp_path / "nope.json")
        with pytest.raises(lib.settings.SchemaError) as raised:
            lib.settings.load_schema(path)
        assert str(raised.value) == f"{path}: no such schema file"

    def test_a_file_that_isnt_json_says_where(self, write: Writer) -> None:
        path = write("s.json", '{"type": "object",\n "properties": }')
        with pytest.raises(lib.settings.SchemaError) as raised:
            lib.settings.load_schema(path)
        assert str(raised.value) == f"{path}: not JSON (Expecting value, line 2, column 16)"

    def test_a_schema_file_is_checked_and_named(self, write: Writer) -> None:
        path = write("s.json", {"properties": {"ac": {"type": "int"}}})
        with pytest.raises(lib.settings.SchemaError) as raised:
            lib.settings.load_schema(path)
        assert str(raised.value).startswith(f"{path}: schema.ac: unknown type 'int'")


# Schemas this checker can't use, and the start of what it says (the file's name comes first when
# it's from a file).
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
    (
        {"properties": {"ac": {"inherits": "monster"}}},
        "schema.ac: inherits only goes at the top of a schema file",
    ),
    # Joseph, Dec 24: every setting is required
    ({"required": ["ac"], "properties": {"ac": {}}}, "schema: unknown keyword(s) required"),
]


class TestSchemaChecks:
    def test_the_test_schema_is_fine(self) -> None:
        assert lib.settings.check_schema(SCHEMA) is SCHEMA

    @pytest.mark.parametrize("schema, start", BAD_SCHEMAS)
    def test_a_bad_schema(self, schema: lib.settings.JsonValue, start: str) -> None:
        with pytest.raises(lib.settings.SchemaError) as raised:
            lib.settings.check_schema(schema)
        assert str(raised.value).startswith(start), str(raised.value)


def props(**rules: lib.settings.JsonObject) -> lib.settings.JsonObject:
    return {"type": "object", "properties": rules}


WHOLE = {"type": "integer", "minimum": 1}


class TestInherits:  # Joseph, Dec 23: the scarecrow's schema says "inherits": "monster"
    """A schema that inherits another schema's settings."""
    def test_it_gets_the_settings_of_the_schema_it_inherits(
        self, write: Writer, tmp_path: pathlib.Path
    ) -> None:
        """A schema gets the settings of the schema it inherits, before its own, and loses the
        inherits key."""
        write("monster.schema.json", dict(props(ac=WHOLE, hp=WHOLE), inherits=""))
        schema = lib.settings.load_schema(
            write(
                "scarecrow.schema.json",
                dict(props(hidden={"type": "boolean"}), title="Scarecrow", inherits="monster"),
            ),
            str(tmp_path),
        )
        assert (
            list(schema["properties"]) == ["ac", "hp", "hidden"]
            and schema["title"] == "Scarecrow"
            and "inherits" not in schema
        )

    def test_the_inherited_rules_are_checked(self, write: Writer, tmp_path: pathlib.Path) -> None:
        """Settings from an inherited schema are checked like the schema's own, and are required
        too."""
        write("monster.schema.json", dict(props(ac=WHOLE), inherits=""))
        write("x.schema.json", dict(props(hidden={"type": "boolean"}), inherits="monster"))

        def data(**d: lib.settings.JsonValue) -> str:
            return write("d.defaults.json", dict(d, inherits="", schema="x"))
        assert lib.settings.load(data(ac=3, hidden=True), folder=str(tmp_path)).ac == 3
        with pytest.raises(lib.settings.SettingError) as raised:
            lib.settings.load(data(ac=0, hidden=True), folder=str(tmp_path))
        assert str(raised.value) == "ac: 0 is under the minimum of 1"
        with pytest.raises(lib.settings.SettingError) as raised:
            lib.settings.load(data(hidden=True), folder=str(tmp_path))
        assert str(raised.value) == "ac: is missing (the defaults file gives every setting a value)"

    def test_a_chain(self, write: Writer, tmp_path: pathlib.Path) -> None:
        write("creature.schema.json", dict(props(abilities={"type": "object"}), inherits=""))
        write("monster.schema.json", dict(props(ac=WHOLE), inherits="creature"))
        schema = lib.settings.load_schema(
            write("x.schema.json", dict(props(hidden={"type": "boolean"}), inherits="monster")),
            str(tmp_path),
        )
        assert list(schema["properties"]) == ["abilities", "ac", "hidden"]

    def test_a_name_in_a_folder(self, write: Writer, tmp_path: pathlib.Path) -> None:
        (tmp_path / "monsters").mkdir()
        write("monsters/scarecrow.schema.json", dict(props(ac=WHOLE), inherits=""))
        schema = lib.settings.load_schema(
            write("teddy.schema.json", dict(props(hugs=WHOLE), inherits="monsters/scarecrow")),
            str(tmp_path),
        )
        assert list(schema["properties"]) == ["ac", "hugs"]

    # Joseph, Dec 23
    def test_a_setting_given_again_shadows_the_inherited_one(
        self, write: Writer, tmp_path: pathlib.Path
    ) -> None:
        """A setting a schema gives again replaces the inherited rule, but keeps the inherited
        setting's place in the order."""
        write("monster.schema.json", dict(props(ac=WHOLE, hp=WHOLE), inherits=""))
        schema = write(
            "x.schema.json",
            dict(
                props(ac={"type": "integer", "minimum": 20}, hidden={"type": "boolean"}),
                inherits="monster",
            ),
        )
        # in the inherited place
        assert list(lib.settings.load_schema(schema, str(tmp_path))["properties"]) == [
            "ac",
            "hp",
            "hidden",
        ]

        def data(**d: lib.settings.JsonValue) -> str:
            return write("d.defaults.json", dict(d, inherits="", schema="x"))
        assert lib.settings.load(data(ac=25, hp=5, hidden=True), folder=str(tmp_path)).ac == 25
        with pytest.raises(lib.settings.SettingError) as raised:
            lib.settings.load(data(ac=5, hp=5, hidden=True), folder=str(tmp_path))
        # its own rule, not the inherited minimum of 1
        assert str(raised.value) == "ac: 5 is under the minimum of 20"

    # merged like data (Joseph, Dec 24)
    def test_a_setting_given_again_keeps_what_it_doesnt_change(
        self, write: Writer, tmp_path: pathlib.Path
    ) -> None:
        """A setting a schema gives again keeps the parts of the inherited rule it doesn't
        change."""
        write(
            "monster.schema.json",
            dict(props(ac={"type": "integer", "minimum": 1, "maximum": 30}), inherits=""),
        )
        rule = lib.settings.load_schema(
            write("x.schema.json", dict(props(ac={"minimum": 13}), inherits="monster")),
            str(tmp_path),
        )["properties"]["ac"]
        assert rule == {"type": "integer", "minimum": 13, "maximum": 30}

    def test_a_name_with_no_file(self, write: Writer, tmp_path: pathlib.Path) -> None:
        path = write("x.schema.json", dict(props(), inherits="monstr"))
        with pytest.raises(lib.settings.SchemaError) as raised:
            lib.settings.load_schema(path, str(tmp_path))
        assert (
            str(raised.value)
            == f"{path}: inherits 'monstr', but there is no {tmp_path / 'monstr.schema.json'}"
        )

    def test_a_loop(self, write: Writer, tmp_path: pathlib.Path) -> None:
        write("a.schema.json", dict(props(), inherits="b"))
        path = write("b.schema.json", dict(props(), inherits="a"))
        with pytest.raises(lib.settings.SchemaError) as raised:
            lib.settings.load_schema(path, str(tmp_path))
        assert (
            str(raised.value)
            == f"{tmp_path / 'b.schema.json'}: inherits 'a', which leads back to it"
        )

    def test_itself(self, write: Writer, tmp_path: pathlib.Path) -> None:
        path = write("a.schema.json", dict(props(), inherits="a"))
        with pytest.raises(lib.settings.SchemaError) as raised:
            lib.settings.load_schema(path, str(tmp_path))
        assert str(raised.value) == f"{path}: inherits 'a', which leads back to it"


# Joseph, Dec 24: each data object inherits, down to a root with "" that names its schema
class TestData:
    """Data objects that inherit, down to a root defaults file that names the schema."""
    ROOT = {
        "inherits": "",
        "schema": "monster",
        "ac": 10,
        "hp": 4,
        "name": "Monster",
        "speed": {"walk": 30, "fly": 0},
        "traits": ["a"],
    }

    @pytest.fixture
    def folder(self, write: Writer, tmp_path: pathlib.Path) -> str:
        """A folder with a monster schema and defaults, and a scarecrow schema and defaults that
        inherit them; gives its path."""
        (tmp_path / "monsters").mkdir()
        write(
            "monster.schema.json",
            dict(
                props(
                    ac=WHOLE,
                    hp=WHOLE,
                    name={"type": "string"},
                    speed=props(walk=WHOLE, fly={"type": "integer"}),
                    traits={"type": "array"},
                ),
                inherits="",
            ),
        )
        write("monster.defaults.json", self.ROOT)
        write(
            "monsters/scarecrow.schema.json",
            dict(props(glare={"type": "boolean"}), inherits="monster"),
        )
        write(
            "monsters/scarecrow.defaults.json",
            {
                "inherits": "monster",
                "schema": "monsters/scarecrow",
                "ac": 11,
                "name": "Scarecrow",
                "glare": True,
            },
        )
        return str(tmp_path)

    def test_the_chain_leaf_first(self, folder: str) -> None:
        objs, names = lib.settings.lineage(
            {"inherits": "monsters/scarecrow", "name": "Teddy"}, folder
        )
        assert (
            names == ["monsters/scarecrow", "monster"]
            and objs[0] == {"inherits": "monsters/scarecrow", "name": "Teddy"}
            and objs[-1] == self.ROOT
        )

    def test_each_merged_onto_what_it_inherits(self, folder: str) -> None:
        """Each data object is merged onto what it inherits (groups merge, a list is replaced
        whole), and the nearest schema is used."""
        values, schema, _ = lib.settings.build(
            {
                "inherits": "monsters/scarecrow",
                "name": "Teddy",
                "speed": {"walk": 25},
                "traits": [],
            },
            folder,
        )
        # a list is replaced whole
        assert values == {
            "ac": 11,
            "hp": 4,
            "name": "Teddy",
            "speed": {"walk": 25, "fly": 0},
            "traits": [],
            "glare": True,
        }
        # the one nearest the object, so the scarecrow's own settings are checked
        assert schema == "monsters/scarecrow"

    def test_checked_against_the_nearest_schema(self, folder: str) -> None:
        built, _ = lib.settings.checked({"inherits": "monsters/scarecrow", "ac": 13}, folder=folder)
        assert built.ac == 13 and built.glare is True
        with pytest.raises(lib.settings.SettingError) as raised:
            lib.settings.checked({"inherits": "monsters/scarecrow", "glare": "yes"}, folder=folder)
        assert str(raised.value) == "glare: 'yes' should be true or false"
        with pytest.raises(lib.settings.SettingError) as raised:
            lib.settings.checked({"inherits": "monsters/scarecrow", "acc": 13}, folder=folder)
        # a misspelt setting is still caught
        assert str(raised.value).startswith("acc: 13 is not a setting here")

    def test_a_file_is_built_the_same_way(self, write: Writer, folder: str) -> None:
        assert (
            lib.settings.load_defaults(
                write("teddy.defaults.json", {"inherits": "monsters/scarecrow", "name": "Teddy"}),
                folder,
            )["name"]
            == "Teddy"
        )

    @pytest.mark.parametrize(
        "obj, why",
        [
            (
                {"inherits": "monstr"},
                "settings: inherits 'monstr', but there is no {folder}/monstr.defaults.json",
            ),
            (
                {"inherits": 5},
                'settings: inherits should be the name of a defaults file, or "" at the root',
            ),
            (
                {"name": "Teddy"},
                'settings: inherits should be the name of a defaults file, or "" at the root',
            ),
            ({"inherits": ""}, "settings: nothing it inherits names a schema (the root should)"),
            ([1, 2], "settings: should be a JSON object"),
        ],
    )
    def test_a_bad_chain(self, folder: str, obj: lib.settings.JsonValue, why: str) -> None:
        """A chain that can't be built (a missing file, a bad inherits, no schema, not an object)
        raises a SchemaError saying why."""
        with pytest.raises(lib.settings.SchemaError) as raised:
            lib.settings.build(obj, folder)
        assert str(raised.value) == why.format(folder=folder)

    def test_a_loop(self, write: Writer, folder: str) -> None:
        write("a.defaults.json", {"inherits": "b"})
        write("b.defaults.json", {"inherits": "a"})
        with pytest.raises(lib.settings.SchemaError) as raised:
            lib.settings.build({"inherits": "a"}, folder)
        assert (
            str(raised.value) == f"{folder}/b.defaults.json: inherits 'a', which leads back to it"
        )


@pytest.mark.parametrize(
    "data, message",
    [
        (
            {"speed": {"walk": 30}},
            "speed.fly: is missing (the defaults file gives every setting a value)",
        ),
        ({}, "speed: is missing (the defaults file gives every setting a value)"),
    ],
)
# Joseph, Dec 24: every schema field is required
def test_every_setting_is_required_in_a_group_too(
    data: lib.settings.JsonObject, message: str
) -> None:
    """Every setting in a group is required too, and a missing one is named by its full path."""
    schema = props(speed={"type": "object", "properties": {"walk": WHOLE, "fly": WHOLE}})
    assert lib.settings.Settings({"speed": {"walk": 30, "fly": 1}}, schema).speed == {
        "walk": 30,
        "fly": 1,
    }
    with pytest.raises(lib.settings.SettingError) as raised:
        lib.settings.Settings(data, schema)
    assert str(raised.value) == message

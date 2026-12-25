"""python3 -m pytest lib/test_settings.py   (lib/settings.py: checking values against a schema)"""

import collections.abc
import json
import pathlib
import re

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
    # a keyword for one kind of value leaves other kinds alone (lib/README.md's table)
    ({"minimum": 5, "maximum": 1}, "text"),
    ({"minItems": 3, "items": {"type": "integer"}}, "ab"),
    ({"format": "uri"}, 5),
    ({"properties": {"y": {"type": "integer"}}}, [1]),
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


@pytest.mark.parametrize(
    "base, over, merged",
    [
        ({"ac": 10, "hp": 4}, {"ac": 13}, {"ac": 13, "hp": 4}),
        ({"ac": 10}, {"name": "Toy"}, {"ac": 10, "name": "Toy"}),
        # a group merges, so only what's named inside it changes
        (
            {"speed": {"walk": 30, "fly": 0}},
            {"speed": {"walk": 25}},
            {"speed": {"walk": 25, "fly": 0}},
        ),
        # a list is replaced whole
        ({"traits": ["a", "b"]}, {"traits": []}, {"traits": []}),
        # a group over something that isn't one replaces it
        ({"speed": 30}, {"speed": {"walk": 25}}, {"speed": {"walk": 25}}),
    ],
    ids=["a-value", "a-new-key", "a-group", "a-list", "a-group-over-a-value"],
)
def test_merge(
    base: lib.settings.JsonObject, over: lib.settings.JsonObject, merged: lib.settings.JsonObject
) -> None:
    """merge(base, over) puts over on top of base, leaving base itself as it was."""
    before = json.dumps(base)
    assert lib.settings.merge(base, over) == merged and json.dumps(base) == before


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


# Each keyword of lib/README.md's "Schema keywords" table: schemas that use it rightly, and schemas
# that use it wrongly with the start of what check_schema says (the file's name comes first when
# it's from a file). What each keyword does to the data is in PASS and FAIL above.
GOOD_SCHEMAS = [
    pytest.param({"inherits": "monster"}, id="inherits-a-name"),
    pytest.param({"inherits": ""}, id="inherits-the-root"),
    pytest.param({"type": "integer"}, id="type-a-name"),
    pytest.param({"type": ["integer", "null"]}, id="type-a-list"),
    pytest.param({"enum": ["a", 1, None]}, id="enum"),
    pytest.param({"minimum": 0, "maximum": 2.5}, id="minimum-maximum"),
    pytest.param({"items": {"type": "integer"}}, id="items"),
    pytest.param({"minItems": 0, "maxItems": 3}, id="minItems-maxItems"),
    pytest.param({"format": "uri"}, id="format"),
    pytest.param({"properties": {"ac": {"type": "integer"}}}, id="properties"),
    pytest.param({"properties": {"ac": {"description": "AC", "title": "AC"}}}, id="description"),
    pytest.param({"title": "Scarecrow"}, id="title"),
    pytest.param({"$schema": "https://json-schema.org/draft/2020-12/schema"}, id="$schema"),
]
BAD_SCHEMAS = [
    pytest.param([], "schema: should be a JSON object", id="not-an-object"),
    pytest.param({"pattern": "^a"}, "schema: unknown keyword(s) pattern; known: ", id="unknown"),
    # Joseph, Dec 24: every setting is required
    pytest.param(
        {"required": ["ac"], "properties": {"ac": {}}},
        "schema: unknown keyword(s) required",
        id="required",
    ),
    pytest.param(
        {"inherits": 5}, "schema: inherits should be the name of a schema file", id="inherits-type"
    ),
    pytest.param(
        {"properties": {"ac": {"inherits": "monster"}}},
        "schema.ac: inherits only goes at the top of a schema file",
        id="inherits-place",
    ),
    pytest.param({"type": "int"}, "schema: unknown type 'int'", id="type-unknown"),
    pytest.param(
        {"type": ["integer", "decimal"]}, "schema: unknown type 'decimal'", id="type-in-a-list"
    ),
    pytest.param(
        {"type": 5}, "schema: type should be a type's name, or a list of them", id="type-a-number"
    ),
    pytest.param(
        {"type": []}, "schema: type should be a type's name, or a list of them", id="type-empty"
    ),
    pytest.param(
        {"type": [{"a": 1}]},
        "schema: type should be a type's name, or a list of them",
        id="type-an-object",
    ),
    pytest.param(
        {"enum": "a"}, "schema: enum should be a list with at least one value", id="enum-type"
    ),
    pytest.param(
        {"enum": []}, "schema: enum should be a list with at least one value", id="enum-empty"
    ),
    pytest.param({"minimum": "1"}, "schema: minimum should be a number", id="minimum"),
    pytest.param({"maximum": True}, "schema: maximum should be a number", id="maximum"),
    pytest.param({"items": 5}, "schema.items: should be a JSON object", id="items-type"),
    pytest.param({"items": {"type": "x"}}, "schema.items: unknown type 'x'", id="items-rule"),
    pytest.param(
        {"minItems": -1}, "schema: minItems should be a whole number, 0 or more", id="minItems"
    ),
    pytest.param(
        {"maxItems": 1.5}, "schema: maxItems should be a whole number, 0 or more", id="maxItems"
    ),
    pytest.param({"format": "email"}, "schema: the only format is 'uri'", id="format"),
    pytest.param(
        {"properties": []}, "schema: properties should be a JSON object", id="properties-type"
    ),
    pytest.param(
        {"properties": {"ac": 5}}, "schema.ac: should be a JSON object", id="properties-rule"
    ),
    pytest.param(
        {"properties": {"ac": {"minimum": "a"}}},
        "schema.ac: minimum should be a number",
        id="properties-rule-checked",
    ),
    pytest.param(
        {"properties": {"ac": {"description": 5}}},
        "schema.ac: description should be text",
        id="description",
    ),
    pytest.param({"title": None}, "schema: title should be text", id="title"),
    pytest.param({"$schema": 7}, "schema: $schema should be text", id="$schema-type"),
    pytest.param(
        {"properties": {"ac": {"$schema": "x"}}},
        "schema.ac: $schema only goes at the top of a schema file",
        id="$schema-place",
    ),
]


class TestSchemaKeywords:
    """check_schema: each keyword in its place with a good value passes; anything else raises
    SchemaError saying what's wrong."""

    @pytest.mark.parametrize("schema", GOOD_SCHEMAS)
    def test_a_good_use_passes(self, schema: lib.settings.JsonObject) -> None:
        assert lib.settings.check_schema(schema) is schema

    @pytest.mark.parametrize("schema, start", BAD_SCHEMAS)
    def test_a_bad_use_raises_schema_error(
        self, schema: lib.settings.JsonValue, start: str
    ) -> None:
        with pytest.raises(lib.settings.SchemaError) as raised:
            lib.settings.check_schema(schema)
        assert str(raised.value).startswith(start), str(raised.value)

    def test_every_keyword_is_in_the_writeup(self) -> None:
        """The keywords check_schema knows are the ones lib/README.md's table lists."""
        readme = pathlib.Path(lib.settings.__file__).with_name("README.md").read_text("utf-8")
        table = readme[readme.index("### Schema keywords"):]
        written = set(re.findall(r"^\| `([^`]+)`(?:, `([^`]+)`)?", table, re.MULTILINE))
        assert {name for pair in written for name in pair if name} == lib.settings.KEYWORDS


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

    @pytest.mark.parametrize(
        "files, why",
        [
            (
                {"x": "monstr"},
                "{x}: inherits 'monstr', but there is no {folder}/monstr.schema.json",
            ),
            ({"a": "x", "x": "a"}, "{x}: inherits 'a', which leads back to it"),
            ({"x": "x"}, "{x}: inherits 'x', which leads back to it"),
        ],
        ids=["a-name-with-no-file", "a-loop", "itself"],
    )
    def test_a_bad_chain(
        self, write: Writer, tmp_path: pathlib.Path, files: dict[str, str], why: str
    ) -> None:
        """A chain that can't be built raises SchemaError naming the file where it breaks."""
        paths = {
            name: write(f"{name}.schema.json", dict(props(), inherits=parent))
            for name, parent in files.items()
        }
        with pytest.raises(lib.settings.SchemaError) as raised:
            lib.settings.load_schema(paths["x"], str(tmp_path))
        assert str(raised.value) == why.format(folder=tmp_path, **paths)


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

"""python3 -m pytest lib/test_settings.py   (lib/settings.py: checking values against a schema)"""
import pytest
from settings import Settings, SettingError, check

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

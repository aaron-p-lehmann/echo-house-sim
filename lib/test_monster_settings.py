"""python3 -m pytest lib/test_monster_settings.py   (each monster type's settings: lib/configs/monsters/)
For every setting: the defaults file is read into a plain dict, the setting is set to some good values and some bad
ones, and the Settings come out with that value or SettingError with the expected message. A monster type with a
settings file gets these by a line in MONSTERS, with its labels, and its settings in CASES; nothing else needs writing."""
import json, os
import pytest
import settings

pytestmark = [pytest.mark.settings]

# every monster type with a settings file, with its labels written out (so -m scarecrow picks its settings tests)
MONSTERS = [
    pytest.param("scarecrow", marks=[pytest.mark.scarecrow]),
]

# the settings every monster has (lib/configs/monster.schema.json): every monster type is tested with these
ABILITIES = {"str": 11, "dex": 13, "con": 11, "int": 10, "wis": 10, "cha": 13}
COMMON = {
    "description": (["", "a giant teddy bear"], [(None, "description: None should be text"), (5, "description: 5 should be text")]),
    "source": (["", "https://example.com/monsters/scarecrow", "http://example.com/x"], [("example.com/scarecrow", "source: 'example.com/scarecrow' should be a web address starting http:// or https://, or empty"), (None, "source: None should be text")]),
    "ac": ([1, 11, 13, 30], [(0, "ac: 0 is under the minimum of 1"), (31, "ac: 31 is over the maximum of 30"), (12.5, "ac: 12.5 should be a whole number"), ("13", "ac: '13' should be a whole number"), (None, "ac: None should be a whole number")]),
    "hp": ([1, 48, 64, 200], [(0, "hp: 0 is under the minimum of 1"), (-5, "hp: -5 is under the minimum of 1"), (True, "hp: True should be a whole number"), (None, "hp: None should be a whole number")]),
    "abilities": ([ABILITIES, dict(ABILITIES, str=1), dict(ABILITIES, cha=30)], [(dict(ABILITIES, str=0), "abilities.str: 0 is under the minimum of 1"), (dict(ABILITIES, wis=31), "abilities.wis: 31 is over the maximum of 30"), (dict(ABILITIES, dex="13"), "abilities.dex: '13' should be a whole number"), ({k: v for k, v in ABILITIES.items() if k != "cha"}, "abilities.cha: is missing (the defaults file gives every setting a value)"), (dict(ABILITIES, luck=5), "abilities.luck: 5 is not a setting here; the settings are: cha, con, dex, int, str, wis"), (None, "abilities: None should be a group of settings")]),
}

# monster type -> its own settings -> (good values, [(bad value, the error message)])
CASES = {
    "scarecrow": {
        "hidden": ([True, False], [(1, "hidden: 1 should be true or false"), ("yes", "hidden: 'yes' should be true or false"), (None, "hidden: None should be true or false")]),
        "glare": (['first turn and out of reach', 'first turn only', 'out of reach only', 'every turn', 'never'], [("sometimes", "glare: 'sometimes' should be one of: \'first turn and out of reach\', \'first turn only\', \'out of reach only\', \'every turn\', \'never\'"), (True, "glare: True should be text")]),
        "glare_paralyzes": ([True, False], [(0, "glare_paralyzes: 0 should be true or false"), ("false", "glare_paralyzes: 'false' should be true or false")]),
        "claw_dc": ([1, 11, 15, 30], [(0, "claw_dc: 0 is under the minimum of 1"), (31, "claw_dc: 31 is over the maximum of 30"), (None, "claw_dc: None should be a whole number"), (11.0, "claw_dc: 11.0 should be a whole number")]),
        "claw_target": (["last target, then lowest AC in reach", "nearest not yet frightened"], [("nearest", "claw_target: 'nearest' should be one of: 'last target, then lowest AC in reach', 'nearest not yet frightened'"), (None, "claw_target: None should be text")]),
    },
}


def defaults(key):
    """The monster's defaults file, read into a plain dict (as a fight or a page would)."""
    with open(settings.monster_files(key)[0], encoding="utf-8") as fh: return json.load(fh)


def each(kind):
    """(monster, setting, value[, message]) for every good or bad value in CASES, carrying that monster's labels."""
    out = []
    for m in MONSTERS:
        key = m.values[0]
        for name, (good, bad) in {**COMMON, **CASES[key]}.items():
            for case in (good if kind == "good" else bad):
                values = (key, name, case) if kind == "good" else (key, name) + tuple(case)
                out.append(pytest.param(*values, marks=m.marks, id=f"{key}.{name}={values[2]!r}"))
    return out


def test_every_monster_with_a_settings_file_is_listed_once():
    listed = [m.values[0] for m in MONSTERS]
    files = sorted(f[:-len(".schema.json")] for f in os.listdir(os.path.join(settings.CONFIGS, "monsters")) if f.endswith(".schema.json"))
    assert sorted(listed) == files and sorted(CASES) == files


@pytest.mark.parametrize("key", MONSTERS)
class TestEachMonster:
    def test_the_defaults_pass(self, key):
        assert settings.monster(key).as_dict() == defaults(key)
    def test_every_setting_has_cases(self, key):
        assert set(COMMON) | set(CASES[key]) == set(settings.monster_schema(key)["properties"])
    def test_a_fight_can_change_any_setting(self, key):
        for name, (good, _) in {**COMMON, **CASES[key]}.items():
            assert settings.monster(key, {name: good[-1]})[name] == good[-1], name
    def test_ac_hp_and_abilities_match_its_stat_block(self, key):   # the stat block's AC, its maximum HP and abilities
        block = json.load(open(os.path.join(os.path.dirname(settings.CONFIGS), "monsters", key + ".json"), encoding="utf-8"))
        assert {k: defaults(key)[k] for k in ("ac", "hp", "abilities")} == {k: block[k] for k in ("ac", "hp", "abilities")}
    def test_its_schema_inherits_monster(self, key):   # so it has every setting in COMMON (lib/configs/monster.schema.json)
        with open(settings.monster_files(key)[1], encoding="utf-8") as fh: assert json.load(fh)["inherits"] == "monster"
        assert set(settings.load_schema(settings.schema_file("monster"))["properties"]) == set(COMMON)


@pytest.mark.parametrize("key, name, value", each("good"))
def test_a_good_value(key, name, value):
    data = defaults(key); data[name] = value
    assert settings.Settings(data, settings.monster_schema(key))[name] == value


@pytest.mark.parametrize("key, name, value, message", each("bad"))
def test_a_bad_value(key, name, value, message):
    data = defaults(key); data[name] = value
    with pytest.raises(settings.SettingError) as e: settings.Settings(data, settings.monster_schema(key))
    assert str(e.value) == message

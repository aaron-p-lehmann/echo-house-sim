"""python3 -m pytest lib/test_monster_settings.py   (each monster type's settings:
lib/configs/monsters/) For every setting: the defaults file is read into a plain dict, the setting
is set to some good values and some bad ones, and the Settings come out with that value or
SettingError with the expected message. A monster type with a settings file gets these by a line in
MONSTERS, with its labels, and its settings in CASES; nothing else needs writing.
"""

import json
import os
import pathlib
import shutil

import pytest
import lib.settings

pytestmark = [pytest.mark.settings]

# each setting's (good values, (bad value, its message) pairs)
type Cases = dict[
    str, tuple[list[lib.settings.JsonValue], list[tuple[lib.settings.JsonValue, str]]]
]

# every monster type with a settings file, with its labels written out (so -m scarecrow picks its
# settings tests)
MONSTERS = [
    pytest.param("carrionette", marks=[pytest.mark.carrionette]),
    pytest.param("scarecrow", marks=[pytest.mark.scarecrow]),
]

# the settings every monster has, its stat block among them (lib/configs/monster.schema.json): every
# monster type is tested with these every speed: 0 means it doesn't move that way
SPEED = {"walk": 30, "fly": 0, "climb": 0, "swim": 0, "burrow": 0}
# an action gives every field, with a value meaning none where it has none (Joseph, Dec 24:
# sentinels)
NO_ACTION = {
    "name": "",
    "text": "",
    "kind": "",
    "to_hit": 0,
    "reach": 0,
    "range": 0,
    "damage": "",
    "type": "",
    "extra": "",
    "extra_type": "",
    "half_damage": "",
    "effect": "",
    "target": "",
    "magic": False,
}
CLAW = dict(
    NO_ACTION, name="Claw", kind="Melee Weapon", to_hit=3, reach=5, damage="2d4+1", type="slashing"
)
# not an attack: kind ""
GLARE = dict(NO_ACTION, name="Terrifying Glare", text="DC 11 Wis save or frightened.")
ABILITIES = {"str": 11, "dex": 13, "con": 11, "int": 10, "wis": 10, "cha": 13}
COMMON: Cases = {
    "description": (
        ["", "a giant teddy bear"],
        [(None, "description: None should be text"), (5, "description: 5 should be text")],
    ),
    "source": (
        ["", "https://example.com/monsters/scarecrow", "http://example.com/x"],
        [
            (
                "example.com/scarecrow",
                (
                    "source: 'example.com/scarecrow' should be a web address starting http:// or"
                    " https://, or empty"
                ),
            ),
            (None, "source: None should be text"),
        ],
    ),
    "ac": (
        [1, 11, 13, 30],
        [
            (0, "ac: 0 is under the minimum of 1"),
            (31, "ac: 31 is over the maximum of 30"),
            (12.5, "ac: 12.5 should be a whole number"),
            ("13", "ac: '13' should be a whole number"),
            (None, "ac: None should be a whole number"),
        ],
    ),
    "hp": (
        [1, 48, 64, 200],
        [
            (0, "hp: 0 is under the minimum of 1"),
            (-5, "hp: -5 is under the minimum of 1"),
            (True, "hp: True should be a whole number"),
            (None, "hp: None should be a whole number"),
        ],
    ),
    "name": (
        ["Scarecrow", "Giant Teddy Bear"],
        [(None, "name: None should be text"), (3, "name: 3 should be text")],
    ),
    "size": (
        ["Tiny", "Medium", "Gargantuan"],
        [
            (
                "medium",
                (
                    "size: 'medium' should be one of: 'Tiny', 'Small', 'Medium', 'Large', 'Huge',"
                    " 'Gargantuan'"
                ),
            ),
            (None, "size: None should be text"),
        ],
    ),
    "type": (["Construct", "Undead"], [(None, "type: None should be text")]),
    "alignment": (["Chaotic Evil", "Unaligned"], [(None, "alignment: None should be text")]),
    "ac_type": (["", "natural armor"], [(None, "ac_type: None should be text")]),
    "hit_dice": (["8d8", "8d8 + 16"], [(8, "hit_dice: 8 should be text")]),
    "speed": (
        [SPEED, dict(SPEED, walk=0, fly=50), dict(SPEED, walk=25, climb=25)],
        [
            (dict(SPEED, walk=-5), "speed.walk: -5 is under the minimum of 0"),
            (dict(SPEED, walk="30 ft."), "speed.walk: '30 ft.' should be a whole number"),
            (
                dict(SPEED, hover=30),
                (
                    "speed.hover: 30 is not a setting here; the settings are: burrow, climb, fly,"
                    " swim, walk"
                ),
            ),
            ({"walk": 30}, "speed.fly: is missing (the defaults file gives every setting a value)"),
            (30, "speed: 30 should be a group of settings"),
        ],
    ),
    "cr": (["1", "1/2", "10"], [(1, "cr: 1 should be text")]),
    "saves": (["", "Wis +3, Cha +5"], [(3, "saves: 3 should be text")]),
    "skills": (["", "Stealth +3"], [(None, "skills: None should be text")]),
    "vulnerable": (["", "Fire"], [(["Fire"], "vulnerable: ['Fire'] should be text")]),
    "resist": (
        ["", "Bludgeoning, Piercing, and Slashing from Nonmagical Attacks"],
        [(None, "resist: None should be text")],
    ),
    "immune": (["", "Poison"], [(None, "immune: None should be text")]),
    "condition_immune": (
        ["", "Charmed, Frightened"],
        [(None, "condition_immune: None should be text")],
    ),
    "senses": (["", "Darkvision 60 ft."], [(60, "senses: 60 should be text")]),
    "languages": (
        ["", "understands the languages of its creator but can't speak"],
        [(None, "languages: None should be text")],
    ),
    "passive": (
        [0, 10, 15],
        [
            (-1, "passive: -1 is under the minimum of 0"),
            ("10", "passive: '10' should be a whole number"),
        ],
    ),
    "traits": (
        [[], [{"name": "False Appearance", "text": "It looks like an ordinary scarecrow."}]],
        [
            (
                [{"name": "False Appearance"}],
                "traits[0].text: is missing (the defaults file gives every setting a value)",
            ),
            ("False Appearance", "traits: 'False Appearance' should be a list"),
        ],
    ),
    "actions": (
        [[], [CLAW], [GLARE], [CLAW, GLARE]],
        [
            (
                [dict(CLAW, kind="Melee")],
                (
                    "actions[0].kind: 'Melee' should be one of: '', 'Melee Weapon', 'Ranged"
                    " Weapon', 'Melee or Ranged Weapon', 'Melee Spell', 'Ranged Spell'"
                ),
            ),
            (
                [{setting: value for setting, value in CLAW.items() if setting != "to_hit"}],
                "actions[0].to_hit: is missing (the defaults file gives every setting a value)",
            ),
            (
                [{setting: value for setting, value in GLARE.items() if setting != "reach"}],
                "actions[0].reach: is missing (the defaults file gives every setting a value)",
            ),
            ([dict(CLAW, to_hit="+3")], "actions[0].to_hit: '+3' should be a whole number"),
            ([dict(CLAW, reach=-5)], "actions[0].reach: -5 is under the minimum of 0"),
            ([dict(CLAW, magic="no")], "actions[0].magic: 'no' should be true or false"),
            (
                [dict(CLAW, dice="2d4")],
                (
                    "actions[0].dice: '2d4' is not a setting here; the settings are: damage,"
                    " effect, extra, extra_type, half_damage, kind, magic, name, range, reach,"
                    " target, text, to_hit, type"
                ),
            ),
        ],
    ),
    "bonus_actions": (
        [[], [{"name": "Nimble Escape", "text": "It takes the Disengage action."}]],
        [([{"name": "Nimble Escape", "text": 5}], "bonus_actions[0].text: 5 should be text")],
    ),
    "reactions": (
        [[], [{"name": "Parry", "text": "+2 AC against one melee attack."}]],
        [(None, "reactions: None should be a list")],
    ),
    "legendary": (
        [
            {"intro": "", "actions": []},
            {
                "intro": "It can take 1 legendary action a round.",
                "actions": [{"name": "Dash", "text": "It takes the Dash action."}],
            },
        ],
        [
            (
                {"intro": ""},
                "legendary.actions: is missing (the defaults file gives every setting a value)",
            ),
            (
                {"intro": "", "actions": [{"name": "Dash"}]},
                (
                    "legendary.actions[0].text: is missing (the defaults file gives every setting a"
                    " value)"
                ),
            ),
            ([], "legendary: [] should be a group of settings"),
        ],
    ),
    "notes": (["", "Monster Manual (2014)."], [(None, "notes: None should be text")]),
    "abilities": (
        [ABILITIES, dict(ABILITIES, str=1), dict(ABILITIES, cha=30)],
        [
            (dict(ABILITIES, str=0), "abilities.str: 0 is under the minimum of 1"),
            (dict(ABILITIES, wis=31), "abilities.wis: 31 is over the maximum of 30"),
            (dict(ABILITIES, dex="13"), "abilities.dex: '13' should be a whole number"),
            (
                {setting: value for setting, value in ABILITIES.items() if setting != "cha"},
                "abilities.cha: is missing (the defaults file gives every setting a value)",
            ),
            (
                dict(ABILITIES, luck=5),
                (
                    "abilities.luck: 5 is not a setting here; the settings are: cha, con, dex, int,"
                    " str, wis"
                ),
            ),
            (None, "abilities: None should be a group of settings"),
        ],
    ),
}

# monster type -> its own settings -> (good values, [(bad value, the error message)])
CASES: dict[str, Cases] = {
    "carrionette": {
        "hidden": (
            [True, False],
            [
                (1, "hidden: 1 should be true or false"),
                (None, "hidden: None should be true or false"),
            ],
        ),
        "needle_dc": (
            [1, 12, 15, 30],
            [
                (0, "needle_dc: 0 is under the minimum of 1"),
                (31, "needle_dc: 31 is over the maximum of 30"),
                ("15", "needle_dc: '15' should be a whole number"),
            ],
        ),
        "nimble_escape": ([True, False], [("yes", "nimble_escape: 'yes' should be true or false")]),
        "soul_swap": (
            [True, False],
            [
                (0, "soul_swap: 0 should be true or false"),
                (None, "soul_swap: None should be true or false"),
            ],
        ),
    },
    "scarecrow": {
        "hidden": (
            [True, False],
            [
                (1, "hidden: 1 should be true or false"),
                ("yes", "hidden: 'yes' should be true or false"),
                (None, "hidden: None should be true or false"),
            ],
        ),
        "glare": (
            [
                "first turn and out of reach",
                "first turn only",
                "out of reach only",
                "every turn",
                "never",
            ],
            [
                (
                    "sometimes",
                    (
                        "glare: 'sometimes' should be one of: 'first turn and out of reach', 'first"
                        " turn only', 'out of reach only', 'every turn', 'never'"
                    ),
                ),
                (True, "glare: True should be text"),
            ],
        ),
        "glare_paralyzes": (
            [True, False],
            [
                (0, "glare_paralyzes: 0 should be true or false"),
                ("false", "glare_paralyzes: 'false' should be true or false"),
            ],
        ),
        "claw_dc": (
            [1, 11, 15, 30],
            [
                (0, "claw_dc: 0 is under the minimum of 1"),
                (31, "claw_dc: 31 is over the maximum of 30"),
                (None, "claw_dc: None should be a whole number"),
                (11.0, "claw_dc: 11.0 should be a whole number"),
            ],
        ),
        "claw_target": (
            ["last target, then lowest AC in reach", "nearest not yet frightened"],
            [
                (
                    "nearest",
                    (
                        "claw_target: 'nearest' should be one of: 'last target, then lowest AC in"
                        " reach', 'nearest not yet frightened'"
                    ),
                ),
                (None, "claw_target: None should be text"),
            ],
        ),
    },
}


def defaults(key: str) -> lib.settings.JsonObject:
    """The monster's defaults, read into a plain dict (as a fight or a page would), with what they
    inherit from monster.defaults.json."""
    return lib.settings.load_defaults(lib.settings.monster_files(key)[0])


# every monster follows monster.schema.json
def test_a_monster_schema_cant_loosen_a_stat_block_rule(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A monster's own schema can't loosen a rule of the plain monster's: an AC of 0 is still
    refused."""
    folder = tmp_path / "configs"
    shutil.copytree(lib.settings.CONFIGS, folder)
    monkeypatch.setattr(lib.settings, "CONFIGS", str(folder))
    (folder / "monsters" / "blob.schema.json").write_text(
        json.dumps({"inherits": "monster", "properties": {"ac": {"type": "integer", "minimum": 0}}})
    )
    (folder / "monsters" / "blob.defaults.json").write_text(
        json.dumps({"inherits": "monster", "schema": "monsters/blob", "ac": 0})
    )
    with pytest.raises(lib.settings.SettingError) as raised:
        lib.settings.monster("blob")
    assert str(raised.value) == "ac: 0 is under the minimum of 1"


# Joseph, Dec 24
def test_a_monster_need_not_start_from_the_plain_monster(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A monster's defaults can be their own root, inheriting nothing, as long as they give every
    value."""
    folder = tmp_path / "configs"
    shutil.copytree(lib.settings.CONFIGS, folder)
    monkeypatch.setattr(lib.settings, "CONFIGS", str(folder))
    whole = lib.settings.load_defaults(lib.settings.monster_files("carrionette")[0])
    (folder / "monsters" / "blob.schema.json").write_text(
        json.dumps({"inherits": "monsters/carrionette"})
    )
    # its own root: every value its own
    (folder / "monsters" / "blob.defaults.json").write_text(
        json.dumps(dict(whole, name="Blob", inherits="", schema="monsters/blob"))
    )
    assert lib.settings.monster("blob").name == "Blob"


# every setting a plain monster has, with a sensible value (Joseph, Dec 24)
def test_the_monster_defaults_pass_the_monster_schema() -> None:
    plain = lib.settings.load(lib.settings.defaults_file("monster")).as_dict()
    assert set(plain) == set(COMMON) and not plain["actions"] and not plain["legendary"]["actions"]


def each(kind: str) -> list[object]:
    """(monster, setting, value[, message]) for every good or bad value in CASES, carrying that
    monster's labels."""
    out: list[object] = []
    for param in MONSTERS:
        key = str(param.values[0])
        for name, (good, bad) in {**COMMON, **CASES[key]}.items():
            for case in (good if kind == "good" else bad):
                values = (key, name, case) if kind == "good" else (key, name) + tuple(case)
                out.append(
                    pytest.param(*values, marks=param.marks, id=f"{key}.{name}={values[2]!r}")
                )
    return out


def test_every_monster_with_a_settings_file_is_listed_once() -> None:
    listed = [str(param.values[0]) for param in MONSTERS]
    files = sorted(
        file_name[: -len(".schema.json")]
        for file_name in os.listdir(os.path.join(lib.settings.CONFIGS, "monsters"))
        if file_name.endswith(".schema.json")
    )
    assert sorted(listed) == files and sorted(CASES) == files


@pytest.mark.parametrize("key", MONSTERS)
class TestEachMonster:
    """The checks every monster type's settings get: the defaults pass, every setting has cases, a
    fight can change any setting, the stat block lives only in the settings, and it follows the
    monster schema."""
    def test_the_defaults_pass(self, key: str) -> None:
        assert lib.settings.monster(key).as_dict() == defaults(key)

    def test_every_setting_has_cases(self, key: str) -> None:
        assert set(COMMON) | set(CASES[key]) == set(lib.settings.monster_schema(key)["properties"])

    def test_a_fight_can_change_any_setting(self, key: str) -> None:
        for name, (good, _) in {**COMMON, **CASES[key]}.items():
            assert lib.settings.monster(key, {name: good[-1]})[name] == good[-1], name

    # one home for each fact (Joseph, Dec 23)
    def test_its_stat_block_is_only_in_its_settings(self, key: str) -> None:
        assert not os.path.exists(
            os.path.join(os.path.dirname(lib.settings.CONFIGS), "monsters", key + ".json")
        )

    # Joseph, Dec 24: whatever its defaults start from
    def test_it_follows_the_monster_schema(self, key: str) -> None:
        common = lib.settings.load_schema(lib.settings.schema_file("monster"))
        assert (
            set(common["properties"])
            == set(COMMON)
            <= set(lib.settings.monster_schema(key)["properties"])
        )
        lib.settings.check_all(
            {setting: value for setting, value in defaults(key).items() if setting in COMMON},
            common,
        )


@pytest.mark.parametrize("key, name, value", each("good"))
def test_a_good_value(key: str, name: str, value: lib.settings.JsonValue) -> None:
    data = defaults(key)
    data[name] = value
    assert lib.settings.Settings(data, lib.settings.monster_schema(key))[name] == value


@pytest.mark.parametrize("key, name, value, message", each("bad"))
def test_a_bad_value(key: str, name: str, value: lib.settings.JsonValue, message: str) -> None:
    data = defaults(key)
    data[name] = value
    with pytest.raises(lib.settings.SettingError) as raised:
        lib.settings.Settings(data, lib.settings.monster_schema(key))
    assert str(raised.value) == message

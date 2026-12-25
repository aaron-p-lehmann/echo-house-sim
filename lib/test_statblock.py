"""python3 -m pytest lib/test_statblock.py"""

import json
import os
import re
import pathlib

import pytest

import lib.settings
import lib.statblock

pytestmark = [pytest.mark.statblock]


class TestDDB:
    """The brass peryton as D&D Beyond Create Monster fields (statblock.ddb)."""
    def test_fields_in_form_order_and_json_ready(self) -> None:
        form = lib.statblock.ddb("brass_peryton")
        json.dumps(form)
        labels = [label for label, _ in form["fields"]]
        assert labels[:4] == ["Name", "Size", "Type", "Alignment"]
        assert labels.index("Armor Class") < labels.index("Hit Points")
        assert ["DEX", "12 (+1)"] in form["fields"]
        actions = dict(form["sections"])["Actions"]
        assert (
            "Gore. Melee Weapon Attack: +5 to hit, reach 5 ft., one target. Hit: 7 (1d8 + 3)"
            " piercing damage."
            in actions
        )

    def test_dict_and_name_agree_and_text_matches_saved_sheet(self) -> None:
        assert lib.statblock.ddb("brass_peryton") == lib.statblock.ddb(
            lib.statblock.load(os.path.join(lib.statblock.MONSTERS, "brass_peryton.json"))
        )
        assert lib.statblock.ddb_text("brass_peryton") == pathlib.Path(
            lib.statblock.MONSTERS, "..", "brass_peryton_ddb.md"
        ).read_text(encoding="utf-8")


# Monsters whose HP isn't the maximum of their hit dice, and why. Joseph: monsters are at full HP
# (the maximum, not the average) unless he says otherwise.
HP_RULINGS = {
    "mara_banshee": "80, Joseph's pick (NPCs & Entities, Dec 22); 13d8 would be 104",
    "first_warden": "its life is its seals and crystal (The Golem), so it has no hit dice",
    "crystal_golem_first_smash": "its life is its seals and crystal, so it has no hit dice",
}

# every stat block (lib/monsters, or a monster's settings in lib/configs/monsters), with its
# monster's label written out
BLOCKS = [
    pytest.param("brass_peryton", marks=[pytest.mark.peryton]),
    pytest.param("carrionette", marks=[pytest.mark.carrionette]),
    pytest.param("crystal_golem_first_smash", marks=[pytest.mark.golem]),
    pytest.param("first_warden", marks=[pytest.mark.warden]),
    pytest.param("ghoul_poison", marks=[pytest.mark.ghoul]),
    pytest.param("gnashing_deaths_head", marks=[pytest.mark.deaths_head]),
    pytest.param("gremishka", marks=[pytest.mark.gremlin]),
    pytest.param("gremishka_swarm", marks=[pytest.mark.gremlin]),
    pytest.param("iago_drastrom", marks=[pytest.mark.iago]),
    pytest.param("lady_mara_silva", marks=[pytest.mark.mara]),
    pytest.param("mara_banshee", marks=[pytest.mark.banshee]),
    pytest.param("mara_guard", marks=[pytest.mark.mara_guard]),
    pytest.param("mother_scullery", marks=[pytest.mark.mother_scullery]),
    pytest.param("scarecrow", marks=[pytest.mark.scarecrow]),
]


def test_every_stat_block_is_listed_once() -> None:
    assert sorted(str(param.values[0]) for param in BLOCKS) == lib.statblock.keys()


@pytest.mark.parametrize("key", BLOCKS)
def test_hp_is_the_maximum_of_its_hit_dice(key: str) -> None:
    """A monster's HP is the most its hit dice can roll, unless HP_RULINGS gives a reason it
    isn't."""
    if key in HP_RULINGS:
        pytest.skip(HP_RULINGS[key])
    block = lib.statblock.find(key)
    # every die at its highest
    top = sum(
        (-1 if sign == "-" else 1) * (int(count or 1) * int(sides) if sides else int(flat))
        for sign, count, sides, flat in re.findall(
            r"([+-]?)(?:(\d*)d(\d+)|(\d+))", block["hit_dice"].replace(" ", "")
        )
    )
    assert block["hp"] == top, f"{block['name']}: {block['hit_dice']}"


@pytest.mark.parametrize("key", BLOCKS)
# wherever it's kept, lib/monsters or its settings
def test_every_stat_block_renders_for_dnd_beyond(key: str) -> None:
    form = lib.statblock.ddb(key)
    assert dict(form["fields"])["Name"] == lib.statblock.find(key)["name"] and form["sections"]


class Reads(dict[str, lib.settings.JsonValue]):
    """A stat block that notes every field read from it (ddb reads them with [] and .get)."""

    def __init__(self, *a: lib.settings.JsonObject) -> None:
        super().__init__(*a)
        self.read: set[str] = set()

    def __getitem__(self, key: str) -> lib.settings.JsonValue:
        self.read.add(key)
        return super().__getitem__(key)

    def get(self, key: str, default: lib.settings.JsonValue = None) -> lib.settings.JsonValue:
        self.read.add(key)
        return super().get(key, default)


@pytest.mark.settings
# Joseph, Dec 24: so every monster's settings can fill the form
def test_every_field_ddb_reads_is_a_monster_setting() -> None:
    block = Reads(lib.settings.load_defaults(lib.settings.defaults_file("monster")))
    lib.statblock.ddb(block)
    assert block.read <= set(
        lib.settings.load_schema(lib.settings.schema_file("monster"))["properties"]
    )
    assert "legendary" in block.read and "vulnerable" in block.read


# 0 means it doesn't move that way
def test_a_speed_of_0_is_left_off_the_form_but_walking_is_not() -> None:
    plain = lib.settings.load_defaults(lib.settings.defaults_file("monster"))
    assert (
        dict(lib.statblock.ddb(dict(plain, speed=dict(plain["speed"], fly=50)))["fields"])[
            "Movement"
        ]
        == "walk 30 ft., fly 50 ft."
    )
    assert (
        dict(lib.statblock.ddb(dict(plain, speed=dict(plain["speed"], walk=0)))["fields"])[
            "Movement"
        ]
        == "walk 0 ft."
    )


@pytest.mark.parametrize(
    "action, attack",
    [
        # an old stat block in lib/monsters: an attack has a to_hit
        ({"name": "Claw", "to_hit": 3}, True),
        ({"name": "Glare", "text": "Frightened."}, False),
        # a monster with settings: its kind says so, +0 or not
        ({"name": "Claw", "kind": "Melee Weapon", "to_hit": 0}, True),
        ({"name": "Glare", "kind": "", "to_hit": 0}, False),
    ],
)
def test_is_attack(action: lib.settings.JsonObject, attack: bool) -> None:
    """An action is an attack by its to_hit in an old stat block, or by its kind in a monster with
    settings (even at +0)."""
    assert lib.statblock.is_attack(action) is attack


def test_an_action_with_sentinels_renders_as_the_form_wants() -> None:
    """An action from a monster's settings, with 0 and empty text where it has none, renders as an
    attack when its kind says so, and as its name and text when it isn't one."""
    plain = {
        "text": "", "kind": "", "to_hit": 0, "reach": 0, "range": 0, "damage": "", "type": "",
        "extra": "", "extra_type": "", "target": "",
    }
    claw = dict(
        plain, name="Claw", kind="Melee Weapon", to_hit=3, reach=5, damage="2d4+1", type="slashing"
    )
    glare = dict(plain, name="Terrifying Glare", text="One creature it can see.")
    assert lib.statblock.render_action(claw) == (
        "Claw. Melee Weapon Attack: +3 to hit, reach 5 ft., one target. Hit: 6 (2d4 + 1) slashing"
        " damage."
    )
    assert lib.statblock.render_action(glare) == "Terrifying Glare. One creature it can see."

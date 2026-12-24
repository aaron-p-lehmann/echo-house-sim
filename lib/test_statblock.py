"""python3 -m pytest lib/test_statblock.py"""
import json, os, re
import pytest
import statblock

pytestmark = [pytest.mark.statblock]

class TestDDB:
    def test_fields_in_form_order_and_json_ready(self):
        d = statblock.ddb("brass_peryton")
        json.dumps(d)
        labels = [k for k, _ in d["fields"]]
        assert labels[:4] == ["Name", "Size", "Type", "Alignment"]
        assert labels.index("Armor Class") < labels.index("Hit Points")
        assert ["DEX", "12 (+1)"] in d["fields"]
        actions = dict(d["sections"])["Actions"]
        assert "Gore. Melee Weapon Attack: +5 to hit, reach 5 ft., one target. Hit: 7 (1d8 + 3) piercing damage." in actions
    def test_dict_and_name_agree_and_text_matches_saved_sheet(self):
        assert statblock.ddb("brass_peryton") == statblock.ddb(statblock.load(os.path.join(statblock.MONSTERS, "brass_peryton.json")))
        assert statblock.ddb_text("brass_peryton") == open(os.path.join(statblock.MONSTERS, "..", "brass_peryton_ddb.md")).read()

# Monsters whose HP isn't the maximum of their hit dice, and why. Joseph: monsters are at full HP (the maximum, not the
# average) unless he says otherwise.
HP_RULINGS = {
    "mara_banshee": "80, Joseph's pick (NPCs & Entities, Dec 22); 13d8 would be 104",
    "first_warden": "its life is its seals and crystal (The Golem), so it has no hit dice",
    "crystal_golem_first_smash": "its life is its seals and crystal, so it has no hit dice",
}

# every stat block (lib/monsters, or a monster's settings in lib/configs/monsters), with its monster's label written out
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


def test_every_stat_block_is_listed_once():
    assert sorted(p.values[0] for p in BLOCKS) == statblock.keys()


@pytest.mark.parametrize("key", BLOCKS)
def test_hp_is_the_maximum_of_its_hit_dice(key):
    if key in HP_RULINGS: pytest.skip(HP_RULINGS[key])
    m = statblock.find(key)
    top = sum((-1 if s == "-" else 1) * (int(n or 1) * int(d) if d else int(k))   # every die at its highest
              for s, n, d, k in re.findall(r"([+-]?)(?:(\d*)d(\d+)|(\d+))", m["hit_dice"].replace(" ", "")))
    assert m["hp"] == top, f"{m['name']}: {m['hit_dice']}"



@pytest.mark.parametrize("key", BLOCKS)
def test_every_stat_block_renders_for_dnd_beyond(key):   # wherever it's kept, lib/monsters or its settings
    d = statblock.ddb(key)
    assert dict(d["fields"])["Name"] == statblock.find(key)["name"] and d["sections"]

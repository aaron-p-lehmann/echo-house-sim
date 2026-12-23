"""python3 -m pytest lib/test_statblock.py"""
import glob, json, os, re
import pytest
import labels, statblock

pytestmark = labels.marks("statblock")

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

# every stat block in lib/monsters, with its monster's label written out
BLOCKS = [
    pytest.param("angry_spirit", marks=labels.marks("angry-spirit")),
    pytest.param("brass_peryton", marks=labels.marks("peryton")),
    pytest.param("carrionette", marks=labels.marks("carrionette")),
    pytest.param("crystal_golem_first_smash", marks=labels.marks("golem")),
    pytest.param("first_warden", marks=labels.marks("warden")),
    pytest.param("ghoul_poison", marks=labels.marks("ghoul")),
    pytest.param("gnashing_deaths_head", marks=labels.marks("deaths-head")),
    pytest.param("gremishka", marks=labels.marks("gremlin")),
    pytest.param("gremishka_swarm", marks=labels.marks("gremlin")),
    pytest.param("iago_drastrom", marks=labels.marks("iago")),
    pytest.param("lady_mara_silva", marks=labels.marks("mara")),
    pytest.param("mara_banshee", marks=labels.marks("banshee")),
    pytest.param("mara_guard", marks=labels.marks("mara-guard")),
    pytest.param("mother_scullery", marks=labels.marks("mother-scullery")),
    pytest.param("scarecrow", marks=labels.marks("scarecrow")),
]


def test_every_stat_block_is_listed_once():
    files = sorted(os.path.splitext(os.path.basename(f))[0] for f in glob.glob(os.path.join(statblock.MONSTERS, "*.json")))
    assert sorted(p.values[0] for p in BLOCKS) == files


@pytest.mark.parametrize("key", BLOCKS)
def test_hp_is_the_maximum_of_its_hit_dice(key):
    if key in HP_RULINGS: pytest.skip(HP_RULINGS[key])
    m = statblock.load(os.path.join(statblock.MONSTERS, key + ".json"))
    top = sum((-1 if s == "-" else 1) * (int(n or 1) * int(d) if d else int(k))   # every die at its highest
              for s, n, d, k in re.findall(r"([+-]?)(?:(\d*)d(\d+)|(\d+))", m["hit_dice"].replace(" ", "")))
    assert m["hp"] == top, f"{m['name']}: {m['hit_dice']}"


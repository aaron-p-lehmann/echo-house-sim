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

# every stat block in lib/monsters, marked with its monster's label
BLOCKS = [pytest.param(k, id=k, marks=labels.marks(labels.MONSTER_FILES[k]) if k in labels.MONSTER_FILES else ())
          for k in sorted(os.path.splitext(os.path.basename(f))[0] for f in glob.glob(os.path.join(statblock.MONSTERS, "*.json")))]


@pytest.mark.parametrize("key", BLOCKS)
def test_hp_is_the_maximum_of_its_hit_dice(key):
    if key in HP_RULINGS: pytest.skip(HP_RULINGS[key])
    m = statblock.load(os.path.join(statblock.MONSTERS, key + ".json"))
    top = sum((-1 if s == "-" else 1) * (int(n or 1) * int(d) if d else int(k))   # every die at its highest
              for s, n, d, k in re.findall(r"([+-]?)(?:(\d*)d(\d+)|(\d+))", m["hit_dice"].replace(" ", "")))
    assert m["hp"] == top, f"{m['name']}: {m['hit_dice']}"


@pytest.mark.parametrize("key", BLOCKS)
def test_has_a_label(key):
    assert key in labels.MONSTER_FILES
    assert labels.MONSTER_FILES[key] in labels.MONSTERS

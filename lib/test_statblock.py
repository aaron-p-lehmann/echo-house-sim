"""python3 -m unittest test_statblock"""
import glob, json, os, re, unittest
import labels, statblock

LABELS = ("statblock",)

class DDB(unittest.TestCase):
    def test_fields_in_form_order_and_json_ready(self):
        d = statblock.ddb("brass_peryton")
        json.dumps(d)
        labels = [k for k, _ in d["fields"]]
        self.assertEqual(labels[:4], ["Name", "Size", "Type", "Alignment"])
        self.assertLess(labels.index("Armor Class"), labels.index("Hit Points"))
        self.assertIn(["DEX", "12 (+1)"], d["fields"])
        actions = dict(d["sections"])["Actions"]
        self.assertIn("Gore. Melee Weapon Attack: +5 to hit, reach 5 ft., one target. Hit: 7 (1d8 + 3) piercing damage.", actions)
    def test_dict_and_name_agree_and_text_matches_saved_sheet(self):
        self.assertEqual(statblock.ddb("brass_peryton"), statblock.ddb(statblock.load(os.path.join(statblock.MONSTERS, "brass_peryton.json"))))
        self.assertEqual(statblock.ddb_text("brass_peryton"), open(os.path.join(statblock.MONSTERS, "..", "brass_peryton_ddb.md")).read())

# Monsters whose HP isn't the maximum of their hit dice, and why. Joseph: monsters are at full HP (the maximum, not the
# average) unless he says otherwise.
HP_RULINGS = {
    "mara_banshee": "80, Joseph's pick (NPCs & Entities, Dec 22); 13d8 would be 104",
    "first_warden": "its life is its seals and crystal (The Golem), so it has no hit dice",
    "crystal_golem_first_smash": "its life is its seals and crystal, so it has no hit dice",
}

class EveryStatBlock:
    key = None
    def test_hp_is_the_maximum_of_its_hit_dice(self):
        if self.key in HP_RULINGS: self.skipTest(HP_RULINGS[self.key])
        m = statblock.load(os.path.join(statblock.MONSTERS, self.key + ".json"))
        top = sum((-1 if s == "-" else 1) * (int(n or 1) * int(d) if d else int(k))   # every die at its highest
                  for s, n, d, k in re.findall(r"([+-]?)(?:(\d*)d(\d+)|(\d+))", m["hit_dice"].replace(" ", "")))
        self.assertEqual(m["hp"], top, f"{m['name']}: {m['hit_dice']}")
    def test_has_a_label(self):
        self.assertIn(self.key, labels.MONSTER_FILES)
        self.assertIn(labels.MONSTER_FILES[self.key], labels.MONSTERS)

for _f in sorted(glob.glob(os.path.join(statblock.MONSTERS, "*.json"))):
    _k = os.path.splitext(os.path.basename(_f))[0]
    _c = type("StatBlock_" + _k, (EveryStatBlock, unittest.TestCase), {"key": _k, "labels": (labels.MONSTER_FILES.get(_k, "statblock"),)})
    globals()[_c.__name__] = _c
del _f, _k, _c

if __name__ == "__main__": unittest.main()

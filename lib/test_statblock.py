"""python3 -m unittest test_statblock"""
import json, os, unittest
import statblock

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

if __name__ == "__main__": unittest.main()

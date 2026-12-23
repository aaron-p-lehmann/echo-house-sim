"""python3 -m unittest test_armor   (Mara's body in the Tower Chamber; the checks every fight gets are in ../test_fights.py)"""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import armor, labels

LABELS = labels.FIGHTS["tower"]

class Variants(unittest.TestCase):
    def test_freed_and_iago(self):
        self.assertEqual(armor.batch({"held": False, "iago": True}, n=20)["fights"], 20)

if __name__ == "__main__": unittest.main()

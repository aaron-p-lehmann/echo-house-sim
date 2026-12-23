"""python3 -m pytest test_armor.py   (Mara's body in the Tower Chamber; the checks every fight gets are in ../test_fights.py)"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import armor, labels

pytestmark = labels.marks("tower", "mara", "room-26", "present")

class TestVariants:
    def test_freed_and_iago(self):
        assert armor.batch({"held": False, "iago": True}, n=20)["fights"] == 20

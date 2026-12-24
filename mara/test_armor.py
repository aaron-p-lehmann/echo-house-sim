"""python3 -m pytest test_armor.py   (Mara's body in the Tower Chamber; the checks every fight gets
                                     are in ../test_fights.py)"""

import pytest
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import armor

pytestmark = [pytest.mark.mara, pytest.mark.room_26, pytest.mark.present]


class TestVariants:
    def test_freed_and_iago(self):
        assert armor.batch({"held": False, "iago": True}, runs=20)["fights"] == 20

"""python3 -m pytest test_armor.py   (Mara's body in the Tower Chamber; the checks every fight gets
                                     are in ../test_fights.py)"""

import pytest

import mara.armor

pytestmark = [pytest.mark.mara, pytest.mark.room_26, pytest.mark.present]


# Accepted until Joseph's refactor (PR #14): one test in this class
@pytest.mark.end_to_end  # pylint: disable-next=too-few-public-methods
class TestVariants:
    def test_freed_and_iago(self) -> None:
        assert mara.armor.batch({"held": False, "iago": True}, runs=20)["fights"] == 20

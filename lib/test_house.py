"""python3 -m pytest lib/test_house.py"""

import pytest
from lib import house

pytestmark = [pytest.mark.house, pytest.mark.present]


class TestHouse:
    """Room heights, wards and exits as house.py gives them."""
    def test_heights(self):
        assert house.height("2") == 20  # the Foyer is open to the second-floor hall
        assert house.height("5a") == 40  # the tower shaft, four storeys
        assert house.height("14-west") == 10  # the large guest room

    def test_parlor_ward_is_off_the_foyer(self):
        assert house.warded("3")
        assert "3" in house.exits("2")

    def test_guest_room_exits(self):
        assert house.exits("14-west") == {"13", "19"}
        assert house.exits("14-west", indoor=True) == {"13"}  # the balcony is outdoors

    def test_every_exit_is_a_room(self):
        for rid in house.ROOMS:
            for exit_id in house.exits(rid):
                assert exit_id == "outside" or exit_id in house.ROOMS, f"{rid} -> {exit_id}"

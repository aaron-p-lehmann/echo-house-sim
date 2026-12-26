"""python3 -m pytest lib/test_house.py"""

import pytest
import lib.house

pytestmark = [pytest.mark.house, pytest.mark.present]


class TestHouse:
    """Room heights, wards and exits as house.py gives them."""
    def test_heights(self) -> None:
        assert lib.house.height("2") == 20  # the Foyer is open to the second-floor hall
        assert lib.house.height("5a") == 40  # the tower shaft, four storeys
        assert lib.house.height("14-west") == 10  # the large guest room
        assert lib.house.height("31") == 60  # the Amethyst Cavity's own ceiling

    def test_parlor_ward_is_off_the_foyer(self) -> None:
        assert lib.house.warded("3")
        assert "3" in lib.house.exits("2")

    def test_guest_room_exits(self) -> None:
        assert lib.house.exits("14-west") == {"13", "19"}
        assert lib.house.exits("14-west", indoor=True) == {"13"}  # the balcony is outdoors

    def test_every_exit_is_a_room(self) -> None:
        for rid in lib.house.ROOMS:
            for exit_id in lib.house.exits(rid):
                assert exit_id == "outside" or exit_id in lib.house.ROOMS, f"{rid} -> {exit_id}"

"""python3 -m unittest test_house"""
import unittest
import house

LABELS = ("house",)

class House(unittest.TestCase):
    def test_heights(self):
        self.assertEqual(house.height("2"), 20)         # the Foyer is open to the second-floor hall
        self.assertEqual(house.height("5a"), 40)        # the tower shaft, four storeys
        self.assertEqual(house.height("14-west"), 10)   # the large guest room
    def test_parlor_ward_is_off_the_foyer(self):
        self.assertTrue(house.warded("3")); self.assertIn("3", house.exits("2"))
    def test_guest_room_exits(self):
        self.assertEqual(house.exits("14-west"), {"13", "19"})
        self.assertEqual(house.exits("14-west", indoor=True), {"13"})   # the balcony is outdoors
    def test_every_exit_is_a_room(self):
        for rid in house.ROOMS:
            for o in house.exits(rid): self.assertTrue(o == "outside" or o in house.ROOMS, f"{rid} -> {o}")

if __name__ == "__main__": unittest.main()

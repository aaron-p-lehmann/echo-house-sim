# Rooms of Echo House (present day)

One JSON file per room, named by its id, built from Joseph's map (`map/echo_house_present_layout.scad`) by
`python3 -m lib.rooms.build_rooms` from the top folder (needs openscad). Don't edit these by hand: change the map and rerun it. Nothing reads them yet.

- `id`: the Room Directory's number. Rooms sharing a number get a suffix (`6-se`, `14-west`). The tower shaft's
  middle levels are `5b-2` and `5b-3`. Unnumbered spaces on the map (hallway, closets, stairways) use the map's name.
- `name`: the Room Directory's name. `map_name` is set where the map calls it something else (Room 15 is "morning room" there).
- `floor`: -1 the Amethyst Cavity under the basement, 0 basement, 1-3 the house floors, 4 the roof and tower top.
- `squares`: overall width x depth in 5-ft squares. `area`: floor area in squares. `corners`: the outline on the map's grid.
- `exits`: one per door gap in the room's walls: `to` is the room on the other side, a list if the gap meets several,
  or `outside`. `at` is the door's spot on the grid.
- `stairs`, `open_to`: links between floors the map doesn't draw (from the Room Directory). `open_to` is open air:
  the Foyer and the hall above it, and the NE tower's shaft.
- `ceiling_ft`: 10 indoors (Joseph's ruling), but 60 in the Amethyst Cavity (Room 31), whose ceiling rises high enough for the tallest golem (Joseph, PR 37); `outdoors`: porch, balcony, widow's walk. `ward`: a ward keeps monsters out (the Parlor). `hearth_stack`: the chimney stack (Estate Metaphysics).

The home for everything else about a room is the Room Directory (Present Day) doc.

# Rooms of Echo House (present day)

One JSON file per room, for sims that need a room's shape. The home for rooms is the
Room Directory (Present Day) doc; these files hold only what a fight needs from it, and
the doc wins where they differ.

- `id`: the doc's room number. Rooms sharing a number get a suffix (`6-nw`, `14-east`); the tower shaft's
  middle levels are `5b-2` and `5b-3`.
- `floor`: 1-3 are the house floors, 4 the roof and tower top, 0 the cellars, -1 and -2 the buried tower and the cavity.
- `squares`: width x depth in map squares, as the doc gives them. `area` (in squares) is only set for
  irregular rooms, where `squares` is the overall size.
- `ceiling_ft`: 10 for every indoor room (Joseph's ruling). `open_to` lists rooms that share open air with it
  (the Foyer and the hall above; the tower shaft), so a flyer there has more height.
- `exits`, `stairs`: only the connections the doc states. The rest are on the map and aren't filled in yet.
- `hearth_stack`: the chimney stack (Estate Metaphysics).

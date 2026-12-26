# Echo House maps

Joseph's OpenSCAD maps, copied from his Echo House folder on 2026-12-13. They are the single source for room geometry:
`lib/rooms/build_rooms.py` reads `echo_house_present_layout.scad` (through openscad) and writes `lib/rooms/*.json`,
so edit the map here and rerun `python3 -m lib.rooms.build_rooms` from the repo root.

- `echo_house_present_layout.scad`: the present-day house, with the Amethyst Cavity (Room 31) as a floor of its own below the basement (Joseph, PR 37). `echo_house_antiquity_layout.scad`: the fortress.
- `map_modeller.scad`, `echo_house_features.scad`: shared modules both layouts include.
- `make_pngs.sh`: one PNG per floor of both houses into `plans/`. `SCAD=openscad ./make_pngs.sh 2000` on Linux (headless: `SCAD="xvfb-run -a openscad"`).

- Joseph, 2026-12-13: the house faces the other way (Room 15 faces south). Every compass word in these files was flipped to match the docs; the geometry is unchanged, so +y on the grid now runs south.

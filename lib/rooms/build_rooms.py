"""Rebuild lib/rooms/*.json from Joseph's map, echo_house_present_layout.scad (needs openscad).
python3 -m lib.rooms.build_rooms [map folder, default map/ in this repo]
Geometry and doors come from the map; names, hearths and the links the map doesn't draw
(stairs between floors, the open tower shaft) come from the Room Directory (Present Day) doc."""

import json
import os
import re
import subprocess
import sys
import tempfile
import pathlib

import lib.grid
import lib.jsonfmt
import lib.settings

FLOORS = {"cavity": -1, "basement": 0, "first": 1, "second": 2, "third": 3, "attic": 4}
# map name -> (id, name in the Room Directory, hearth stack)
ROOMS = {
    "porch": ("1", "Porch", None),
    "foyer": ("2", "Foyer", 3),
    "parlor": ("3", "Parlor", 4),
    "gallery": ("4", "Gallery", 3),
    "tower base": ("5a", "Tower Base", None),
    "southeast sitting room": ("6-se", "Smoking Room", 1),
    "northeast sitting room": ("6-ne", "Billiard Room", 1),
    "west sitting room": ("6-w", "Trophy Room", 4),
    "conservatory": ("7", "Conservatory", 2),
    "ballroom": ("8", "Ballroom", 2),
    "first floor hall": ("9", "First-Floor Hall", 4),
    "kitchen": ("10", "Kitchen", 6),
    "dining room": ("11", "Dining Room", 5),
    "music room": ("12", "Music Room", 5),
    "tower heights a": ("5b-2", "Tower Heights (second-floor level)", None),
    "second floor hall": ("13", "Second-Floor Hall", None),
    "stair guest bedroom": ("14-stair", "Stair-side guest bedroom", 4),
    "west guest bedroom": ("14-west", "West guest bedroom (the large guest room)", 5),
    "east guest bedroom": ("14-east", "East guest bedroom", 1),
    "morning room": ("15", "Master's Library", 1),
    "master bedroom": ("16", "Master Bedroom", 2),
    "master bathroom": ("17", "Master Bath", 6),
    "office": ("18", "Office", 5),
    "exterior balcony": ("19", "Balcony", None),
    "small guest room": ("68", "Small guest room", 3),
    "tower heights 2": ("5b-3", "Tower Heights (third-floor level)", None),
    "third floor hall": ("20", "Third-Floor Hall", None),
    "agatha's bedroom": ("21-agatha", "Agatha's bedroom", 1),
    "victro's bedroom": ("21-victro", "Victro's bedroom", 1),
    "family room": ("22", "Family Room", 5),
    "children's bedroom": ("23", "Children's Bedroom", 6),
    "nursery": ("24", "Nursery", 2),
    "widow's walk": ("25", "Widow's Walk", None),
    "tower chamber": ("26", "Tower Chamber", None),
    "wine cellar": ("27", "Wine Cellar", None),
    "storage": ("28", "Storage", None),
    "buried ruins": ("29", "Buried Ruins", None),
    "buried tower": ("30", "Buried Tower", None),
    "amethyst cavity": ("31", "Amethyst Cavity", None),
}
OUTDOORS = {"1", "19", "25"}
SHAFT = ["5a", "5b-2", "5b-3", "26"]  # the NE tower's open stone shaft
EXTRA: dict[str, lib.settings.JsonObject] = {  # links the map doesn't draw, from the Room Directory
    "2": {"open_to": ["13"], "stairs": ["13"]},
    "13": {"open_to": ["2"], "stairs": ["2"]},
    "back-stairway": {"stairs": ["27"]},
    "27": {"stairs": ["back-stairway"]},
    "second-floor-stair": {"stairs": ["20"]},
    "third-floor-stair": {"stairs": ["25"]},
    "25": {"stairs": ["third-floor-stair"]},
    "3": {"ward": True},  # the Parlor ward keeps monsters and malevolent spirits out
    "30": {
        "stairs": ["31"],
        "note": "The face-staircase leads down to Room 31, the Amethyst Cavity.",
    },
    # Joseph, PR 37: the ceiling drops low beside the tower and rises again in the upper right,
    # high enough for the tallest golem (55-60 ft at the Heart smash: The Golem)
    "31": {
        "stairs": ["30"],
        "ceiling_ft": 60,
        "note": "The face-staircase comes down inside the buried tower, in the lower-left corner."
        " Beside it the ceiling drops low (the cover in the golem fights); in the upper right it"
        " rises to 60 ft, high enough for the tallest golem, which stands there.",
    },
}
# door gaps whose far side isn't a room on the map: the second-floor stair's landing on the third
# floor is commented out
DOOR_TO = {(3, (6.5, 8)): "second-floor-stair"}


def dump(folder: str) -> tuple[lib.settings.JsonValue, lib.settings.JsonValue]:
    """Every floor's rooms and furniture from the map in folder, as openscad echoes them."""
    src = os.path.join(folder, "echo_house_present_layout.scad")
    with tempfile.TemporaryDirectory() as tmp_dir:
        scad = os.path.join(tmp_dir, "dump.scad")
        pathlib.Path(scad).write_text(
            f'FLOOR="none";\ninclude <{src}>\n'
            'echo(DUMP=[["cavity",cavity],["basement",basement],["first",first_floor],'
            '["second",second_floor],["third",third_floor],["attic",attic]]);\n'
            'echo(FURNITURE=[["second",f2_furniture]]);\n',
            encoding="utf-8",
        )
        out = os.path.join(tmp_dir, "x.echo")
        subprocess.run(["openscad", "-o", out, scad], check=True, capture_output=True, cwd=folder)
        lines = pathlib.Path(out).read_text(encoding="utf-8").split("ECHO: ")

    def val(key: str) -> lib.settings.JsonValue:
        found = next(line for line in lines if line.startswith(key + " = "))
        value = found.split(" = ", 1)[1].strip()
        return json.loads(re.sub(r"\b(nan|undef|-?inf)\b", "null", value))

    return val("DUMP"), val("FURNITURE")


def on_edge(point: lib.grid.Point, poly: list[lib.grid.Point], eps: float = 1e-6) -> bool:
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
        cross = (bx - ax) * (point[1] - ay) - (by - ay) * (point[0] - ax)
        if (
            abs(cross) < eps
            and min(ax, bx) - eps <= point[0] <= max(ax, bx) + eps
            and min(ay, by) - eps <= point[1] <= max(ay, by) + eps
        ):
            return True
    return False


def inside(point: lib.grid.Point, poly: list[lib.grid.Point]) -> bool:  # ray casting
    count, px, py, is_inside = len(poly), point[0], point[1], False
    for index in range(count):
        (ax, ay), (bx, by) = poly[index], poly[index - 1]
        if (ay > py) != (by > py) and px < (bx - ax) * (py - ay) / (by - ay) + ax:
            is_inside = not is_inside
    return is_inside


def build(folder: str, out_dir: str) -> tuple[list[lib.settings.JsonObject], list[str]]:
    """Writes a room file for each room on the map into out_dir, with exits worked out from the
    doors; returns the rooms and a list of problems found."""
    floors, furniture = dump(folder)
    rooms = map_rooms(floors)
    issues = find_exits(rooms)
    for room in rooms:
        path = os.path.join(out_dir, f"{room['id']}.json")
        pathlib.Path(path).write_text(
            lib.jsonfmt.dumps(room_data(room, furniture)), encoding="utf-8"
        )
    return rooms, issues


def map_rooms(floors: lib.settings.JsonValue) -> list[lib.settings.JsonObject]:
    """Every room on the map's floors: its id, map name, floor, corners and door points."""
    rooms: list[lib.settings.JsonObject] = []
    for floor, rs in floors:
        for room in rs:
            name, corners, doors = room[0], [corner[:2] for corner in room[1]], room[3]
            rid = ROOMS.get(name, (re.sub(r"[^a-z0-9]+", "-", name).strip("-"),))[0]
            rooms.append(
                {
                    "id": rid,
                    "map_name": name,
                    "floor": FLOORS[floor],
                    "corners": corners,
                    "doors": [door[0][:2] for door in doors],
                }
            )
    return rooms


def find_exits(rooms: list[lib.settings.JsonObject]) -> list[str]:
    """Gives each room its exits; returns the problems found (doors not on their own room's
    walls)."""
    issues: list[str] = []
    # a door joins every room on its floor whose wall it sits in, whichever room's list holds it
    for room in rooms:
        floor = [peer for peer in rooms if peer["floor"] == room["floor"]]
        room["exits"] = room_exits(room, floor)
        issues += [
            f"{room['id']}: door at {point} isn't on its own walls"
            for point in room["doors"]
            if not on_edge(point, room["corners"])
        ]
    return issues


def room_exits(
    room: lib.settings.JsonObject, floor: list[lib.settings.JsonObject]
) -> list[lib.settings.JsonObject]:
    """The room's exits: each door on its floor that sits in its walls, and where it goes."""
    pts = {tuple(point) for peer in floor for point in peer["doors"]}
    exits: list[lib.settings.JsonObject] = []
    for point in sorted(pts):
        if not on_edge(point, room["corners"]):
            continue
        other = [
            peer["id"] for peer in floor if peer is not room and on_edge(point, peer["corners"])
        ]
        to = (
            other[0]
            if len(other) == 1
            else other or DOOR_TO.get((room["floor"], point), "outside")
        )
        exits.append({"to": to, "at": list(point)})
    return exits


def area_of(corners: list[lib.grid.Point]) -> float:
    """The area inside the corners, in squares."""
    return (
        abs(
            sum(
                x0 * y1 - x1 * y0
                for (x0, y0), (x1, y1) in zip(corners, corners[1:] + corners[:1])
            )
        )
        / 2
    )


def room_data(
    room: lib.settings.JsonObject, furniture: lib.settings.JsonValue
) -> lib.settings.JsonObject:
    """What goes in the room's file: its name, size, hearth, links from the Room Directory, exits,
    corners and the furniture in it."""
    xs = [corner[0] for corner in room["corners"]]
    ys = [corner[1] for corner in room["corners"]]
    _, name, hearth = ROOMS.get(room["map_name"], (None, room["map_name"].capitalize(), None))
    data: lib.settings.JsonObject = {
        "id": room["id"],
        "name": name,
        "floor": room["floor"],
        "squares": [max(xs) - min(xs), max(ys) - min(ys)],
        "area": area_of(room["corners"]),
    }
    if hearth:
        data["hearth_stack"] = hearth
    if room["id"] in OUTDOORS:
        data["outdoors"] = True
    else:
        data["ceiling_ft"] = 10
    if room["id"] in SHAFT:
        data["open_to"] = [room_id for room_id in SHAFT if room_id != room["id"]]
    data.update(EXTRA.get(room["id"], {}))
    data["exits"], data["corners"] = room["exits"], room["corners"]
    if room["map_name"] != name.lower():
        data["map_name"] = room["map_name"]
    mine = [
        {"name": piece_name, "lo": lo[:2], "hi": hi[:2]}
        for fl, fs in furniture
        if FLOORS[fl] == room["floor"]
        for piece_name, lo, hi in fs
        if inside([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2], room["corners"])
    ]
    if mine:
        data["furniture"] = mine  # blocks sight and movement (lo, hi: corners in squares)
    return data


def main() -> None:
    """The command line (see the top of this file)."""
    here = os.path.dirname(os.path.abspath(__file__))
    folder = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "..", "map")
    rooms, issues = build(os.path.abspath(folder), here)
    print(f"{len(rooms)} rooms")
    print(*issues, sep="\n")


if __name__ == "__main__":
    main()

"""Rebuild lib/rooms/*.json from Joseph's map, echo_house_present_layout.scad (needs openscad).
python3 lib/rooms/build_rooms.py [map folder, default map/ in this repo]
Geometry and doors come from the map; names, hearths and the links the map doesn't draw
(stairs between floors, the open tower shaft) come from the Room Directory (Present Day) doc."""

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jsonfmt

FLOORS = {"basement": 0, "first": 1, "second": 2, "third": 3, "attic": 4}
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
}
OUTDOORS = {"1", "19", "25"}
SHAFT = ["5a", "5b-2", "5b-3", "26"]  # the NE tower's open stone shaft
EXTRA = {  # links the map doesn't draw, from the Room Directory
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
        "note": "The face-staircase leads down to Room 31, the Amethyst Cavity (not on the map).",
    },
}
# door gaps whose far side isn't a room on the map: the second-floor stair's landing on the third
# floor is commented out
DOOR_TO = {(3, (6.5, 8)): "second-floor-stair"}


def dump(folder):
    """Every floor's rooms and furniture from the map in folder, as openscad echoes them."""
    src = os.path.join(folder, "echo_house_present_layout.scad")
    with tempfile.TemporaryDirectory() as t:
        scad = os.path.join(t, "dump.scad")
        Path(scad).write_text(
            f'FLOOR="none";\ninclude <{src}>\n'
            'echo(DUMP=[["basement",basement],["first",first_floor],["second",second_floor],'
            '["third",third_floor],["attic",attic]]);\n'
            'echo(FURNITURE=[["second",f2_furniture]]);\n',
            encoding="utf-8",
        )
        out = os.path.join(t, "x.echo")
        subprocess.run(["openscad", "-o", out, scad], check=True, capture_output=True, cwd=folder)
        lines = Path(out).read_text(encoding="utf-8").split("ECHO: ")

    def val(key):
        found = next(line for line in lines if line.startswith(key + " = "))
        value = found.split(" = ", 1)[1].strip()
        return json.loads(re.sub(r"\b(nan|undef|-?inf)\b", "null", value))

    return val("DUMP"), val("FURNITURE")


def on_edge(p, poly, eps=1e-6):
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
        cross = (bx - ax) * (p[1] - ay) - (by - ay) * (p[0] - ax)
        if (
            abs(cross) < eps
            and min(ax, bx) - eps <= p[0] <= max(ax, bx) + eps
            and min(ay, by) - eps <= p[1] <= max(ay, by) + eps
        ):
            return True
    return False


def inside(p, poly):  # ray casting
    n, x, y, c = len(poly), p[0], p[1], False
    for i in range(n):
        (ax, ay), (bx, by) = poly[i], poly[i - 1]
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            c = not c
    return c


def build(folder, out_dir):
    """Writes a room file for each room on the map into out_dir, with exits worked out from the
    doors; returns the rooms and a list of problems found."""
    rooms = []
    floors, furniture = dump(folder)
    for floor, rs in floors:
        for r in rs:
            name, corners, doors = r[0], [c[:2] for c in r[1]], r[3]
            rid = ROOMS.get(name, (re.sub(r"[^a-z0-9]+", "-", name).strip("-"),))[0]
            rooms.append(
                {
                    "id": rid,
                    "map_name": name,
                    "floor": FLOORS[floor],
                    "corners": corners,
                    "doors": [d[0][:2] for d in doors],
                }
            )
    issues = []
    # a door joins every room on its floor whose wall it sits in, whichever room's list holds it
    for r in rooms:
        floor = [o for o in rooms if o["floor"] == r["floor"]]
        pts = {tuple(p) for o in floor for p in o["doors"]}
        r["exits"] = []
        for p in sorted(pts):
            if not on_edge(p, r["corners"]):
                continue
            other = [o["id"] for o in floor if o is not r and on_edge(p, o["corners"])]
            to = other[0] if len(other) == 1 else other or DOOR_TO.get((r["floor"], p), "outside")
            r["exits"].append({"to": to, "at": list(p)})
        issues += [
            f"{r['id']}: door at {p} isn't on its own walls"
            for p in r["doors"]
            if not on_edge(p, r["corners"])
        ]
    for r in rooms:
        xs, ys = [c[0] for c in r["corners"]], [c[1] for c in r["corners"]]
        a = (
            abs(
                sum(
                    x0 * y1 - x1 * y0
                    for (x0, y0), (x1, y1) in zip(r["corners"], r["corners"][1:] + r["corners"][:1])
                )
            )
            / 2
        )
        _, name, hearth = ROOMS.get(r["map_name"], (None, r["map_name"].capitalize(), None))
        d = {
            "id": r["id"],
            "name": name,
            "floor": r["floor"],
            "squares": [max(xs) - min(xs), max(ys) - min(ys)],
            "area": a,
        }
        if hearth: d["hearth_stack"] = hearth  # noqa: E701  # pylint: disable=multiple-statements
        if r["id"] in OUTDOORS:
            d["outdoors"] = True
        else:
            d["ceiling_ft"] = 10
        if r["id"] in SHAFT:
            d["open_to"] = [s for s in SHAFT if s != r["id"]]
        d.update(EXTRA.get(r["id"], {}))
        d["exits"], d["corners"] = r["exits"], r["corners"]
        if r["map_name"] != name.lower():
            d["map_name"] = r["map_name"]
        mine = [
            {"name": n, "lo": lo[:2], "hi": hi[:2]}
            for fl, fs in furniture
            if FLOORS[fl] == r["floor"]
            for n, lo, hi in fs
            if inside([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2], r["corners"])
        ]
        if mine:
            d["furniture"] = mine  # blocks sight and movement (lo, hi: corners in squares)
        path = os.path.join(out_dir, f"{r['id']}.json")
        Path(path).write_text(jsonfmt.dumps(d), encoding="utf-8")
    return rooms, issues


def main():
    """The command line (see the top of this file)."""
    here = os.path.dirname(os.path.abspath(__file__))
    folder = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "..", "map")
    rooms, issues = build(os.path.abspath(folder), here)
    print(f"{len(rooms)} rooms")
    print(*issues, sep="\n")


if __name__ == "__main__":
    main()

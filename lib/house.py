"""Echo House as data for any sim: the rooms in rooms/*.json (built from map/ by
rooms/build_rooms.py). house.room("2"), house.height("2") -> 20, house.exits("14-west") -> {"13",
"19"}"""

import glob
import json
import os
from pathlib import Path

ROOMS = {
    r["id"]: r
    for r in (
        json.loads(Path(f).read_text(encoding="utf-8"))
        for f in glob.glob(
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "rooms", "*.json")
        )
    )
}


def room(rid):
    return ROOMS[rid]


def height(rid):
    """Feet of open air above the floor: 10 per storey, more where the room is open to the floors
    above."""
    floors = [ROOMS[rid]["floor"]] + [ROOMS[o]["floor"] for o in ROOMS[rid].get("open_to", [])]
    return 10 * (max(floors) - ROOMS[rid]["floor"] + 1)


def exits(rid, indoor=False):
    """The rooms its doors open onto ("outside" for an outer door); indoor=True leaves out anything
    outdoors."""
    out = set()
    for e in ROOMS[rid]["exits"]:
        out.update(e["to"] if isinstance(e["to"], list) else [e["to"]])
    if indoor:
        out = {o for o in out if o != "outside" and not ROOMS[o].get("outdoors")}
    return out


def warded(rid):
    return bool(ROOMS[rid].get("ward"))

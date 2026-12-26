"""Echo House as data for any sim: the rooms in rooms/*.json (built from map/ by
rooms/build_rooms.py). house.room("2"), house.height("2") -> 20, house.exits("14-west") -> {"13",
"19"}"""

import glob
import json
import os
import pathlib
import typing

if typing.TYPE_CHECKING:
    import lib.settings

ROOMS: dict[str, "lib.settings.JsonObject"] = {
    data["id"]: data
    for data in (
        json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        for path in glob.glob(
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "rooms", "*.json")
        )
    )
}


def room(rid: str) -> "lib.settings.JsonObject":
    return ROOMS[rid]


def height(rid: str) -> int:
    """Feet of open air above the floor: its ceiling (10 ft unless its file says otherwise: the
    Amethyst Cavity's is 60), plus 10 for each storey above it that it's open to."""
    floors: list[int] = [ROOMS[rid]["floor"]] + [
        ROOMS[other_id]["floor"] for other_id in ROOMS[rid].get("open_to", [])
    ]
    ceiling: int = ROOMS[rid].get("ceiling_ft", 10)
    return 10 * (max(floors) - floors[0]) + ceiling


def exits(rid: str, indoor: bool = False) -> set[str]:
    """The rooms its doors open onto ("outside" for an outer door); indoor=True leaves out anything
    outdoors."""
    out: set[str] = set()
    for door in ROOMS[rid]["exits"]:
        out.update(door["to"] if isinstance(door["to"], list) else [door["to"]])
    if indoor:
        out = {
            room_id
            for room_id in out
            if room_id != "outside" and not ROOMS[room_id].get("outdoors")
        }
    return out


def warded(rid: str) -> bool:
    return bool(ROOMS[rid].get("ward"))

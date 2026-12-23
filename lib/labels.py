"""Test labels, as pytest markers: run only the tests for a monster, a room, a fight or the engine.

    ./run_tests.sh ghoul room-4        every test marked ghoul or room-4 (python3 -m pytest -m "ghoul or room-4")
    ./run_tests.sh --labels            every label, and what it covers
    ./run_tests.sh                     everything (what GitHub runs)

A test module marks its tests with `pytestmark = labels.marks("engine")` (a class can do the same, and a single test
takes @pytest.mark.<label>). The labels for each fight are in FIGHTS below, so a fight's own tests and the shared checks
in test_fights.py agree. Rooms go by number only (room-10, not kitchen). The root conftest.py registers every label as
a marker, so a misspelt one is an error."""
import pytest

# What each kind of label means. A label not listed here is a mistake, and the runner says so.
ENGINE = {
    "engine": "lib/engine.py: dice, attacks, death saves, opportunity attacks, healing, concentration, the turn loop",
    "haunts": "lib/haunts.py: resistances, parts, fear, lair actions, the edge (falls, legendary actions) and its brains",
    "grid": "lib/grid.py: distance, line of sight, paths",
    "house": "lib/house.py and lib/rooms: the map's rooms, heights and exits",
    "statblock": "lib/statblock.py and lib/monsters: stat blocks",
    "lineup": "lineup.py: fights in a row, rests, carrying the party over",
    "shared": "test_fights.py: the checks every lineup fight gets",
    "golem-engine": "golem/golem_sim: the golem's own engine",
}
MONSTERS = {
    "warden": "the first warden", "deaths-head": "the gnashing death's heads", "gremlin": "the gremlins (gremishkas)",
    "ghoul": "Joseph's poison ghouls", "mother-scullery": "Mother Scullery", "carrionette": "the carrionettes",
    "scarecrow": "the scarecrows", "iago": "Iago Drastrom", "banshee": "Mara's banshee", "mara": "Lady Mara Silva",
    "mara-guard": "Mara's guards", "peryton": "the brass peryton", "golem": "the crystal golem",
    "angry-spirit": "the angry spirit stat block",
}
# lib/monsters/<file>.json -> its monster label
MONSTER_FILES = {
    "angry_spirit": "angry-spirit", "brass_peryton": "peryton", "carrionette": "carrionette",
    "crystal_golem_first_smash": "golem", "first_warden": "warden", "ghoul_poison": "ghoul",
    "gnashing_deaths_head": "deaths-head", "gremishka": "gremlin", "gremishka_swarm": "gremlin",
    "iago_drastrom": "iago", "lady_mara_silva": "mara", "mara_banshee": "banshee", "mara_guard": "mara-guard",
    "mother_scullery": "mother-scullery", "scarecrow": "scarecrow",
}
ROOMS = {   # by number only (Joseph, Dec 23: a room is used for different things in different eras); the names are today's use
    "room-2": "the Foyer", "room-4": "the Gallery", "room-5a": "the tower shaft", "room-10": "the Kitchen",
    "room-15": "the Master's Library", "room-22": "the Family Room", "room-23": "the Children's Bedroom",
    "room-26": "the Tower Chamber", "room-27": "the Wine Cellar", "room-30": "the face-stairs",
    "room-31": "the Amethyst Cavity", "grounds": "the grounds (no room number)",
}

ERAS = {   # Joseph, Dec 23: which era of the house a fight belongs to (Mara's breakfast echo is present)
    "present": "the present-day house (Room Directory (Present Day))",
    "antiquity": "Mara's fortress (Room Directory (Antiquity))",
}

# lineup.py's fights -> their labels: the fight's name, its monsters and its room.
FIGHTS = {
    "gallery": ("gallery", "warden", "deaths-head", "room-4", "present"),
    "gremlins": ("gremlins", "gremlin", "room-27", "present"),
    "gremlins stronger": ("gremlins", "gremlin", "room-27", "present"),
    "ghouls": ("ghouls", "ghoul", "room-22", "present"),
    "scullery": ("scullery", "mother-scullery", "room-10", "present"),
    "spirits": ("spirits", "carrionette", "scarecrow", "room-23", "present"),
    "iago": ("iago", "grounds", "present"),
    "banshee stairs": ("banshee", "room-30", "present"),
    "breakfast": ("breakfast", "mara", "mara-guard", "room-15", "present"),
    "tower": ("tower", "mara", "room-26", "present"),
    "golem": ("golem", "room-31", "present"),
    "peryton foyer": ("peryton", "room-2", "present"),
    "peryton tower": ("peryton", "room-5a", "present"),
}
FIGHT_NAMES = {n for labels in FIGHTS.values() for n in labels[:1]}
KNOWN = set(ENGINE) | set(MONSTERS) | set(ROOMS) | set(ERAS) | FIGHT_NAMES



def marks(*names):
    """The pytest markers for these labels, for pytestmark or pytest.param(marks=...)."""
    unknown = set(names) - KNOWN
    if unknown: raise ValueError(f"Unknown test label(s) {', '.join(sorted(unknown))}. Run ./run_tests.sh --labels for the list.")
    return [getattr(pytest.mark, n) for n in names]


def described():
    """Every label with what it covers, for registering the markers."""
    out = {**ENGINE, **MONSTERS, **ROOMS, **ERAS, **{n: "the " + n + " fight" for n in FIGHT_NAMES - set(ENGINE) - set(MONSTERS) - set(ROOMS)}}
    return out


def listing():
    lines = ["Labels (./run_tests.sh LABEL ... runs every test with any of them):"]
    for title, group in (("The engine and shared code", ENGINE), ("Monsters", MONSTERS), ("Rooms, by number (what each is used for today)", ROOMS), ("Eras", ERAS)):
        lines.append(f"  {title}:"); lines += [f"    {k:18} {v}" for k, v in group.items()]
    lines.append("  Fights: " + ", ".join(sorted(FIGHT_NAMES)))
    return "\n".join(lines)


if __name__ == "__main__": print(listing())

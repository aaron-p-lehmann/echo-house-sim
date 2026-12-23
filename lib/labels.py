"""Test labels: run only the tests for a monster, a room, a fight or the engine.

    ./run_tests.sh ghoul room-4        every test labelled ghoul or room-4 (a test runs if it has ANY of them)
    ./run_tests.sh --labels            every label, and what it covers
    ./run_tests.sh                     everything (what GitHub runs)

A test's labels are its module's LABELS, plus its class's `labels`, plus any @tag(...) on the test itself.
The labels for each fight are in FIGHTS below, so a fight's own tests and the shared checks in test_fights.py
agree. Names in ALIASES (room names) stand for the label they point to.

As a test runner (run_tests.sh uses it in place of `python3 -m unittest`):
    python3 ../lib/labels.py test_gallery test_house     runs those modules' tests that match TEST_LABELS
TEST_LABELS is a comma-separated list; empty or unset runs every test."""
import os, sys, unittest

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
ROOMS = {
    "room-2": "the Foyer", "room-4": "the Gallery", "room-5a": "the tower shaft", "room-10": "the Kitchen",
    "room-15": "the Master's Library", "room-22": "the Family Room", "room-23": "the Children's Bedroom",
    "room-26": "the Tower Chamber", "room-27": "the Wine Cellar", "room-30": "the face-stairs",
    "room-31": "the Amethyst Cavity", "grounds": "the grounds (no room number)",
}
ALIASES = {"foyer": "room-2", "tower-shaft": "room-5a", "kitchen": "room-10", "library": "room-15",
           "family-room": "room-22", "childrens-bedroom": "room-23", "bedroom": "room-23", "tower-chamber": "room-26",
           "wine-cellar": "room-27", "cellar": "room-27", "face-stairs": "room-30", "stairs": "room-30",
           "amethyst-cavity": "room-31", "cavity": "room-31", "gremishka": "gremlin", "scullery-monster": "mother-scullery"}

# lineup.py's fights -> their labels: the fight's name, its monsters and its room.
FIGHTS = {
    "gallery": ("gallery", "warden", "deaths-head", "room-4"),
    "gremlins": ("gremlins", "gremlin", "room-27"),
    "gremlins stronger": ("gremlins", "gremlin", "room-27"),
    "ghouls": ("ghouls", "ghoul", "room-22"),
    "scullery": ("scullery", "mother-scullery", "room-10"),
    "spirits": ("spirits", "carrionette", "scarecrow", "room-23"),
    "iago": ("iago", "grounds"),
    "banshee stairs": ("banshee", "room-30"),
    "breakfast": ("breakfast", "mara", "mara-guard", "room-15"),
    "tower": ("tower", "mara", "room-26"),
    "golem": ("golem", "room-31"),
    "peryton foyer": ("peryton", "room-2"),
    "peryton tower": ("peryton", "room-5a"),
}
FIGHT_NAMES = {n for labels in FIGHTS.values() for n in labels[:1]}
KNOWN = set(ENGINE) | set(MONSTERS) | set(ROOMS) | FIGHT_NAMES


def tag(*names):
    """@tag("haunts") on a test method or class adds labels to it."""
    def mark(obj):
        obj.__labels__ = tuple(getattr(obj, "__labels__", ())) + names; return obj
    return mark


def wanted(text=None):
    """The labels asked for (TEST_LABELS, or text), with aliases followed. Raises ValueError on a label nobody uses."""
    text = os.environ.get("TEST_LABELS", "") if text is None else text
    out = set()
    for w in (w.strip().lower() for w in text.replace(" ", ",").split(",")):
        if not w: continue
        w = ALIASES.get(w, w)
        if w not in KNOWN: raise ValueError(f"Unknown test label {w!r}. Run ./run_tests.sh --labels for the list.")
        out.add(w)
    return out


def labels_of(test):
    """Every label on one test: its module's LABELS, its class's labels and __labels__, and its method's __labels__."""
    cls = type(test); method = getattr(cls, test._testMethodName, None)
    mod = sys.modules.get(cls.__module__)
    found = set(getattr(mod, "LABELS", ())) | set(getattr(cls, "labels", ())) | set(getattr(cls, "__labels__", ()))
    return found | set(getattr(method, "__labels__", ()))


def flatten(suite):
    for t in suite:
        if isinstance(t, unittest.TestSuite): yield from flatten(t)
        else: yield t


def select(suite, want):
    """The tests of suite that carry any of want (all of them if want is empty)."""
    return unittest.TestSuite(t for t in flatten(suite) if not want or labels_of(t) & want)


def listing():
    lines = ["Labels (./run_tests.sh LABEL ... runs every test with any of them):"]
    for title, group in (("The engine and shared code", ENGINE), ("Monsters", MONSTERS), ("Rooms", ROOMS)):
        lines.append(f"  {title}:"); lines += [f"    {k:18} {v}" for k, v in group.items()]
    lines.append("  Fights: " + ", ".join(sorted(FIGHT_NAMES)))
    lines.append("  Room names you can use instead: " + ", ".join(f"{k} ({v})" for k, v in sorted(ALIASES.items())))
    return "\n".join(lines)


def main(argv):
    if not argv or argv[0] == "--labels": print(listing()); return 0
    try: want = wanted()
    except ValueError as e: print(e, file=sys.stderr); return 2
    if argv[0] == "--check": return 0   # run_tests.sh: are the labels in TEST_LABELS all real?
    sys.path.insert(0, os.getcwd())
    suite = select(unittest.defaultTestLoader.loadTestsFromNames(argv), want)
    if not suite.countTestCases(): print("  (no tests here with those labels)"); return 0
    return 0 if unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful() else 1


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))

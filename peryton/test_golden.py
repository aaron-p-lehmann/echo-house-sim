"""Pins the sim's seeded output, so a refactor that should change nothing provably changes nothing.
python3 -m pytest peryton/test_golden.py           check
python3 -m peryton.test_golden --update      rewrite golden.json after a change you meant to make"""

import json
import os
import sys
import pathlib

import pytest

import lib.jsonfmt
import peryton.peryton

pytestmark = [
    pytest.mark.end_to_end,
    pytest.mark.peryton,
    pytest.mark.room_2,
    pytest.mark.room_5a,
    pytest.mark.present,
]

HERE = os.path.dirname(os.path.abspath(__file__))
GOLDEN = os.path.join(HERE, "golden.json")
VARIANTS = json.loads(pathlib.Path(HERE, "scenarios", "variants.json").read_text(encoding="utf-8"))
EXTRA: dict[str, peryton.peryton.JsonObject] = {
    "tower shove": {"tactics": {"tower_shove": True}},
    "no upstairs reach (readied attacks)": {"tactics": {"upstairs_reach": False}},
    "Thun grapples the fallen peryton": {"tactics": {"grappler": "Thun"}},
    "flees with its legendary Dash": {"peryton": {"flee_with_legendary": True}},
    "heat metal talons": {"peryton": {"heat_metal": "2d8"}},
}


def current() -> peryton.peryton.JsonObject:
    """What golden.json pins: the counts of 300 fights for every variant, and the logs of a few
    seeded fights."""
    out = {
        "batch": {
            name: peryton.peryton.batch(cfg, 300) for name, cfg in {**VARIANTS, **EXTRA}.items()
        },
        "logs": {
            f"{name} seed {seed}": peryton.peryton.one_fight(cfg, seed)["log"]
            for name, cfg in (
                ("default", {}),
                ("table", VARIANTS["Table tactics (Booming Blade, javelins, Laughter + Mockery)"]),
                ("shove", EXTRA["tower shove"]),
            )
            for seed in (1, 2, 3, 4, 5)
        },
    }
    pinned: peryton.peryton.JsonObject = json.loads(json.dumps(out))
    return pinned


# Accepted until Joseph's refactor (PR #14): one test in this class
# pylint: disable-next=too-few-public-methods
class TestGolden:
    def test_unchanged(self) -> None:
        want, got = json.loads(pathlib.Path(GOLDEN).read_text(encoding="utf-8")), current()
        for part in want:
            for key in want[part]:
                assert want[part][key] == got[part][key], f"{part}: {key}"


if __name__ == "__main__":
    if "--update" in sys.argv:
        pathlib.Path(GOLDEN).write_text(lib.jsonfmt.dumps(current()), encoding="utf-8")
        print("golden.json written")
    else:
        print(__doc__)

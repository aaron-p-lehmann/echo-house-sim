"""Pins the sim's seeded output, so a refactor that should change nothing provably changes nothing.
python3 -m pytest test_golden.py           check
python3 test_golden.py --update            rewrite golden.json after a change you meant to make"""

import pytest
import json
import os
import sys
import peryton

pytestmark = [pytest.mark.peryton, pytest.mark.room_2, pytest.mark.room_5a, pytest.mark.present]

HERE = os.path.dirname(os.path.abspath(__file__))
GOLDEN = os.path.join(HERE, "golden.json")
VARIANTS = json.load(open(os.path.join(HERE, "scenarios", "variants.json")))
EXTRA = {
    "tower shove": {"tactics": {"tower_shove": True}},
    "no upstairs reach (readied attacks)": {"tactics": {"upstairs_reach": False}},
    "Thun grapples the fallen peryton": {"tactics": {"grappler": "Thun"}},
    "flees with its legendary Dash": {"peryton": {"flee_with_legendary": True}},
    "heat metal talons": {"peryton": {"heat_metal": "2d8"}},
}


def current():
    out = {
        "batch": {k: peryton.batch(cfg, 300) for k, cfg in {**VARIANTS, **EXTRA}.items()},
        "logs": {
            f"{k} seed {s}": peryton.one_fight(cfg, s)["log"]
            for k, cfg in (
                ("default", {}),
                ("table", VARIANTS["Table tactics (Booming Blade, javelins, Laughter + Mockery)"]),
                ("shove", EXTRA["tower shove"]),
            )
            for s in (1, 2, 3, 4, 5)
        },
    }
    return json.loads(json.dumps(out))


class TestGolden:
    def test_unchanged(self):
        want, got = json.load(open(GOLDEN)), current()
        for part in want:
            for k in want[part]:
                assert want[part][k] == got[part][k], f"{part}: {k}"


if __name__ == "__main__":
    if "--update" in sys.argv:
        open(GOLDEN, "w", encoding="utf-8").write(
            json.dumps(current(), indent=2, ensure_ascii=False) + "\n"
        )
        print("golden.json written")
    else:
        print(__doc__)

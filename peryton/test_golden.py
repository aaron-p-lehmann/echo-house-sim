"""Pins the sim's seeded output, so a refactor that should change nothing provably changes nothing.
python3 -m unittest test_golden            check
python3 test_golden.py --update            rewrite golden.json after a change you meant to make"""
import json, os, sys, unittest
import peryton, gallery

LABELS = ("peryton", "room-2", "room-5a", "room-4", "deaths-head")   # gallery.py here is the chase's own Gallery stage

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
GALLERY = {
    "asleep": dict(awake=False), "awake": dict(awake=True), "short rest": dict(awake=True, rest=True),
    "long rest": dict(awake=True, long_rest=True), "parlor rest": dict(awake=True, long_rest=True, full_hp=True),
    "shove": dict(awake=True, shove=True), "warden": dict(awake=True, warden=True),
    "warden stagger": dict(awake=True, warden=True, stagger="always"),
}

def current():
    out = {"batch": {k: peryton.batch(cfg, 300) for k, cfg in {**VARIANTS, **EXTRA}.items()},
           "logs": {f"{k} seed {s}": peryton.one_fight(cfg, s)["log"]
                    for k, cfg in (("default", {}), ("table", VARIANTS["Table tactics (Booming Blade, javelins, Laughter + Mockery)"]),
                                   ("shove", EXTRA["tower shove"])) for s in (1, 2, 3, 4, 5)},
           "gallery": {k: gallery.run(n=150, **kw) for k, kw in GALLERY.items()}}
    return json.loads(json.dumps(out))

class Golden(unittest.TestCase):
    def test_unchanged(self):
        want, got = json.load(open(GOLDEN)), current()
        for part in want:
            for k in want[part]:
                self.assertEqual(want[part][k], got[part][k], f"{part}: {k}")

if __name__ == "__main__":
    if "--update" in sys.argv: json.dump(current(), open(GOLDEN, "w"), indent=0); print("golden.json written")
    else: unittest.main()

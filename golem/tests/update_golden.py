"""Write tests/golden.json: a hash of every scenario's results over 60 seeds.
Run after an intended rule change:  python3 -m tests.update_golden"""

import hashlib
import json

from golem_sim.fight import campaign
from tests.helpers import PARTY, ROOT
import jsonfmt

GOLDEN = ROOT / "tests" / "golden.json"


def fingerprints():
    """A short hash of 60 fights for every scenario file, and for each first_smash one on the blood
    test stage too."""
    out = {}
    for f in sorted((ROOT / "scenarios").glob("*.json")):
        base = json.loads(f.read_text())
        for stage in [None] + (["first_smash_blood"] if base.get("stage") == "first_smash" else []):
            sc = {**base, **({"stage": stage} if stage else {})}
            h = hashlib.sha256()
            for i in range(60):
                h.update(json.dumps(campaign(PARTY, sc, i)[0], sort_keys=True).encode())
            out[f.name + (":" + stage if stage else "")] = h.hexdigest()[:16]
    return out


if __name__ == "__main__":
    GOLDEN.write_text(jsonfmt.dumps(fingerprints()))
    print("wrote", GOLDEN)

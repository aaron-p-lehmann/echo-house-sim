"""Write tests/golden.json: a hash of every scenario's results over 60 seeds.
Run after an intended rule change:  python3 -m tests.update_golden"""

import hashlib
import json

import golem.golem_sim.fight
import golem.tests.helpers
import lib.jsonfmt

GOLDEN = golem.tests.helpers.ROOT / "tests" / "golden.json"


def fingerprints() -> dict[str, str]:
    """A short hash of 60 fights for every scenario file, and for each golem_first_smash one on the
    blood test fight too (its key ends :first_smash_blood)."""
    out = {}
    for path in sorted((golem.tests.helpers.ROOT / "scenarios").glob("*.json")):
        base = json.loads(path.read_text())
        blood = ["first_smash_blood"] if base["fight"] == "golem_first_smash" else []
        for stage in [None] + blood:
            sc = {**base, **({"fight": f"golem_{stage}"} if stage else {})}
            hasher = hashlib.sha256()
            for seed in range(60):
                hasher.update(
                    json.dumps(
                        golem.golem_sim.fight.campaign(golem.tests.helpers.PARTY, sc, seed)[0],
                        sort_keys=True,
                    ).encode()
                )
            out[path.name + (":" + stage if stage else "")] = hasher.hexdigest()[:16]
    return out


if __name__ == "__main__":
    GOLDEN.write_text(lib.jsonfmt.dumps(fingerprints()))
    print("wrote", GOLDEN)

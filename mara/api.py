"""The Mara sim as one function, for a web page or REST API: JSON in, JSON out, no printing or
files. simulate({"overrides": {"guards": 2, "haste": "always", "sword": 1, "tactics": {...}},
"fights": 2000, "seed": 1, "log": false})
"""

import lib.settings
import mara.mara


def simulate(req: lib.settings.JsonObject) -> lib.settings.JsonObject:
    over, seed = req.get("overrides", {}), req.get("seed", 1)
    return (
        mara.mara.one_fight(over, seed)
        if req.get("log")
        else mara.mara.batch(over, req.get("fights", 2000), seed)
    )

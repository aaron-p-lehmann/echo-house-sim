"""The ghouls sim as one function, for a web page or REST API: JSON in, JSON out, no printing or
files. simulate({"overrides": {...}, "fights": 2000, "seed": 1, "log": false})"""

import ghouls.ghouls
import lib.settings


def simulate(req: lib.settings.JsonObject) -> lib.settings.JsonObject:
    over, seed = req.get("overrides", {}), req.get("seed", 1)
    return (
        ghouls.ghouls.one_fight(over, seed)
        if req.get("log")
        else ghouls.ghouls.batch(over, req.get("fights", 2000), seed)
    )

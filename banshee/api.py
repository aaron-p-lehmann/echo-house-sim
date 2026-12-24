"""The banshee sim as one function, for a web page or REST API: JSON in, JSON out, no printing or
files. simulate({"overrides": {...}, "fights": 2000, "seed": 1, "log": false})"""

import banshee.banshee
import lib.settings


def simulate(req: lib.settings.JsonObject) -> lib.settings.JsonObject:
    over, seed = req.get("overrides", {}), req.get("seed", 1)
    return (
        banshee.banshee.one_fight(over, seed)
        if req.get("log")
        else banshee.banshee.batch(over, req.get("fights", 2000), seed)
    )

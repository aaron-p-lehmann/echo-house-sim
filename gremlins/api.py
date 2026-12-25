"""The gremlins sim as one function, for a web page or REST API: JSON in, JSON out, no printing or
files. simulate({"overrides": {...}, "fights": 2000, "seed": 1, "log": false})"""

import gremlins.gremlins
import lib.settings


def simulate(req: lib.settings.JsonObject) -> lib.settings.JsonObject:
    over, seed = req.get("overrides", {}), req.get("seed", 1)
    return (
        gremlins.gremlins.one_fight(over, seed)
        if req.get("log")
        else gremlins.gremlins.batch(over, req.get("fights", 2000), seed)
    )

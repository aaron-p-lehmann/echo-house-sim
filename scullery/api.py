"""The scullery sim as one function, for a web page or REST API: JSON in, JSON out, no printing or
files. simulate({"overrides": {...}, "fights": 2000, "seed": 1, "log": false})"""

import scullery.scullery


def simulate(req):
    over, seed = req.get("overrides", {}), req.get("seed", 1)
    return (
        scullery.scullery.one_fight(over, seed)
        if req.get("log")
        else scullery.scullery.batch(over, req.get("fights", 2000), seed)
    )

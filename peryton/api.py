"""The peryton sim as one function, for a web page or REST API: JSON in, JSON out, no printing or
files. simulate({"overrides": {"peryton": {...}, "party": {...}, "tactics": {...}}, "fights": 2000,
"seed": 1, "log": false}) -> the batch summary (peryton.batch); with "log": true, one fight blow by
blow instead (peryton.one_fight).
"""

import peryton.peryton


def simulate(
    req: peryton.peryton.JsonObject,
) -> peryton.peryton.OneFight | dict[str, float]:
    cfg, seed = req.get("overrides", {}), req.get("seed", 1)
    return (
        peryton.peryton.one_fight(cfg, seed)
        if req.get("log")
        else peryton.peryton.batch(cfg, req.get("fights", 2000), seed)
    )

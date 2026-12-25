"""The spirits sim as one function, for a web page or REST API: JSON in, JSON out, no printing or
files. simulate({"party": ["Thun", ...], "level": 2, "overrides": {...}, "fights": 2000, "seed": 1,
"log": false}) party (names, in marching order) and level default to Joseph's party at level 2;
overrides are the fight's settings.
"""

import lib.engine
import lib.settings
import party.load
import spirits.spirits


def simulate(req: lib.settings.JsonObject) -> lib.settings.JsonObject:
    over, seed = req.get("overrides", {}), req.get("seed", 1)
    party_names, level = req.get("party", party.load.PARTY), req.get("level", 2)
    return (
        spirits.spirits.one_fight(lib.engine.party_units(level, party_names), over, seed)
        if req.get("log")
        else spirits.spirits.batch(party_names, level, over, req.get("fights", 2000), seed)
    )

"""The spirits sim as one function, for a web page or REST API: JSON in, JSON out, no printing or
files. simulate({"party": ["Thun", ...], "level": 2, "overrides": {...}, "fights": 2000, "seed": 1,
"log": false}) party (names, in marching order) and level default to Joseph's party at level 2;
overrides are the fight's settings.
"""

from lib import engine
from party.load import PARTY
from spirits.spirits import batch, one_fight


def simulate(req):
    over, seed = req.get("overrides", {}), req.get("seed", 1)
    party_names, level = req.get("party", PARTY), req.get("level", 2)
    return (
        one_fight(engine.party_units(level, party_names), over, seed)
        if req.get("log")
        else batch(party_names, level, over, req.get("fights", 2000), seed)
    )

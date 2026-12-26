"""Paths to the data the sims share: party/ (characters, plans, built parties) and lib/."""

import pathlib

SIM = pathlib.Path(__file__).resolve().parent.parent
PARTY = SIM / "party"
LIB = SIM / "lib"


def party_file(level: int) -> pathlib.Path:
    """The built party at a level: party/parties/party_l<level>.json."""
    return PARTY / "parties" / f"party_l{level}.json"

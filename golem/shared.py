"""Paths to the data the sims share: party/ (characters, plans, built parties) and lib/."""

import pathlib

SIM = pathlib.Path(__file__).resolve().parent.parent
PARTY = SIM / "party"
LIB = SIM / "lib"

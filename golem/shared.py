"""Paths to the code and data the sims share: ../party (characters, plans, built parties) and
../lib."""

import sys
from pathlib import Path

SIM = Path(__file__).resolve().parent.parent
PARTY = SIM / "party"
LIB = SIM / "lib"
for p in (PARTY, LIB):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

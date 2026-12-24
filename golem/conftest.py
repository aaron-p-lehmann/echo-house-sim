"""Puts ../party and ../lib on the path for the golem tests."""

import sys
from pathlib import Path

SIM = Path(__file__).resolve().parent.parent
for folder in (SIM / "party", SIM / "lib"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

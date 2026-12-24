"""Stage mutations (blood, wicker, mist, heart...). A stage file lists the ones it uses by name.

Each mutation is a class that overrides whichever hooks it needs. self.fight is the Fight, so a
mutation can use its rng, log(), pcs, seals, crystal, hurt(), save(), check() and so on.
To add one: write a subclass in this folder and register it in MUTATIONS.
"""

from .blood_mutation import BloodMutation
from .mist_mutation import MistMutation
from .heart_mutation import HeartMutation
from .wicker_mutation import WickerMutation
from .poppets import Poppets

# name used in golems/*.json -> class
MUTATIONS = {
    "blood_mutation": BloodMutation,
    "mist_mutation": MistMutation,
    "heart_mutation": HeartMutation,
    "wicker_mutation": WickerMutation,
    "poppets": Poppets,
}

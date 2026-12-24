"""Every stage mutation by the name golems/*.json use for it (MUTATIONS)."""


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

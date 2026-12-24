"""Stage mutations (blood, wicker, mist, heart...). A stage file lists the ones it uses by name.

Each mutation is a class that overrides whichever hooks it needs. self.fight is the Fight, so a
mutation can use its rng, log(), pcs, seals, crystal, hurt(), save(), check() and so on.
To add one: write a subclass in this folder and register it in MUTATIONS.
"""


class Mutation:
    """The base stage mutation: every hook leaves the fight as it is until a subclass overrides it;
    settings override DEFAULTS."""

    # Each hook takes what a mutation's own version needs; these do-nothing versions use none of it.
    # pylint: disable=unused-argument
    DEFAULTS = {}  # every setting, overridable per stage or scenario under
    # "mutation_settings": {"<mutation name>": {...}}

    def __init__(self, fight, settings=None):
        self.fight = fight
        self.settings = {**self.DEFAULTS, **(settings or {})}

    def round_start(self):
        pass  # top of each round

    def golem_turn_start(self):
        pass  # after the legendary pool refills, before shake-off

    def pc_turn_start(self, pc):
        # start of a conscious character's turn (e.g. a save against the web)
        pass

    def lair_action(self):
        return False  # True = it used this round's lair action (instead of the Quake)

    def legendary(self):
        return False  # after a creature's turn; True = it spent legendary actions

    def target_damage(self, pc, target, physical, magic):
        # damage about to hit a seal, the crystal or the body -> (physical, magic)
        return physical, magic

    def attack_disadvantage(self, pc):
        # True = pc's attacks are at disadvantage (e.g. its poppet has hold of them)
        return False

    def turn_end(self, actor):
        # after any creature's turn (a PC, the golem, or a mutation's creature)
        pass

    def ground_target(self, pc):
        # a ground character's target instead of the usual one (e.g. "cage")
        return None

    def swat_focus(self):
        return None  # a ground character the golem swats prone before any climber

    def climb_dc_extra(self, pc):
        # added to this climber's climb DC (e.g. the Heart: pieces carried)
        return 0

    def climber_skips(self, pc, seal):
        # a climber leaves this seal alone (e.g. the Heart: no piece in hand)
        return False

    def sword_hit(self, pc, crit, saved):
        # after the sword hits pc (an attack, or a sweep; saved = they made the save)
        pass

    def blown(self, pc, how):
        # True = a slow fall (flying, Feather Fall, Slow Fall) is blown away instead
        return False

    def heal_amount(self, healer, pc, amount):
        return amount  # healing about to land on pc (e.g. the mist damps it)

    def absorb_fire(self, pc, amount=0):
        # True = this mutation takes fire damage meant for pc (a burning poppet)
        return False

    def obscures(self, pc, target):
        # True = pc can't see target from where they are (ground attacks at disadvantage)
        return False

    def before_smash(self, pc, target):
        # True = a climber spends their action on something first (finding a seal)
        return False

    def knockoff_adv(self, pc):
        return 0  # -1: pc has disadvantage on the swat's knock-off save

    def after_swat(self, pc):
        return False  # pc was just swatted off the golem onto the ground

    def prisoner_turn(self, pc):
        # True = pc, held by this mutation, spent their turn on it (smashing out of a cage)
        return False

    def climber_action(self, pc):
        # True = a climber spent their action on this mutation first (fighting their poppet)
        return False

    def spot_turn(self, pc):
        # True = pc spent their turn on this mutation's job (marking seals in the blood)
        return False

    def submerges(self, pc):
        # True = pc is under something they can't speak in (prone in deep blood)
        return False

    def actors(self):
        # extra creatures (e.g. wicker poppets): objects with .name, .init and .turn()
        return []


MUTATIONS = {}  # name used in golems/*.json -> class

from .blood_mutation import BloodMutation  # noqa: E402  (registered below)
from .mist_mutation import MistMutation  # noqa: E402
from .heart_mutation import HeartMutation  # noqa: E402
from .wicker_mutation import WickerMutation  # noqa: E402
from .poppets import Poppets  # noqa: E402

MUTATIONS["blood_mutation"] = BloodMutation
MUTATIONS["mist_mutation"] = MistMutation
MUTATIONS["heart_mutation"] = HeartMutation
MUTATIONS["wicker_mutation"] = WickerMutation
MUTATIONS["poppets"] = Poppets

"""Barovia's blood mutation. Works on any stage that lists "blood_mutation" (built 2026-11-28).

So far it has only the obscuring part.

The lair action on even rounds spreads the blood: from then on the seals are heavily obscured.
Ground attacks on seals and the crystal are at disadvantage (Faerie Fire doesn't help), and a
climber spends their action finding each seal before they can smash it (The Golem: opening a
seal in the blood takes a full action). Still to add (Open Questions, Barovia): the blood as web on characters, the blood-draw legendary action,
and the seals being uncovered after a draw until the blood spreads again.
"""
from . import Mutation


class BloodMutation(Mutation):
    def lair_action(self):
        f = self.fight
        if f.round % 2 == 0:
            if not f.seals_obscured:
                f.log("Lair: blood pours from the ceiling and walls; the seals are hidden")
            f.seals_obscured = True
            return True
        return False

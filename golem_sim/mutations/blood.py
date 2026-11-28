"""Barovia's blood, obscuring part only (a first check, 2026-11-28).

The lair action on even rounds spreads the blood: from then on the seals are heavily obscured.
Ground attacks on seals and the crystal are at disadvantage (Faerie Fire doesn't help), and a
climber spends their action finding each seal before they can smash it (The Golem: opening a
seal in the blood takes a full action). Not modelled yet: the blood as web, the blood draw.
"""
from . import Mutation


class BloodObscure(Mutation):
    def lair_action(self):
        f = self.fight
        if f.round % 2 == 0:
            if not f.seals_obscured:
                f.log("Lair: blood pours from the ceiling and walls; the seals are hidden")
            f.seals_obscured = True
            return True
        return False

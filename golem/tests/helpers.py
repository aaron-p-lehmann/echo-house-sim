"""Helpers for building small fights with chosen dice."""

import json
import random
import pathlib

import golem.shared
import golem.golem_sim.fight

ROOT = pathlib.Path(__file__).parent.parent
PARTY = json.loads((golem.shared.PARTY / "parties" / "party_l2.json").read_text())


class ScriptedRng(random.Random):
    # randint returns queued values first (in order), then falls back to a seeded generator.
    # Note: every d20 draws two numbers (for advantage/disadvantage), so queue a d20 twice.
    def __init__(self, *values):
        super().__init__(0)
        self.queue = list(values)

    def randint(self, a, b):
        return self.queue.pop(0) if self.queue else super().randint(a, b)


# Accepted until Joseph's refactor (PR #14): a test helper with a keyword per setting
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def make_fight(
    party=("Thun", "Blaze", "G'Norma", "Nokka"),
    strategies=None,
    stage="first_smash",
    rules=None,
    golem_settings=None,
    stats=None,
    dice=(),
    level=2,
):
    """A fresh Fight on round 1 whose next dice rolls are `dice`."""
    sc = {
        "name": "test",
        "stage": stage,
        "party": list(party),
        "strategies": strategies or {},
        "rules": rules or {},
        "golem": golem_settings or {},
        "stats": stats or {},
    }
    party_data = (
        PARTY
        if level == 2
        else json.loads((golem.shared.PARTY / "parties" / f"party_l{level}.json").read_text())
    )
    fight = golem.golem_sim.fight.Fight(party_data, sc, 0)
    fight.rng = ScriptedRng(*dice)
    fight.round = 1
    return fight


def pc(fight, name):
    return next(character for character in fight.pcs if character.name == name)

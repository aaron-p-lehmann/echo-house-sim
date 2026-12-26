"""Helpers for building small fights with chosen dice."""

import collections.abc
import json
import random
import pathlib

import golem.shared
import golem.golem_sim.fight
import golem.golem_sim.mutations.mutation
import golem.golem_sim.pc
import golem.golem_sim.settings
import lib.settings

ROOT = pathlib.Path(__file__).parent.parent
PARTY: lib.settings.JsonObject = json.loads(
    (golem.shared.PARTY / "parties" / "party_l2.json").read_text()
)


class ScriptedRng(random.Random):
    # randint returns queued values first (in order), then falls back to a seeded generator.
    # Note: every d20 draws two numbers (for advantage/disadvantage), so queue a d20 twice.
    def __init__(self, *values: int) -> None:
        super().__init__(0)
        self.queue = list(values)

    def randint(self, a: int, b: int) -> int:
        return self.queue.pop(0) if self.queue else super().randint(a, b)


# Accepted until Joseph's refactor (PR #14): a test helper with a keyword per setting
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def make_fight(
    party: collections.abc.Iterable[str] = ("Thun", "Blaze", "G'Norma", "Nokka"),
    strategies: lib.settings.JsonObject | None = None,
    fight: str = "golem_first_smash",
    rules: lib.settings.JsonObject | None = None,
    golem_settings: lib.settings.JsonObject | None = None,
    stats: lib.settings.JsonObject | None = None,
    dice: collections.abc.Iterable[int] = (),
    level: int = 2,
) -> golem.golem_sim.fight.Fight:
    """A fresh Fight on round 1 whose next dice rolls are `dice`: the fight (lib/configs/fights)
    with rules, golem_settings (its golem_tactics) and stats (changes to its golem, a monster) on
    top."""
    groups = golem.golem_sim.settings.fight(fight)["groups"]
    entry = groups[0]["monsters"][0]
    entry["monster"] = lib.settings.merge(entry["monster"], stats or {})
    sc = {
        "name": "test",
        "fight": fight,
        "level": level,
        "party": list(party),
        "strategies": strategies or {},
        "changes": {
            "rules": rules or {},
            "golem_tactics": golem_settings or {},
            "groups": groups,
        },
    }
    party_data = (
        PARTY
        if level == 2
        else json.loads((golem.shared.PARTY / "parties" / f"party_l{level}.json").read_text())
    )
    battle = golem.golem_sim.fight.Fight(party_data, sc, 0)
    battle.rng = ScriptedRng(*dice)
    battle.round = 1
    return battle


def golem_actions(*names: str) -> list[lib.settings.JsonObject]:
    """The golem's actions with these names, from its stat block (monsters/crystal_golem)."""
    block = lib.settings.monster("crystal_golem").as_dict()
    return [action for action in block["actions"] if action["name"] in names]


def pc(fight: golem.golem_sim.fight.Fight, name: str) -> golem.golem_sim.pc.PC:
    return next(character for character in fight.pcs if character.name == name)


def queue_dice(fight: golem.golem_sim.fight.Fight, *values: int) -> None:
    """Make the fight's next dice rolls `values` (the fight must come from make_fight)."""
    rng = fight.rng
    assert isinstance(rng, ScriptedRng)
    rng.queue = list(values)


def mutation[MutationKind: golem.golem_sim.mutations.mutation.Mutation](
    fight: golem.golem_sim.fight.Fight, index: int, kind: type[MutationKind]
) -> MutationKind:
    """The fight's mutation at index, checked to be the kind the test expects."""
    found = fight.mutations[index]
    assert isinstance(found, kind)
    return found

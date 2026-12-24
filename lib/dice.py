"""Dice for the sims, from a given random number generator (each fight has its own)."""

import random
import re
import typing

if typing.TYPE_CHECKING:
    import lib.settings


# A Protocol names only what next_round uses, so it has no other methods
# pylint: disable-next=too-few-public-methods
class RoundKeeper(typing.Protocol):
    """A fight that counts its rounds (lib/engine.py's, or the peryton's own): its round, its
    result once it has one, its tactics (with max_rounds) and its log."""
    round: int
    result: str | None
    tactics: "lib.settings.JsonObject"

    def log(self, *parts: object) -> None: ...


def roll(rng: random.Random, expr: str, crit: bool = False) -> int:
    """Rolls a dice expression ("2d6+3"); a crit doubles the dice, not the modifier."""
    total = 0
    for sign, count, sides, flat in re.findall(r"([+-]?)(?:(\d*)d(\d+)|(\d+))", expr):
        value = (
            sum(rng.randint(1, int(sides)) for _ in range(int(count or 1) * (2 if crit else 1)))
            if sides
            else int(flat)
        )
        total += -value if sign == "-" else value
    return total


def d20(rng: random.Random, adv: int = 0) -> int:
    """A d20: the higher of two with advantage (adv > 0), the lower with disadvantage (adv < 0)."""
    first, second = rng.randint(1, 20), rng.randint(1, 20)
    return max(first, second) if adv > 0 else min(first, second) if adv < 0 else first


def next_round(fight: RoundKeeper) -> bool:
    """Starts fight's next round -> True; past the round limit it's a timeout instead -> False."""
    fight.round += 1
    if fight.round > fight.tactics["max_rounds"]:
        fight.result = "timeout"
        return False
    fight.log(f"-- Round {fight.round}")
    return True

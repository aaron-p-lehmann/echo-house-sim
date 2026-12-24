"""Dice for the sims, from a given random number generator (each fight has its own)."""

import re


def roll(rng, expr, crit=False):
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


def d20(rng, adv=0):
    """A d20: the higher of two with advantage (adv > 0), the lower with disadvantage (adv < 0)."""
    first, second = rng.randint(1, 20), rng.randint(1, 20)
    return max(first, second) if adv > 0 else min(first, second) if adv < 0 else first


def next_round(fight):
    """Starts fight's next round -> True; past the round limit it's a timeout instead -> False."""
    fight.round += 1
    if fight.round > fight.tactics["max_rounds"]:
        fight.result = "timeout"
        return False
    fight.log(f"-- Round {fight.round}")
    return True

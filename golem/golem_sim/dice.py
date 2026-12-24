"""Dice helpers. Every function takes a random.Random so runs are reproducible."""

import re


def roll(rng, expr):
    """Roll a dice string like "2d8+4" (or "1d6", "4") -> the integer total."""
    total = 0
    for sign, part in re.findall(r"([+-]?)\s*(\d+d\d+|\d+)", expr.replace(" ", "")):
        if "d" in part:
            n, size = map(int, part.split("d"))
            value = sum(rng.randint(1, size) for _ in range(n))
        else:
            value = int(part)
        total += -value if sign == "-" else value
    return total


def d20(rng, adv=0):
    # adv > 0 advantage, < 0 disadvantage, 0 straight -> the kept d20
    a, b = rng.randint(1, 20), rng.randint(1, 20)
    return max(a, b) if adv > 0 else min(a, b) if adv < 0 else a


def test(rng, bonus, dc, adv=0):
    # d20 + bonus against dc -> (total, margin); margin >= 0 is a success
    total = d20(rng, adv) + bonus
    return total, total - dc


def attack(rng, bonus, ac, adv=0):
    # attack roll -> (hit, crit, natural roll); nat 20 always hits, nat 1 always misses
    nat = d20(rng, adv)
    return (nat == 20 or (nat != 1 and nat + bonus >= ac)), nat == 20, nat


def damage(rng, dice, bonus=0, crit=False):
    # "1d6", 4, crit -> damage with dice doubled on a crit
    if crit:
        dice = "+".join(f"{2 * int(n)}d{s}" for n, s in re.findall(r"(\d+)d(\d+)", dice))
    return max(0, roll(rng, dice) + bonus)

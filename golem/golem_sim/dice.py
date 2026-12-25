"""Dice helpers. Every function takes a random.Random so runs are reproducible."""

import random
import re


def roll(rng: random.Random, expr: str) -> int:
    """Roll a dice string like "2d8+4" (or "1d6", "4") -> the integer total."""
    total = 0
    for sign, part in re.findall(r"([+-]?)\s*(\d+d\d+|\d+)", expr.replace(" ", "")):
        if "d" in part:
            count, size = map(int, part.split("d"))
            value = sum(rng.randint(1, size) for _ in range(count))
        else:
            value = int(part)
        total += -value if sign == "-" else value
    return total


def d20(rng: random.Random, adv: int = 0) -> int:
    # adv > 0 advantage, < 0 disadvantage, 0 straight -> the kept d20
    first, second = rng.randint(1, 20), rng.randint(1, 20)
    return max(first, second) if adv > 0 else min(first, second) if adv < 0 else first


def test(rng: random.Random, bonus: int, dc: int, adv: int = 0) -> tuple[int, int]:
    # d20 + bonus against dc -> (total, margin); margin >= 0 is a success
    total = d20(rng, adv) + bonus
    return total, total - dc


def attack(rng: random.Random, bonus: int, ac: int, adv: int = 0) -> tuple[bool, bool, int]:
    # attack roll -> (hit, crit, natural roll); nat 20 always hits, nat 1 always misses
    nat = d20(rng, adv)
    return (nat == 20 or (nat != 1 and nat + bonus >= ac)), nat == 20, nat


def damage(rng: random.Random, dice: str, bonus: int = 0, crit: bool = False) -> int:
    # "1d6", 4, crit -> damage with dice doubled on a crit
    if crit:
        dice = "+".join(
            f"{2 * int(count)}d{size}" for count, size in re.findall(r"(\d+)d(\d+)", dice)
        )
    return max(0, roll(rng, dice) + bonus)

"""A hit, as every engine deals it (Joseph's loop, PR 58): one part per damage type. Each part is
published as "hit" on its target, whose subscribers can change it (resistance, immunity); if it's
still above 0, it's published as "damage", whose subscribers can change it too (Undead Fortitude,
a failed death save for someone down), and the engine's own take() takes it off. What a hit leaves
behind once all its parts are dealt (dropping, massive damage, concentration) is the engine's."""

import collections.abc

import lib.events


# Accepted until Joseph's refactor (PR #14): a hit's facts, each its own keyword
# pylint: disable-next=too-many-arguments
def deal(
    target: lib.events.Publisher,
    parts: list[tuple[str, int]],
    source: str,
    take: collections.abc.Callable[[int], int],
    *,
    fight: object,
    magic: bool = False,
    was_down: bool = False,
    **facts: object,
) -> int:
    """Deals parts (damage by type) from source to target, part by part: "hit", then "damage" if
    it's above 0, then take(amount) -> what it took. fight is the fight dealing it (a rule filed by
    another fight ignores it); magic: whether the source is magical; was_down: whether target was
    down when the hit began; facts: more for "hit" (attacker, weapon, crit). -> the total taken."""
    taken = 0
    for damage_type, amount in parts:
        hit_data: lib.events.Data = {
            "fight": fight,
            "type": damage_type,
            "damage": amount,
            "source": source,
            "magic": magic,
            **facts,
        }
        target.publish("hit", hit_data)
        if hit_data["damage"] <= 0:
            continue
        damage_data: lib.events.Data = {
            "fight": fight,
            "type": damage_type,
            "amount": hit_data["damage"],
            "source": source,
            "magic": magic,
            "was_down": was_down,
        }
        target.publish("damage", damage_data)
        taken += take(damage_data["amount"])
    return taken

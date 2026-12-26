"""python3 -m pytest lib/test_hits.py   (lib/hits.py: a hit, part by part)"""

import pytest
import lib.events
import lib.hits
import lib.testkit

pytestmark = [pytest.mark.events]


def halving(
    _subscription: lib.events.Subscription,
    _subscriber: lib.events.Subscriber,
    _publisher: lib.events.Publisher,
    _resubscribed: list[lib.events.Subscription],
    data: lib.events.Data,
) -> tuple[bool, lib.events.Data]:
    """Halves a fire part of a hit."""
    if data["type"] == "fire":
        data["damage"] //= 2
    return True, {}


def test_each_part_is_a_hit_then_its_damage_then_taken() -> None:
    """Two parts: "hit" and "damage" for the first, then for the second; take() gets each part
    after the hit's subscribers, and the total is what take() took."""
    target = lib.events.Publisher()
    target.subscribe(lib.events.Subscription(lib.events.Subscriber(), {"hit": halving}))
    heard = lib.testkit.listen(target, "hit", "damage")
    took: list[int] = []

    def take(amount: int) -> int:
        took.append(amount)
        return amount

    total = lib.hits.deal(
        target, [("slashing", 5), ("fire", 4)], "a flaming sword", take, fight=None
    )
    assert [(message, data["type"]) for message, data in heard] == [
        ("hit", "slashing"),
        ("damage", "slashing"),
        ("hit", "fire"),
        ("damage", "fire"),
    ]
    assert took == [5, 2]
    assert total == 7


def test_a_part_that_comes_to_0_is_a_hit_and_nothing_more() -> None:
    target = lib.events.Publisher()
    heard = lib.testkit.listen(target, "hit", "damage")
    total = lib.hits.deal(target, [("psychic", 0)], "a tickle", lambda amount: amount, fight=None)
    assert [message for message, _data in heard] == ["hit"]
    assert total == 0

"""python3 -m pytest lib/test_events.py   (lib/events.py: subscriptions and publishing)"""

import pytest
import lib.events

pytestmark = [pytest.mark.events]


def noting(name: str, keep: bool = True) -> lib.events.Response:
    """A response that notes its name in the data's "heard" list and returns it as its packet."""
    def response(
        subscription: lib.events.Subscription,
        _subscriber: lib.events.Subscriber,
        _publisher: lib.events.Publisher,
        _resubscribed: list[lib.events.Subscription],
        data: lib.events.Data,
    ) -> tuple[bool, lib.events.Data]:
        data["heard"].append(name)
        if not keep:
            subscription.finished = True
        return keep, {"by": name}
    return response


def test_two_subscriptions_on_one_message_both_run_and_stay() -> None:
    """Both responses run on every publish, both packets come back, and both stay queued."""
    publisher = lib.events.Publisher()
    publisher.subscribe(lib.events.Subscription(
        lib.events.Subscriber(), {"turn_end": noting("first")}
    ))
    publisher.subscribe(lib.events.Subscription(
        lib.events.Subscriber(), {"turn_end": noting("second")}
    ))
    for _ in range(2):
        data: lib.events.Data = {"heard": []}
        packets = publisher.publish("turn_end", data)
        assert sorted(data["heard"]) == ["first", "second"]
        assert sorted(packet["by"] for packet in packets) == ["first", "second"]
    assert len(publisher.subscribers["turn_end"]) == 2


def test_one_subscription_on_two_messages_runs_the_response_for_each() -> None:
    """Each message runs its own response, and the subscription stays in both queues."""
    publisher = lib.events.Publisher()
    publisher.subscribe(lib.events.Subscription(
        lib.events.Subscriber(), {"turn_end": noting("cut"), "moved": noting("checked")}
    ))
    for message, name in [("turn_end", "cut"), ("moved", "checked"), ("turn_end", "cut")]:
        data: lib.events.Data = {"heard": []}
        assert publisher.publish(message, data) == [{"by": name}]
        assert data["heard"] == [name]
    assert len(publisher.subscribers["turn_end"]) == 1
    assert len(publisher.subscribers["moved"]) == 1


def test_a_response_that_ends_the_subscription_ends_it_for_every_message() -> None:
    """The message that doesn't end it, the one that does, then both again: nothing runs after
    the end, on either message."""
    publisher = lib.events.Publisher()
    publisher.subscribe(lib.events.Subscription(
        lib.events.Subscriber(),
        {"turn_end": noting("cut"), "moved": noting("pulled away", keep=False)},
    ))
    heard = []
    for message in ["turn_end", "moved", "turn_end", "moved"]:
        data: lib.events.Data = {"heard": []}
        packets = publisher.publish(message, data)
        heard.append((data["heard"], packets))
    assert heard == [
        (["cut"], [{"by": "cut"}]),
        (["pulled away"], [{"by": "pulled away"}]),
        ([], []),
        ([], []),
    ]


def test_a_subscription_made_during_a_publish_first_runs_on_the_next_one() -> None:
    """A response that subscribes someone new to the message being published: the new subscription
    doesn't run in that publish, and runs on the next one."""
    def recruit(
        _subscription: lib.events.Subscription,
        _subscriber: lib.events.Subscriber,
        publisher: lib.events.Publisher,
        _resubscribed: list[lib.events.Subscription],
        data: lib.events.Data,
    ) -> tuple[bool, lib.events.Data]:
        data["heard"].append("recruiter")
        publisher.subscribe(lib.events.Subscription(
            lib.events.Subscriber(), {"turn_end": noting("recruit")}
        ))
        return False, {}

    publisher = lib.events.Publisher()
    publisher.subscribe(lib.events.Subscription(lib.events.Subscriber(), {"turn_end": recruit}))
    first: lib.events.Data = {"heard": []}
    publisher.publish("turn_end", first)
    assert first["heard"] == ["recruiter"]
    second: lib.events.Data = {"heard": []}
    publisher.publish("turn_end", second)
    assert second["heard"] == ["recruit"]


def test_publishing_a_message_again_while_it_is_going_out_is_refused() -> None:
    """A response that publishes its own message again on the same publisher raises PublishError,
    and the publisher no longer counts that message as going out."""
    def hit_again(
        _subscription: lib.events.Subscription,
        _subscriber: lib.events.Subscriber,
        publisher: lib.events.Publisher,
        _resubscribed: list[lib.events.Subscription],
        data: lib.events.Data,
    ) -> tuple[bool, lib.events.Data]:
        if data["again"]:
            publisher.publish("hit", {"again": False})
        return True, {}

    publisher = lib.events.Publisher()
    publisher.subscribe(lib.events.Subscription(lib.events.Subscriber(), {"hit": hit_again}))
    with pytest.raises(lib.events.PublishError, match="'hit' is already being published"):
        publisher.publish("hit", {"again": True})
    assert not publisher.publishing

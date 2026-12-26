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
    data: lib.events.Data = {"heard": []}
    packets = publisher.publish("turn_end", data)
    assert sorted(data["heard"]) == ["first", "second"]
    assert sorted(packet["by"] for packet in packets) == ["first", "second"]
    packets = publisher.publish("turn_end", data)
    assert sorted(data["heard"]) == ["first", "first", "second", "second"]
    assert sorted(packet["by"] for packet in packets) == ["first", "second"]
    assert len(publisher.subscribers["turn_end"]) == 2


def test_one_subscription_on_two_messages_runs_the_response_for_each() -> None:
    """Each message runs its own response, and the subscription stays in both queues."""
    publisher = lib.events.Publisher()
    publisher.subscribe(lib.events.Subscription(
        lib.events.Subscriber(), {"turn_end": noting("cut"), "moved": noting("checked")}
    ))
    data: lib.events.Data = {"heard": []}
    assert publisher.publish("turn_end", data) == [{"by": "cut"}]
    assert data["heard"] == ["cut"]
    assert publisher.publish("moved", data) == [{"by": "checked"}]
    assert data["heard"] == ["cut", "checked"]
    assert publisher.publish("turn_end", data) == [{"by": "cut"}]
    assert data["heard"] == ["cut", "checked", "cut"]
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
    data: lib.events.Data = {"heard": []}
    assert publisher.publish("turn_end", data) == [{"by": "cut"}]
    assert data["heard"] == ["cut"]
    assert publisher.publish("moved", data) == [{"by": "pulled away"}]
    assert data["heard"] == ["cut", "pulled away"]
    assert not publisher.publish("turn_end", data)
    assert not publisher.publish("moved", data)
    assert data["heard"] == ["cut", "pulled away"]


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

"""Events (issue 4): a publisher sends a message with its data to the subscriptions filed under
that message, and each one answers with a packet saying what it did.

A publisher keeps one queue of subscriptions per message. Publishing a message drains its queue:
each subscription runs and puts itself back if it should keep listening, and anything subscribed
during the publish waits for the next one. Order in a queue doesn't matter; a change that has to
come before another is a message of its own.
"""

import collections.abc
import dataclasses
import typing

# What a message carries. A response may change it, to change the event itself (the damage, a
# save's DC); the packet it returns says what it did.
type Data = dict[str, typing.Any]

# A response: (subscription, subscriber, publisher, resubscribed, data) -> (keep listening, packet)
type Response = collections.abc.Callable[
    ["Subscription", "Subscriber", "Publisher", list["Subscription"], Data], tuple[bool, Data]
]


# pylint: disable-next=too-few-public-methods
class Subscriber:
    """Anything that subscribes to messages: a creature, a condition, an estate rule. The base class
    for the sim's own things."""


class PublishError(RuntimeError):
    """A message was published on a publisher while that same message was still going out on it.
    A change that follows from another is a message of its own."""


@dataclasses.dataclass(eq=False)
class Subscription:
    """What a subscriber does for each message it listens for. The keys of responses are the
    messages it is filed under. finished ends it for every message, when something other than its
    own responses ends it (its caster lost concentration or died, or one of its responses ended
    the whole condition)."""
    subscriber: Subscriber
    responses: dict[str, Response]
    finished: bool = False

    def __call__(
        self, message: str, publisher: "Publisher", resubscribed: list["Subscription"], data: Data
    ) -> Data:
        """Runs the response for message, and puts itself in resubscribed if it keeps listening.
        Returns the response's packet, or {} once finished."""
        if self.finished:
            return {}
        keep, packet = self.responses[message](
            self, self.subscriber, publisher, resubscribed, data
        )
        if keep:
            resubscribed.append(self)
        return packet


# kw_only, so a dataclass with fields of its own (a creature, lib/engine.py's Unit) can be one
@dataclasses.dataclass(eq=False, kw_only=True)
class Publisher:
    """Something that sends messages: a creature, or anything else subscriptions listen to."""
    subscribers: dict[str, list[Subscription]] = dataclasses.field(default_factory=dict)
    # While a message is being published: its resubscribed list
    publishing: dict[str, list[Subscription]] = dataclasses.field(default_factory=dict)

    def subscribe(self, subscription: Subscription) -> None:
        """Files subscription under each of its messages. During that message's publish, it goes
        with the ones put back, so it first runs on the next publish."""
        for message in subscription.responses:
            if message in self.publishing:
                self.publishing[message].append(subscription)
            else:
                self.subscribers.setdefault(message, []).append(subscription)

    def publish(self, message: str, data: Data) -> list[Data]:
        """Sends message with data to its subscriptions and returns their packets (empty ones
        left out). Raises PublishError if message is already being published here."""
        if message in self.publishing:
            raise PublishError(
                f"{message!r} is already being published on this publisher; a change that follows"
                " from it should publish a message of its own"
            )
        queue = self.subscribers.setdefault(message, [])
        resubscribed: list[Subscription] = []
        self.publishing[message] = resubscribed
        packets = []
        try:
            while queue:
                subscription = queue.pop()
                packet = subscription(message, self, resubscribed, data)
                if packet:
                    packets.append(packet)
        finally:
            del self.publishing[message]
            queue.extend(resubscribed)
        return packets

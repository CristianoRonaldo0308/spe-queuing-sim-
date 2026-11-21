"""FR-01: Event."""
import math

import pytest

from bkitevsim.core import Event
from bkitevsim.core.event import create_event


def test_positional_api_unchanged():
    e = Event(1.5, 0, 1, "ARRIVAL", {"job": 1})
    assert (e.timestamp, e.sender_id, e.receiver_id, e.event_type) == (1.5, 0, 1, "ARRIVAL")
    assert e.payload == {"job": 1} and e.priority == 0 and len(e.event_id) == 36


def test_priority_field_and_factory():
    assert Event(1.0, 0, 0, "X", priority=-1).priority == -1
    assert create_event(1.0, 0, 0, "X", priority=2).priority == 2


@pytest.mark.parametrize("ts", [-1.0, float("nan")])
def test_invalid_timestamp_rejected(ts):
    with pytest.raises(ValueError):
        Event(ts, 0, 0, "X")


def test_negative_lp_id_rejected():
    with pytest.raises(ValueError):
        Event(1.0, -1, 0, "X")


def test_infinite_timestamp_allowed():
    assert math.isinf(Event(float("inf"), 0, 0, "X").timestamp)

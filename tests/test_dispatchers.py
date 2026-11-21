"""FR-03, FR-05, FR-13 – Sequential/Distributed dispatcher (C5–C11)."""
import io

import pytest

from bkitevsim.core import BkSysLogicalProcess, Event
from bkitevsim.core.errors import CausalityError, UnknownReceiverError
from bkitevsim.core.trace import CsvEventTracer
from bkitevsim.dispatchers import DistributedEventDispatcher, SequentialEventDispatcher

DISPATCHERS = [SequentialEventDispatcher, DistributedEventDispatcher]


class Recorder(BkSysLogicalProcess):
    def __init__(self, lp_id, plan=(), forward_to=None):
        super().__init__(lp_id)
        self.plan, self.forward_to, self.seen, self.final_now = list(plan), forward_to, [], None

    def initialize(self):
        for d in self.plan:
            self.schedule(d, "TICK")

    def handle_event(self, event):
        self.seen.append((event.timestamp, event.event_type, event.sender_id))
        if self.forward_to is not None and event.event_type == "TICK":
            self.schedule(0.5, "MSG", receiver_id=self.forward_to)

    def finalize(self):
        self.final_now = self.now


def times(lp):
    return [t for t, _, _ in lp.seen]


@pytest.mark.parametrize("D", DISPATCHERS)
def test_clock_advances_in_timestamp_order(D):
    d = D()
    r = Recorder(0, plan=[3.0, 1.0, 2.0])
    d.register_lp(r)
    st = d.run()
    assert times(r) == [1.0, 2.0, 3.0]
    assert st["events_processed"] == 3 and st["final_time"] == 3.0 == d.current_time


@pytest.mark.parametrize("D", DISPATCHERS)
def test_end_time_stops_and_clock_equals_end_time(D):
    d = D(end_time=2.5)
    r = Recorder(0, plan=[1, 2, 3, 4])
    d.register_lp(r)
    st = d.run()
    assert times(r) == [1, 2]
    assert st["final_time"] == 2.5 and r.final_now == 2.5  # C7, C8


@pytest.mark.parametrize("D", DISPATCHERS)
def test_event_exactly_at_end_time_is_processed(D):
    d = D(end_time=2.0)
    r = Recorder(0, plan=[1, 2, 3])
    d.register_lp(r)
    d.run()
    assert times(r) == [1, 2]


@pytest.mark.parametrize("D", DISPATCHERS)
def test_end_time_zero(D):
    d = D(end_time=0.0)
    r = Recorder(0, plan=[0.0, 1.0])
    d.register_lp(r)
    d.run()
    assert times(r) == [0.0]


@pytest.mark.parametrize("D", DISPATCHERS)
def test_messages_between_lps_and_lvt(D):
    d = D()
    a, b = Recorder(0, plan=[1.0], forward_to=1), Recorder(1)
    d.register_lp(a)
    d.register_lp(b)
    d.run()
    assert b.seen == [(1.5, "MSG", 0)]
    assert a.final_now == b.final_now == 1.5


@pytest.mark.parametrize("D", DISPATCHERS)
def test_priority_breaks_ties(D):
    class P(Recorder):
        def initialize(self):
            self.schedule(1.0, "LOW", priority=5)
            self.schedule(1.0, "HIGH", priority=-1)
            self.schedule(1.0, "MID")
    d = D()
    p = P(0)
    d.register_lp(p)
    d.run()
    assert [ty for _, ty, _ in p.seen] == ["HIGH", "MID", "LOW"]


@pytest.mark.parametrize("D", DISPATCHERS)
def test_causality_violation_raises(D):
    class Past(Recorder):
        def handle_event(self, event):
            super().handle_event(event)
            self.send_event(Event(event.timestamp - 1, self.lp_id, self.lp_id, "BAD"))
    d = D()
    d.register_lp(Past(0, plan=[5.0]))
    with pytest.raises(CausalityError):
        d.run()


@pytest.mark.parametrize("D", DISPATCHERS)
def test_unknown_receiver_strict_raises(D):
    d = D()
    d.register_lp(Recorder(0, plan=[1.0], forward_to=99))
    with pytest.raises(UnknownReceiverError):
        d.run()


@pytest.mark.parametrize("D", DISPATCHERS)
def test_unknown_receiver_non_strict_counts_drop(D):
    d = D(strict=False)
    d.register_lp(Recorder(0, plan=[1.0], forward_to=99))
    st = d.run()
    assert st["events_dropped"] == 1 and st["events_processed"] == 1


@pytest.mark.parametrize("D", DISPATCHERS)
def test_duplicate_lp_and_run_twice(D):
    d = D()
    d.register_lp(Recorder(0))
    with pytest.raises(ValueError):
        d.register_lp(Recorder(0))
    d.run()
    with pytest.raises(RuntimeError):
        d.run()


@pytest.mark.parametrize("D", DISPATCHERS)
@pytest.mark.parametrize("queue", ["ladder", "heap"])
def test_negative_delay_rejected(D, queue):
    d = D(queue=queue)
    r = Recorder(0)
    d.register_lp(r)
    with pytest.raises(ValueError):
        r.schedule(-0.1, "X")


def test_sequential_and_distributed_same_order_with_cross_lp_ties():
    """C10: nhiều LP cùng có event tại cùng thời điểm -> hai dispatcher phải cùng thứ tự."""
    log = []

    class Ping(BkSysLogicalProcess):
        def initialize(self):
            for k in range(3):
                self.schedule(1.0, "T", receiver_id=(self.lp_id + k) % 4)

        def handle_event(self, event):
            log.append((event.timestamp, event.sender_id, event.receiver_id))
            if event.timestamp < 3:
                self.schedule(1.0, "T", receiver_id=(self.lp_id + 1) % 4)

    orders = []
    for D in DISPATCHERS:
        log.clear()
        d = D()
        for i in [3, 1, 0, 2]:  # thứ tự đăng ký lộn xộn
            d.register_lp(Ping(i))
        d.run()
        orders.append(list(log))
    assert orders[0] == orders[1] and len(orders[0]) > 12


def test_tracer_called_for_every_processed_event():
    buf = io.StringIO()
    d = SequentialEventDispatcher(tracer=CsvEventTracer(buf))
    d.register_lp(Recorder(0, plan=[1, 2]))
    d.run()
    lines = buf.getvalue().strip().splitlines()
    assert lines[0].startswith("seq,time,event_type") and len(lines) == 3

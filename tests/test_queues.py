"""FR-02 (thứ tự EventQueue), FR-20 (LadderQueue), C1–C4."""
import random

import pytest

from bkitevsim.core import Event
from bkitevsim.queues import HeapEventQueue, LadderQueue, PriorityQueue, make_event_queue

QUEUES = [
    pytest.param(lambda: HeapEventQueue(), id="heap"),
    pytest.param(lambda: LadderQueue(bucket_width=1.0), id="ladder-1"),
    pytest.param(lambda: LadderQueue(bucket_width=0.001), id="ladder-0.001"),
    pytest.param(lambda: LadderQueue(bucket_width=50.0), id="ladder-50"),
]


def ev(t, prio=0, tag=None):
    return Event(t, 0, 0, "X", tag, priority=prio)


@pytest.mark.parametrize("mk", QUEUES)
def test_orders_by_timestamp(mk):
    q = mk()
    for t in [5, 1, 3, 2, 4]:
        q.push(ev(t))
    assert [q.pop().timestamp for _ in range(5)] == [1, 2, 3, 4, 5]


@pytest.mark.parametrize("mk", QUEUES)
def test_tie_break_priority_then_insertion(mk):
    q = mk()
    for prio, tag in [(1, "a"), (0, "b"), (1, "c"), (0, "d"), (-1, "e")]:
        q.push(ev(2.0, prio, tag))
    assert [q.pop().payload for _ in range(5)] == ["e", "b", "d", "a", "c"]


@pytest.mark.parametrize("mk", QUEUES)
def test_empty_queue(mk):
    q = mk()
    assert q.is_empty() and len(q) == 0 and not q and q.size() == 0
    assert q.pop() is None and q.peek() is None and q.peek_timestamp() is None


@pytest.mark.parametrize("mk", QUEUES)
def test_peek_does_not_remove(mk):
    q = mk()
    q.push(ev(2.0))
    q.push(ev(1.0))
    assert q.peek().timestamp == 1.0 and q.peek_timestamp() == 1.0 and len(q) == 2
    assert q.pop().timestamp == 1.0 and len(q) == 1


@pytest.mark.parametrize("mk", QUEUES)
def test_zero_and_infinity(mk):
    q = mk()
    for t in [float("inf"), 0.0, 3.0, 0.0]:
        q.push(ev(t))
    assert [q.pop().timestamp for _ in range(4)] == [0.0, 0.0, 3.0, float("inf")]


@pytest.mark.parametrize("mk", QUEUES)
def test_pop_events_after(mk):
    q = mk()
    for t in [0.5, 1.0, 1.2, 3.0, 70.0]:
        q.push(ev(t))
    removed = sorted(e.timestamp for e in q.pop_events_after(1.0))
    assert removed == [1.2, 3.0, 70.0]
    assert [q.pop().timestamp for _ in range(len(q))] == [0.5, 1.0]


@pytest.mark.parametrize("mk", QUEUES)
def test_clear(mk):
    q = mk()
    q.push(ev(1.0))
    q.clear()
    assert q.is_empty()


def test_regression_C1_no_wrap_around_after_1024_buckets():
    """Bản gốc: bucket = int(t/w) % 1024 -> t=1025 bị lấy ra trước t=5."""
    q = LadderQueue(bucket_width=1.0)
    for t in [5.0, 1025.0, 1023.9]:
        q.push(ev(t))
    assert [q.pop().timestamp for _ in range(3)] == [5.0, 1023.9, 1025.0]


@pytest.mark.parametrize("width", [0.001, 0.1, 1.0, 7.0])
@pytest.mark.parametrize("seed", range(5))
def test_ladder_matches_reference_on_random_hold_workload(width, seed):
    """Push/pop xen kẽ, nhiều timestamp trùng, thời gian chạy rất xa: so với thứ tự chuẩn."""
    rng = random.Random(seed)
    q = LadderQueue(bucket_width=width)
    ref = []  # danh sách (ts, prio, seq)
    seq, now, popped_q, popped_ref = 0, 0.0, [], []
    for _ in range(4000):
        if rng.random() < 0.55 or not ref:
            r = rng.random()
            dt = 0.0 if r < 0.15 else (rng.uniform(0, 5000) if r < 0.2 else rng.expovariate(1.0))
            t, p = round(now + dt, 3), rng.randint(-1, 2)
            q.push(Event(t, 0, 0, "X", seq, priority=p))
            ref.append((t, p, seq))
            seq += 1
        else:
            ref.sort()
            exp = ref.pop(0)
            got = q.pop()
            now = got.timestamp
            popped_q.append(got.payload)
            popped_ref.append(exp[2])
    assert popped_q == popped_ref


def test_make_event_queue():
    assert isinstance(make_event_queue("ladder", 0.5), LadderQueue)
    assert isinstance(make_event_queue("HEAP"), HeapEventQueue)
    with pytest.raises(ValueError):
        make_event_queue("calendar")
    with pytest.raises(ValueError):
        LadderQueue(bucket_width=0)


def test_priority_queue_wrapper_still_works():
    pq = PriorityQueue(bucket_width=1.0)
    pq.push(ev(2000.0))
    pq.push(ev(3.0))
    pq.push(("timer", 1), priority=7.0)
    assert pq.peek_priority() == 3.0
    assert [pq.pop().timestamp, pq.pop().timestamp] == [3.0, 2000.0]
    assert pq.pop() == ("timer", 1) and pq.is_empty()

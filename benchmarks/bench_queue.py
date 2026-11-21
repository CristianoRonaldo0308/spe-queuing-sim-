"""So sánh LadderQueue (đã sửa) và HeapEventQueue – FR-20.

Hold model: giữ N event trong queue; mỗi bước pop 1 event rồi push 1 event mới tại
t + Exp(1). Đo thời gian trung bình cho mỗi cặp pop+push.

Chạy:  python -m benchmarks.bench_queue
"""
from __future__ import annotations

import random
import time

from bkitevsim.core import Event
from bkitevsim.queues import HeapEventQueue, LadderQueue


def hold(make_queue, n: int, steps: int, seed: int = 1) -> float:
    rng = random.Random(seed)
    q = make_queue()
    for _ in range(n):
        q.push(Event(rng.expovariate(1.0), 0, 0, "X"))
    t0 = time.perf_counter()
    for _ in range(steps):
        e = q.pop()
        q.push(Event(e.timestamp + rng.expovariate(1.0), 0, 0, "X"))
    return (time.perf_counter() - t0) / steps * 1e6


QUEUES = {
    "heap": lambda: HeapEventQueue(),
    "ladder bw=0.01": lambda: LadderQueue(bucket_width=0.01),
    "ladder bw=0.1": lambda: LadderQueue(bucket_width=0.1),
    "ladder bw=1": lambda: LadderQueue(bucket_width=1.0),
}

if __name__ == "__main__":
    sizes = (100, 1_000, 10_000, 100_000)
    print("µs cho mỗi cặp pop+push (càng nhỏ càng tốt)")
    print(f"{'queue':<16}" + "".join(f"{f'N={n}':>12}" for n in sizes))
    for name, mk in QUEUES.items():
        row = [hold(mk, n, 100_000) for n in sizes]
        print(f"{name:<16}" + "".join(f"{v:>12.2f}" for v in row))

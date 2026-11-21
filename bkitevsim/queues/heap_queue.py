# [SPE-Dev1] Added for the course project – see docs/CORE_CHANGES.md (C4).
"""
HeapEventQueue – binary-heap event queue with the same API as LadderQueue.

Used as a reference implementation in tests (FR-02) and as an alternative queue
(``SimulationOptions(queue="heap")``) for benchmarking against LadderQueue (FR-20).
Ordering contract: (timestamp, priority, insertion order).
"""
from __future__ import annotations

import heapq
import itertools
from typing import Generic, List, Optional, TypeVar

from ..core.event import Event

T = TypeVar("T", bound=Event)


class HeapEventQueue(Generic[T]):
    def __init__(self, bucket_width: float = 1.0, num_buckets: int = 1024):
        # bucket_width/num_buckets accepted only for drop-in compatibility
        self.bucket_width = bucket_width
        self._heap: List[tuple] = []
        self._counter = itertools.count()

    def push(self, item: T) -> None:
        ts = item.timestamp
        if ts != ts:
            raise ValueError("timestamp cannot be NaN")
        heapq.heappush(self._heap, (ts, getattr(item, "priority", 0), next(self._counter), item))

    def pop(self) -> Optional[T]:
        return heapq.heappop(self._heap)[-1] if self._heap else None

    def peek(self) -> Optional[T]:
        return self._heap[0][-1] if self._heap else None

    def peek_timestamp(self) -> Optional[float]:
        return self._heap[0][0] if self._heap else None

    def pop_events_after(self, timestamp: float) -> List[T]:
        keep = [e for e in self._heap if e[0] <= timestamp]
        removed = sorted(e for e in self._heap if e[0] > timestamp)
        self._heap = keep
        heapq.heapify(self._heap)
        return [e[-1] for e in removed]

    def is_empty(self) -> bool:
        return not self._heap

    def size(self) -> int:
        return len(self._heap)

    def clear(self) -> None:
        self._heap.clear()

    def __len__(self) -> int:
        return len(self._heap)

    def __bool__(self) -> bool:
        return bool(self._heap)

    def __repr__(self) -> str:
        return f"HeapEventQueue(size={len(self._heap)})"

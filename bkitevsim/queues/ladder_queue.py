# Copyright (C) 2026 pdnguyen of HCMC University of Technology VNU-HCM
#
# BkitTEvSim release
# Source Code License Grant: The authors hereby grant to Licensee
# personal permission to use and modify the Licensed Source Code
# for the sole purpose of studying while attending the course CO3007.
#
# LadderQueue - parallel discrete event simulation.
#
# [SPE-Dev1] Modified for the course project – see docs/CORE_CHANGES.md (C1, C2, C3).
#
"""
LadderQueue - A scalable priority queue for parallel discrete event simulation.

Based on the Ladder Queue data structure optimized for PDES simulations.

# Tang, Wai Teng, Rick Siow Mong Goh, and Ian Li-Jin Thng.
# "Ladder queue: An O (1) priority queue structure for large-scale discrete event simulation."
# ACM Transactions on Modeling and Computer Simulation (TOMACS) 15.3 (2005).

Ordering contract (FR-02): items are returned by (timestamp, priority, insertion order).

Changes vs. the original release:
  C1  The bucket index was ``int(ts / width) % num_buckets`` (a circular buffer).
      Once simulated time passed ``num_buckets * bucket_width`` (1024 time units
      with defaults, 1.024 with bucket_width=0.001), a later event could land in a
      lower bucket and be popped *before* earlier events, so the simulation clock
      went backwards. Buckets are now keyed by the absolute ``floor(ts / width)``;
      they live in a dict, so no circular wrap is needed.
  C2  Ties are broken by ``Event.priority`` before insertion order. ``+inf``
      timestamps are accepted (they go to a dedicated last bucket).
  C3  Bucket bookkeeping is O(log B) instead of an O(B) ``in list`` scan, and
      ``peek_timestamp``/``pop_events_after`` were cleaned up.
"""
from __future__ import annotations
from typing import Generic, TypeVar, List, Optional, Dict, Tuple, Any
import math
import threading

# Binary search library
import bisect

from ..core.event import Event

T = TypeVar('T', bound=Event)

_INF_BUCKET = math.inf  # bucket key for events at timestamp +inf


class LadderQueue(Generic[T]):
    """
    A Ladder Queue implementation.

    Attributes:
        bucket_width: Time range covered by each bucket.
        num_buckets: Kept for API compatibility; no longer used for wrapping (C1).
        _buckets: A dictionary mapping absolute bucket index to a sorted list of entries
        _bucket_boundaries: A sorted list of non-empty bucket indices
        _min_bucket_idx: Current minimum bucket index for fast access
        _max_bucket_idx: Current maximum bucket index for fast access
        _entry_count: Entry counter (insertion order tie-breaker)
    """

    def __init__(self, bucket_width: float = 1.0, num_buckets: int = 1024):
        """Initialize the Ladder Queue.

        Args:
            bucket_width: Time range covered by each bucket. Defaults to 1.0.
            num_buckets: Kept for compatibility with the original API (unused).
        """
        if not bucket_width > 0:
            raise ValueError("bucket_width must be > 0")
        self.bucket_width = bucket_width
        self.num_buckets = num_buckets
        self._buckets: Dict[Any, List[Tuple[float, int, int, T]]] = {}
        self._bucket_boundaries: List[Any] = []
        self._min_bucket_idx: Optional[Any] = None
        self._max_bucket_idx: Optional[Any] = None
        self._entry_count = 0
        self._lock = threading.RLock()
        self._size = 0

    def _get_bucket_index(self, timestamp: float):
        """Calculate the absolute bucket index for a given timestamp.

        Monotonic in ``timestamp``: ts1 <= ts2 implies index(ts1) <= index(ts2),
        which is what makes "smallest bucket first" a correct ordering (C1).
        """
        if timestamp == math.inf:
            return _INF_BUCKET
        return math.floor(timestamp / self.bucket_width)

    def _get_bucket_min_time(self, bucket_idx) -> float:
        """Get the minimum timestamp for a bucket index."""
        return bucket_idx * self.bucket_width

    def push(self, item: T) -> None:
        """Add an event to the appropriate bucket.

        Args:
            item: The event to add to the queue.
        """
        ts = item.timestamp
        if ts != ts:  # NaN check
            raise ValueError("timestamp cannot be NaN")

        with self._lock:
            bucket_idx = self._get_bucket_index(ts)
            bucket = self._buckets.get(bucket_idx)
            if bucket is None:
                bucket = self._buckets[bucket_idx] = []
                bisect.insort(self._bucket_boundaries, bucket_idx)
                self._refresh_min_max()

            # Insert in (timestamp, priority, insertion order) within the bucket
            entry = (ts, getattr(item, "priority", 0), self._entry_count, item)
            bisect.insort(bucket, entry)  # entry_count is unique -> never compares items

            self._entry_count += 1
            self._size += 1

    def _refresh_min_max(self) -> None:
        if self._bucket_boundaries:
            self._min_bucket_idx = self._bucket_boundaries[0]
            self._max_bucket_idx = self._bucket_boundaries[-1]
        else:
            self._min_bucket_idx = None
            self._max_bucket_idx = None

    def _drop_bucket(self, idx) -> None:
        """Remove a bucket and refresh min/max from the boundaries."""
        self._buckets.pop(idx, None)

        i = bisect.bisect_left(self._bucket_boundaries, idx)
        if i < len(self._bucket_boundaries) and self._bucket_boundaries[i] == idx:
            del self._bucket_boundaries[i]

        self._refresh_min_max()

    def pop(self) -> Optional[T]:
        """Remove and return the earliest item, or None if the queue is empty."""
        with self._lock:
            if self._size == 0:
                return None
            idx = self._min_bucket_idx
            bucket = self._buckets[idx]
            item = bucket.pop(0)[-1]
            self._size -= 1
            if not bucket:
                self._drop_bucket(idx)
            return item

    def pop_events_after(self, timestamp: float) -> List[T]:
        """Remove and return every item whose timestamp is strictly greater than ``timestamp``.

        Args:
            timestamp: The timestamp threshold.

        Returns:
            The removed items, in queue order.
        """
        with self._lock:
            removed: List[T] = []
            if self._size == 0:
                return removed
            target_bucket = self._get_bucket_index(timestamp)
            for bucket_idx in list(self._bucket_boundaries):
                if bucket_idx < target_bucket:
                    continue
                bucket = self._buckets[bucket_idx]
                keep = [e for e in bucket if e[0] <= timestamp]
                removed.extend(e[-1] for e in bucket if e[0] > timestamp)
                if keep:
                    self._buckets[bucket_idx] = keep
                else:
                    self._drop_bucket(bucket_idx)
            self._size -= len(removed)
            return removed

    def remove_events_after(self, timestamp: float) -> List[T]:
        """Deprecated: use pop_events_after()."""
        return self.pop_events_after(timestamp)

    def peek(self) -> Optional[T]:
        """Return the earliest item without removing it, or None if empty."""
        with self._lock:
            if self._size == 0:
                return None
            return self._buckets[self._min_bucket_idx][0][-1]

    def peek_timestamp(self) -> Optional[float]:
        """Return the timestamp of the earliest item, or None if empty."""
        with self._lock:
            if self._size == 0:
                return None
            return self._buckets[self._min_bucket_idx][0][0]

    def is_empty(self) -> bool:
        """Check if the queue is empty."""
        with self._lock:
            return self._size == 0

    def size(self) -> int:
        """Return the number of events in the queue."""
        with self._lock:
            return self._size

    def clear(self) -> None:
        """Remove all events from the queue."""
        with self._lock:
            self._buckets.clear()
            self._bucket_boundaries.clear()
            self._min_bucket_idx = None
            self._max_bucket_idx = None
            self._size = 0
            self._entry_count = 0

    def __len__(self) -> int:
        with self._lock:
            return self._size

    def __bool__(self) -> bool:
        with self._lock:
            return self._size > 0

    def __repr__(self) -> str:
        with self._lock:
            return f"LadderQueue(size={self._size}, buckets={len(self._buckets)})"

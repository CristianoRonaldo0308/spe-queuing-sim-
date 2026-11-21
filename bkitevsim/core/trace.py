# [SPE-Dev1] Added for the course project – FR-18 (event trace for verification).
"""
CSV event tracer.

Usage::

    with CsvEventTracer("trace.csv") as tracer:
        dispatcher = SequentialEventDispatcher(end_time=10, tracer=tracer)
        ...

or ``SimulationOptions(trace_file="trace.csv")``.

Columns: seq, time, event_type, sender_id, receiver_id, priority, payload
``seq`` is the processing order; ``time`` never decreases.
"""
from __future__ import annotations

import csv
from typing import IO, Optional, Union

from .event import Event


class CsvEventTracer:
    HEADER = ["seq", "time", "event_type", "sender_id", "receiver_id", "priority", "payload"]

    def __init__(self, target: Union[str, IO[str]]):
        if isinstance(target, str):
            self._fh: Optional[IO[str]] = open(target, "w", newline="", encoding="utf-8")
            self._own = True
        else:
            self._fh, self._own = target, False
        self._writer = csv.writer(self._fh)
        self._writer.writerow(self.HEADER)
        self.count = 0

    def __call__(self, event: Event) -> None:
        self.count += 1
        self._writer.writerow([
            self.count, repr(float(event.timestamp)), event.event_type,
            event.sender_id, event.receiver_id, getattr(event, "priority", 0), event.payload,
        ])

    def close(self) -> None:
        if self._fh is not None and self._own:
            self._fh.close()
        self._fh = None

    def __enter__(self) -> "CsvEventTracer":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

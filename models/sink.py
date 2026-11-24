"""Terminal LP collecting end-to-end completion times."""
import math
from typing import Any

from bkitevsim.core import BkSysLogicalProcess, Event

from .job import Job


class Sink(BkSysLogicalProcess):
    """Receive ARRIVAL(Job) after the final station; measure time since creation."""

    def __init__(self, lp_id: int, warmup_time: float = 0.0) -> None:
        super().__init__(lp_id)
        if type(warmup_time) not in (int, float) or not math.isfinite(warmup_time) or warmup_time < 0:
            raise ValueError("warmup_time must be finite and non-negative")
        self.warmup_time = warmup_time
        self.records: list[dict[str, Any]] = []
        self._response_sum = 0.0
        self._response_count = 0
        self._completed = 0

    def initialize(self) -> None:
        pass

    def handle_event(self, event: Event) -> None:
        if event.event_type != "ARRIVAL" or not isinstance(event.payload, Job):
            raise ValueError("Sink requires ARRIVAL with a Job payload")
        job = event.payload
        elapsed = self.now - job.created_at
        if not 0 <= elapsed < float("inf"):
            raise ValueError("Job creation time must give a finite non-negative response time")
        if self.now >= self.warmup_time:
            self._completed += 1
        if job.created_at >= self.warmup_time:
            self._response_sum += elapsed
            self._response_count += 1
        self.records.append({"job_id": job.job_id, "created_at": job.created_at,
                             "completion_time": self.now, "response_time": elapsed, "data": job.data})

    def get_statistics(self) -> dict[str, Any]:
        duration = max(0.0, self.now - self.warmup_time)
        return {"completed": self._completed,
                "W": self._response_sum / self._response_count if self._response_count else None,
                "throughput": self._completed / duration if duration else 0.0,
                "observation_time": duration, "records": [record.copy() for record in self.records]}

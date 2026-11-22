"""Terminal LP collecting end-to-end completion times."""
from typing import Any

from bkitevsim.core import BkSysLogicalProcess, Event

from .job import Job


class Sink(BkSysLogicalProcess):
    """Receive ARRIVAL(Job) after the final station; measure time since creation."""

    def __init__(self, lp_id: int) -> None:
        super().__init__(lp_id)
        self.records: list[dict[str, Any]] = []
        self._response_sum = 0.0

    def initialize(self) -> None:
        pass

    def handle_event(self, event: Event) -> None:
        if event.event_type != "ARRIVAL" or not isinstance(event.payload, Job):
            raise ValueError("Sink requires ARRIVAL with a Job payload")
        job = event.payload
        elapsed = self.now - job.created_at
        if not 0 <= elapsed < float("inf"):
            raise ValueError("Job creation time must give a finite non-negative response time")
        self._response_sum += elapsed
        self.records.append({"job_id": job.job_id, "created_at": job.created_at,
                             "completion_time": self.now, "response_time": elapsed, "data": job.data})

    def get_statistics(self) -> dict[str, Any]:
        completed = len(self.records)
        return {"completed": completed, "W": self._response_sum / completed if completed else None,
                "throughput": completed / self.now if self.now else 0.0,
                "observation_time": self.now, "records": [record.copy() for record in self.records]}

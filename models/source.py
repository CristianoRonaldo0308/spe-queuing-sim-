"""Poisson arrival source logical process."""
from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

from bkitevsim.core import BkSysLogicalProcess

from .job import Job


class Source(BkSysLogicalProcess):
    """Generate jobs with exponential interarrival times.

    Args:
        lp_id: Logical-process identifier.
        lam: Arrival rate (jobs per unit of simulation time), greater than 0.
        target: LP id that receives ``ARRIVAL`` events.
        rng: Dedicated ``random.Random`` stream from ``Simulation.rng``.
        max_jobs: Optional limit on generated jobs; useful for finite runs.
        interarrival: Optional sampler ``sampler(rng) -> delay`` for controlled
            traces and alternate arrival distributions.
        job_data: Optional callable that returns metadata for each generated job.
    """

    def __init__(
        self,
        lp_id: int,
        lam: float,
        target: int,
        rng,
        max_jobs: int | None = None,
        interarrival: Callable[[Any], float] | None = None,
        job_data: Callable[[int], Any] | None = None,
        **_: Any,
    ) -> None:
        super().__init__(lp_id)
        if not math.isfinite(lam) or lam <= 0:
            raise ValueError("lam must be a finite number greater than 0")
        if target < 0:
            raise ValueError("target LP id must be non-negative")
        if max_jobs is not None and (isinstance(max_jobs, bool) or not isinstance(max_jobs, int) or max_jobs < 0):
            raise ValueError("max_jobs must be a non-negative integer or None")
        if rng is None and interarrival is None:
            raise ValueError("rng is required when interarrival is not supplied")

        self.lam = float(lam)
        self.target = target
        self.rng = rng
        self.max_jobs = max_jobs
        self._interarrival = interarrival
        self._job_data = job_data
        self.generated = 0

    def initialize(self) -> None:
        if self.max_jobs != 0:
            self.schedule(self._sample_interarrival(), "GENERATE")

    def handle_event(self, event) -> None:
        if event.event_type != "GENERATE":
            raise ValueError(f"Source LP {self.lp_id} cannot handle {event.event_type!r}")

        self.generated += 1
        job = Job(
            job_id=f"{self.lp_id}:{self.generated}",
            created_at=self.now,
            data=self._job_data(self.generated) if self._job_data else None,
        )
        self.schedule(0.0, "ARRIVAL", receiver_id=self.target, payload=job, priority=1)

        if self.max_jobs is None or self.generated < self.max_jobs:
            self.schedule(self._sample_interarrival(), "GENERATE")

    def _sample_interarrival(self) -> float:
        delay = self._interarrival(self.rng) if self._interarrival else self.rng.expovariate(self.lam)
        if not math.isfinite(delay) or delay < 0:
            raise ValueError(f"interarrival sampler must return a finite non-negative delay, got {delay}")
        return float(delay)

    def get_statistics(self) -> dict[str, int]:
        return {"generated": self.generated}

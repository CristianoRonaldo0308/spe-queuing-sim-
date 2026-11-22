"""Multi-server FIFO queueing station models."""
from __future__ import annotations

import math
from collections import deque
from collections.abc import Callable
from typing import Any

from bkitevsim.core import BkSysLogicalProcess, Event


class Station(BkSysLogicalProcess):
    """FIFO M/M/c/K station; ``K`` counts jobs in service and waiting."""

    ARRIVAL = "ARRIVAL"
    DEPARTURE = "DEPARTURE"

    @classmethod
    def mm_infinite(cls, lp_id: int, mu: float, rng, **kwargs: Any) -> Station:
        """Create an M/M/∞ station: every admitted job starts immediately."""
        return cls(lp_id, c=math.inf, K=math.inf, mu=mu, rng=rng, **kwargs)

    @classmethod
    def erlang_loss(cls, lp_id: int, n: int, mu: float, rng, **kwargs: Any) -> Station:
        """Create an M/M/n/n loss station with no waiting room."""
        return cls(lp_id, c=n, K=n, mu=mu, rng=rng, **kwargs)

    @classmethod
    def mmc(cls, lp_id: int, c: int, mu: float, rng, **kwargs: Any) -> Station:
        """Create an M/M/c station with an unbounded FIFO waiting queue."""
        return cls(lp_id, c=c, K=math.inf, mu=mu, rng=rng, **kwargs)

    @classmethod
    def mmck(cls, lp_id: int, c: int, K: int, mu: float, rng, **kwargs: Any) -> Station:
        """Create an M/M/c/K station with total system capacity ``K``."""
        return cls(lp_id, c=c, K=K, mu=mu, rng=rng, **kwargs)

    def __init__(self, lp_id: int, c: int | float, K: int | float, mu: float, rng,
                 next_station: int | None = None, service: Callable[[Any], float] | None = None,
                 **kwargs: Any) -> None:
        super().__init__(lp_id, **kwargs)
        if isinstance(c, bool) or not (c == math.inf or isinstance(c, int) and c >= 1):
            raise ValueError("c must be a positive integer or math.inf")
        if isinstance(K, bool) or not (K == math.inf or isinstance(K, int) and K >= 1):
            raise ValueError("K must be a positive integer or math.inf")
        if K < c:
            raise ValueError("K must be at least c (system capacity includes service and waiting)")
        if not math.isfinite(mu) or mu <= 0:
            raise ValueError("mu must be finite and positive")
        if rng is None:
            raise ValueError("rng is required; obtain it from Simulation.rng(name)")
        if next_station is not None and (isinstance(next_station, bool)
                                         or not isinstance(next_station, int) or next_station < 0):
            raise ValueError("next_station must be a non-negative LP id or None")

        self.c, self.K, self.mu, self.rng = c, K, mu, rng
        self.next_station = next_station
        self._service = service or (lambda random_stream: random_stream.expovariate(self.mu))
        self._queue: deque[tuple[Any, float]] = deque()
        self._busy = 0
        self._area_L = self._area_Lq = self._busy_area = 0.0
        self._last_time = 0.0
        self._arrivals = self._admitted = self._blocked = self._completed = 0
        self._sum_W = self._sum_Wq = 0.0
        self._closed = False

    def initialize(self) -> None:
        """Arrivals are sent by a Source LP."""

    @property
    def number_in_system(self) -> int:
        """Current jobs receiving service or waiting in FIFO order."""
        return self._busy + len(self._queue)

    @property
    def busy_servers(self) -> int:
        """Current number of busy servers."""
        return self._busy

    def handle_event(self, event: Event) -> None:
        """Admit arrivals or complete service, preserving FIFO order."""
        self._update_areas()
        if event.event_type == self.ARRIVAL:
            self._handle_arrival(event.payload)
        elif event.event_type == self.DEPARTURE:
            self._handle_departure(event.payload)
        else:
            raise ValueError(f"Station {self.lp_id} received unsupported event {event.event_type!r}")

    def _update_areas(self) -> None:
        elapsed = self.now - self._last_time
        if elapsed < 0:
            raise RuntimeError("station time moved backwards")
        self._area_L += (self._busy + len(self._queue)) * elapsed
        self._area_Lq += len(self._queue) * elapsed
        self._busy_area += self._busy * elapsed
        self._last_time = self.now

    def _handle_arrival(self, job: Any) -> None:
        self._arrivals += 1
        if self.number_in_system >= self.K:
            self._blocked += 1
            return
        self._admitted += 1
        if self._busy < self.c:
            self._start_service(job, self.now)
        else:
            self._queue.append((job, self.now))

    def _start_service(self, job: Any, arrival_time: float) -> None:
        duration = self._service(self.rng)
        if not math.isfinite(duration) or duration < 0:
            raise ValueError(f"service time must be finite and non-negative, got {duration}")
        self._busy += 1
        payload = {"job": job, "arrival_time": arrival_time, "service_start": self.now}
        self.schedule(duration, self.DEPARTURE, payload=payload, priority=0)

    def _handle_departure(self, payload: dict[str, Any]) -> None:
        if self._busy < 1:
            raise RuntimeError("departure received while no server is busy")
        self._completed += 1
        self._sum_W += self.now - payload["arrival_time"]
        self._sum_Wq += payload["service_start"] - payload["arrival_time"]
        if self.next_station is not None:
            self.schedule(0.0, self.ARRIVAL, receiver_id=self.next_station,
                          payload=payload["job"], priority=1)
        # Release the finishing server before assigning the next waiting job.
        self._busy -= 1
        if self._queue:
            job, arrival_time = self._queue.popleft()
            self._start_service(job, arrival_time)

    def finalize(self) -> None:
        """Close time-weighted statistics at simulation end."""
        if not self._closed:
            self._update_areas()
            self._closed = True

    def get_statistics(self) -> dict[str, Any]:
        """Return counters and time/customer averages for this station."""
        horizon = self._last_time
        return {
            "lp_id": self.lp_id, "c": self.c, "K": self.K,
            "arrivals": self._arrivals, "admitted": self._admitted,
            "blocked": self._blocked, "completed": self._completed,
            "number_in_system": self.number_in_system,
            "queue_length": len(self._queue), "busy_servers": self._busy,
            "blocking_probability": self._blocked / self._arrivals if self._arrivals else 0.0,
            "throughput": self._completed / horizon if horizon > 0 else 0.0,
            "L": self._area_L / horizon if horizon > 0 else 0.0,
            "Lq": self._area_Lq / horizon if horizon > 0 else 0.0,
            "W": self._sum_W / self._completed if self._completed else 0.0,
            "Wq": self._sum_Wq / self._completed if self._completed else 0.0,
            "utilization": self._busy_area / (self.c * horizon)
            if horizon > 0 and math.isfinite(self.c) else None,
            "mean_busy_servers": self._busy_area / horizon if horizon > 0 else 0.0,
            "busy_area": self._busy_area, "observation_time": horizon,
        }

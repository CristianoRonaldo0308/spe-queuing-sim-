"""Single-server FIFO M/M/1 and M/M/1/K queue models."""
from __future__ import annotations

import math
from collections import deque
from collections.abc import Callable
from typing import Any

from bkitevsim.core import BkSysLogicalProcess

from .job import Job

INFINITY = math.inf


def preset_parameters(name: str, **parameters: Any) -> dict[str, Any]:
    """Return the capacity configuration for a Dev 2 single-server preset.

    M/M/1 has unbounded capacity; M/M/1/K requires a finite integer ``K``.
    Multi-server presets belong to Dev 3 and are intentionally not provided
    here. Extra keyword arguments are rejected to catch configuration typos.
    """
    name = name.strip().upper().replace(" ", "")
    if name == "M/M/1":
        allowed, result = set(), {"K": INFINITY}
    elif name == "M/M/1/K":
        allowed, result = {"K"}, {}
        if "K" not in parameters:
            raise ValueError("preset M/M/1/K requires finite K")
        if (not isinstance(parameters["K"], int) or isinstance(parameters["K"], bool)
                or parameters["K"] < 1):
            raise ValueError("preset M/M/1/K requires finite integer K")
    else:
        raise ValueError(f"{name!r} is outside Dev 2 scope; use M/M/1 or M/M/1/K")

    unexpected = set(parameters) - allowed
    if unexpected:
        raise TypeError(f"unexpected parameter(s) for {name}: {', '.join(sorted(unexpected))}")
    result.update(parameters)
    return result


class Station(BkSysLogicalProcess):
    """A FIFO single-server queue with total-system capacity ``K``.

    This class implements Dev 2's M/M/1 (``K=inf``) and M/M/1/K (finite
    ``K``) models. ``K`` counts waiting jobs and the job in service. The
    optional ``c`` argument is retained for compatibility with the draft
    interface, but values other than one are rejected; multi-server queues
    are Dev 3's responsibility. Service times are exponential with rate
    ``mu``.

    The station stores one record at arrival for every job, then updates it
    on service start/departure; blocked arrivals receive a terminal record.
    Time-weighted ``L``, ``Lq`` and busy-server area are accumulated over
    virtual time; ``finalize`` closes the last interval at simulation end.
    """

    def __init__(
        self,
        lp_id: int,
        mu: float,
        rng,
        c: int | float = 1,
        K: int | float = INFINITY,
        service: Callable[[Any], float] | None = None,
        **_: Any,
    ) -> None:
        super().__init__(lp_id)
        self.c = self._validate_count("c", c, allow_infinity=True)
        if self.c != 1:
            raise ValueError("Dev 2 Station is single-server; c must equal 1")
        self.K = self._validate_count("K", K, allow_infinity=True)
        if self.K < 1:
            raise ValueError("K must be at least 1 because it includes the job in service")
        if not math.isfinite(mu) or mu <= 0:
            raise ValueError("mu must be a finite number greater than 0")
        if rng is None and service is None:
            raise ValueError("rng is required when service is not supplied")

        self.mu = float(mu)
        self.rng = rng
        self._service = service
        self.waiting: deque[tuple[Job, float, dict[str, Any]]] = deque()
        self.in_service: dict[str, tuple[Job, float, float, dict[str, Any]]] = {}
        self.records: list[dict[str, Any]] = []
        self.arrivals = 0
        self.accepted = 0
        self.blocked = 0
        self.departures = 0

        self._population = 0
        self._area_L = 0.0
        self._area_Lq = 0.0
        self._busy_server_area = 0.0
        self._last_stat_time = 0.0
        self._finalized = False

    def initialize(self) -> None:
        pass

    def handle_event(self, event) -> None:
        if event.event_type == "ARRIVAL":
            self._handle_arrival(event.payload)
        elif event.event_type == "DEPARTURE":
            self._handle_departure(event.payload)
        else:
            raise ValueError(f"Station LP {self.lp_id} cannot handle {event.event_type!r}")

    def _handle_arrival(self, payload: Any) -> None:
        job = self._coerce_job(payload)
        self._advance_areas()
        self.arrivals += 1

        if self._population >= self.K:
            self.blocked += 1
            self.records.append({
                "job_id": job.job_id,
                "created_at": job.created_at,
                "data": job.data,
                "arrival_time": self.now,
                "start_time": None,
                "departure_time": None,
                "waiting_time": None,
                "response_time": None,
                "outcome": "blocked",
            })
            return

        self.accepted += 1
        record = {
            "job_id": job.job_id,
            "created_at": job.created_at,
            "data": job.data,
            "arrival_time": self.now,
            "start_time": None,
            "departure_time": None,
            "waiting_time": None,
            "response_time": None,
            "outcome": "in_system",
        }
        self.records.append(record)
        self._population += 1
        if len(self.in_service) < self.c:
            self._start_service(job, self.now, record)
        else:
            self.waiting.append((job, self.now, record))

    def _handle_departure(self, payload: Any) -> None:
        job = self._coerce_job(payload)
        if job.job_id not in self.in_service:
            raise ValueError(f"departure for job {job.job_id!r} that is not in service")

        self._advance_areas()
        active_job, arrival_time, start_time, record = self.in_service.pop(job.job_id)
        self.departures += 1
        record.update(
            start_time=start_time,
            departure_time=self.now,
            waiting_time=start_time - arrival_time,
            response_time=self.now - arrival_time,
            outcome="departed",
        )
        self._population -= 1

        if self.waiting:
            next_job, next_arrival, next_record = self.waiting.popleft()
            self._start_service(next_job, next_arrival, next_record)

    def _start_service(self, job: Job, arrival_time: float, record: dict[str, Any]) -> None:
        start_time = self.now
        record["start_time"] = start_time
        self.in_service[job.job_id] = (job, arrival_time, start_time, record)
        delay = self._sample_service()
        self.schedule(delay, "DEPARTURE", payload=job, priority=0)

    def _sample_service(self) -> float:
        delay = self._service(self.rng) if self._service else self.rng.expovariate(self.mu)
        if not math.isfinite(delay) or delay < 0:
            raise ValueError(f"service sampler must return a finite non-negative delay, got {delay}")
        return float(delay)

    def _advance_areas(self) -> None:
        elapsed = self.now - self._last_stat_time
        if elapsed < 0:
            raise RuntimeError("station statistics cannot move backwards in virtual time")
        self._area_L += self._population * elapsed
        self._area_Lq += len(self.waiting) * elapsed
        self._busy_server_area += len(self.in_service) * elapsed
        self._last_stat_time = self.now

    def finalize(self) -> None:
        if not self._finalized:
            self._advance_areas()
            self._finalized = True

    def get_statistics(self) -> dict[str, Any]:
        duration = self.now
        means = [record["response_time"] for record in self.records if record["response_time"] is not None]
        waits = [record["waiting_time"] for record in self.records if record["waiting_time"] is not None]
        return {
            "arrivals": self.arrivals,
            "accepted": self.accepted,
            "blocked": self.blocked,
            "departures": self.departures,
            "in_system": self._population,
            "P_block": self.blocked / self.arrivals if self.arrivals else 0.0,
            "W": sum(means) / len(means) if means else None,
            "Wq": sum(waits) / len(waits) if waits else None,
            "L": self._area_L / duration if duration > 0 else 0.0,
            "Lq": self._area_Lq / duration if duration > 0 else 0.0,
            "busy_server_area": self._busy_server_area,
            "mean_busy_servers": self._busy_server_area / duration if duration > 0 else 0.0,
            "U": (self._busy_server_area / (self.c * duration)
                  if duration > 0 and math.isfinite(self.c) else None),
            "records": [record.copy() for record in self.records],
        }

    def _coerce_job(self, payload: Any) -> Job:
        if isinstance(payload, Job):
            return payload
        # Keep interoperability with older examples and callers that use ids.
        if payload is None:
            raise ValueError("ARRIVAL/DEPARTURE payload must be a Job or a non-None job id")
        return Job(job_id=str(payload), created_at=self.now, data=payload)

    @staticmethod
    def _validate_count(name: str, value: int | float, allow_infinity: bool) -> int | float:
        if allow_infinity and isinstance(value, (int, float)) and math.isinf(value) and value > 0:
            return INFINITY
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"{name} must be a positive integer" + (" or infinity" if allow_infinity else ""))
        return value


class MM1(Station):
    """Named M/M/1 preset: one FIFO server and unbounded capacity."""

    def __init__(self, lp_id: int, mu: float, rng, service=None, **kwargs: Any) -> None:
        super().__init__(lp_id, mu, rng, c=1, K=INFINITY, service=service, **kwargs)


class MM1K(Station):
    """Named M/M/1/K preset: one FIFO server and finite total capacity."""

    def __init__(
        self,
        lp_id: int,
        mu: float,
        rng,
        K: int,
        service=None,
        **kwargs: Any,
    ) -> None:
        if isinstance(K, bool) or not isinstance(K, int) or K < 1:
            raise ValueError("M/M/1/K requires a positive integer K")
        super().__init__(lp_id, mu, rng, c=1, K=K, service=service, **kwargs)


# ``Server`` is the name used by the core smoke example.
Server = Station

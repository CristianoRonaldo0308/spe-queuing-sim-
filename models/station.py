"""FIFO M/M/c/K stations, including single-server Dev 2 presets."""
from __future__ import annotations

import math
from collections import deque
from collections.abc import Callable
from typing import Any

from bkitevsim.core import BkSysLogicalProcess

from .job import Job
from .routing import StationRouter

INFINITY = math.inf


def preset_parameters(name: str, **parameters: Any) -> dict[str, Any]:
    """Validate and return capacity parameters for a standard M/M queue."""
    model = name.strip().upper().replace(" ", "").replace("∞", "INF")
    if model == "M/M/1":
        allowed, result = set(), {"c": 1, "K": INFINITY}
    elif model == "M/M/1/K":
        allowed, result = {"K"}, {"c": 1}
    elif model == "M/M/INF":
        allowed, result = set(), {"c": INFINITY, "K": INFINITY}
    elif model == "M/M/N/N":
        allowed = {"n"}
        if "n" not in parameters:
            raise ValueError("preset M/M/n/n requires n")
        result = {"c": parameters["n"], "K": parameters["n"]}
    elif model == "M/M/C":
        allowed, result = {"c"}, {"K": INFINITY}
    elif model == "M/M/C/K":
        allowed, result = {"c", "K"}, {}
    else:
        raise ValueError(f"unknown queueing preset {name!r}")
    unexpected, missing = set(parameters) - allowed, allowed - set(parameters)
    if unexpected:
        raise TypeError(f"unexpected parameter(s) for {name}: {', '.join(sorted(unexpected))}")
    if missing:
        raise ValueError(f"preset {name} requires {', '.join(sorted(missing))}")
    for key, value in parameters.items():
        Station._validate_count(key, value, allow_infinity=False)
    result.update({key: value for key, value in parameters.items() if key != "n"})
    if result["K"] < result["c"]:
        raise ValueError("K must be at least c (capacity includes jobs in service)")
    return result


class Station(BkSysLogicalProcess):
    """FIFO station with ``c`` parallel servers and total capacity ``K``.

    ``K`` includes customers in service. ``c=inf, K=inf`` is M/M/∞ and
    ``c=K=n`` is M/M/n/n. Departures can be forwarded to ``next_station``.
    """

    def __init__(self, lp_id: int, mu: float, rng, c: int | float = 1,
                 K: int | float = INFINITY, service: Callable[[Any], float] | None = None,
                 next_station: int | None = None, warmup_time: float = 0.0,
                 router: StationRouter | None = None, **_: Any) -> None:
        super().__init__(lp_id)
        self.c, self.K = self._validate_count("c", c, True), self._validate_count("K", K, True)
        if self.K < self.c:
            raise ValueError("K must be at least c (capacity includes jobs in service)")
        if not math.isfinite(mu) or mu <= 0:
            raise ValueError("mu must be a finite number greater than 0")
        if rng is None and service is None:
            raise ValueError("rng is required when service is not supplied")
        if next_station is not None and (isinstance(next_station, bool) or not isinstance(next_station, int)
                                         or next_station < 0):
            raise ValueError("next_station must be a non-negative LP id or None")
        self.mu, self.rng, self.next_station, self._service = float(mu), rng, next_station, service
        if router is not None and next_station is not None:
            raise ValueError("configure either router or next_station")
        self.router = router
        if type(warmup_time) not in (int, float) or not math.isfinite(warmup_time) or warmup_time < 0:
            raise ValueError("warmup_time must be finite and non-negative")
        self.warmup_time = warmup_time
        self.waiting: deque[tuple[Job, float, dict[str, Any]]] = deque()
        self.in_service: dict[str, tuple[Job, float, float, dict[str, Any]]] = {}
        self.records: list[dict[str, Any]] = []
        self.arrivals = self.accepted = self.blocked = self.departures = 0
        self._population = 0
        self._area_L = self._area_Lq = self._busy_server_area = 0.0
        self._last_stat_time = 0.0
        self._finalized = False

    @classmethod
    def mm_infinite(cls, lp_id: int, mu: float, rng, **kwargs: Any) -> Station:
        return cls(lp_id, mu, rng, c=INFINITY, K=INFINITY, **kwargs)

    @classmethod
    def erlang_loss(cls, lp_id: int, n: int, mu: float, rng, **kwargs: Any) -> Station:
        return cls(lp_id, mu, rng, **preset_parameters("M/M/n/n", n=n), **kwargs)

    @classmethod
    def mmc(cls, lp_id: int, c: int, mu: float, rng, **kwargs: Any) -> Station:
        return cls(lp_id, mu, rng, **preset_parameters("M/M/c", c=c), **kwargs)

    @classmethod
    def mmck(cls, lp_id: int, c: int, K: int, mu: float, rng, **kwargs: Any) -> Station:
        return cls(lp_id, mu, rng, **preset_parameters("M/M/c/K", c=c, K=K), **kwargs)

    def initialize(self) -> None:
        pass

    @property
    def number_in_system(self) -> int:
        return self._population

    @property
    def busy_servers(self) -> int:
        return len(self.in_service)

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
            self.records.append(self._record(job, "blocked"))
            return
        self.accepted += 1
        record = self._record(job, "in_system")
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
        active, arrival, start, record = self.in_service.pop(job.job_id)
        self.departures += 1
        self._population -= 1
        record.update(start_time=start, departure_time=self.now, waiting_time=start - arrival,
                      response_time=self.now - arrival, outcome="departed")
        target = self.next_station
        if self.router is not None:
            target = self.router.next_station()
            record["routed_to"] = target
        if target is not None:
            self.schedule(0.0, "ARRIVAL", receiver_id=target, payload=active, priority=1)
        if self.waiting:
            next_job, next_arrival, next_record = self.waiting.popleft()
            self._start_service(next_job, next_arrival, next_record)

    def _record(self, job: Job, outcome: str) -> dict[str, Any]:
        return {"job_id": job.job_id, "created_at": job.created_at, "data": job.data,
                "arrival_time": self.now, "start_time": None, "departure_time": None,
                "waiting_time": None, "response_time": None, "outcome": outcome}

    def _start_service(self, job: Job, arrival: float, record: dict[str, Any]) -> None:
        start = self.now
        record["start_time"] = start
        self.in_service[job.job_id] = (job, arrival, start, record)
        self.schedule(self._sample_service(), "DEPARTURE", payload=job, priority=0)

    def _sample_service(self) -> float:
        delay = self._service(self.rng) if self._service else self.rng.expovariate(self.mu)
        if not math.isfinite(delay) or delay < 0:
            raise ValueError(f"service sampler must return a finite non-negative delay, got {delay}")
        return float(delay)

    def _advance_areas(self) -> None:
        if self.now < self._last_stat_time:
            raise RuntimeError("station statistics cannot move backwards in virtual time")
        elapsed = max(0.0, self.now - max(self._last_stat_time, self.warmup_time))
        self._area_L += self._population * elapsed
        self._area_Lq += len(self.waiting) * elapsed
        self._busy_server_area += len(self.in_service) * elapsed
        self._last_stat_time = self.now

    def finalize(self) -> None:
        if not self._finalized:
            self._advance_areas()
            self._finalized = True

    def get_statistics(self) -> dict[str, Any]:
        duration = max(0.0, self.now - self.warmup_time)
        arrivals = self.arrivals
        blocked = self.blocked
        departures = self.departures
        observed = self.records
        if self.warmup_time:
            observed = [r for r in self.records if r["arrival_time"] >= self.warmup_time]
            arrivals = len(observed)
            blocked = sum(r["outcome"] == "blocked" for r in observed)
            departures = sum(
                r["departure_time"] is not None and r["departure_time"] >= self.warmup_time
                for r in self.records
            )
        departed = [r for r in observed if r["response_time"] is not None]
        probability = blocked / arrivals if arrivals else 0.0
        utilization = self._busy_server_area / (self.c * duration) if duration and math.isfinite(self.c) else None
        return {"arrivals": arrivals, "accepted": arrivals - blocked, "admitted": arrivals - blocked,
                "blocked": blocked, "departures": departures, "completed": departures,
                "in_system": self._population, "number_in_system": self._population,
                "queue_length": len(self.waiting), "busy_servers": len(self.in_service),
                "P_block": probability, "blocking_probability": probability,
                "throughput": departures / duration if duration else 0.0,
                "W": sum(r["response_time"] for r in departed) / len(departed) if departed else None,
                "Wq": sum(r["waiting_time"] for r in departed) / len(departed) if departed else None,
                "L": self._area_L / duration if duration else 0.0,
                "Lq": self._area_Lq / duration if duration else 0.0,
                "busy_server_area": self._busy_server_area,
                "mean_busy_servers": self._busy_server_area / duration if duration else 0.0,
                "U": utilization, "utilization": utilization, "observation_time": duration,
                "records": [r.copy() for r in self.records]}

    def _coerce_job(self, payload: Any) -> Job:
        if isinstance(payload, Job):
            return payload
        if payload is None:
            raise ValueError("ARRIVAL/DEPARTURE payload must be a Job or non-None job id")
        return Job(job_id=str(payload), created_at=self.now, data=payload)

    @staticmethod
    def _validate_count(name: str, value: int | float, allow_infinity: bool) -> int | float:
        if allow_infinity and isinstance(value, (int, float)) and math.isinf(value) and value > 0:
            return INFINITY
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"{name} must be a positive integer" + (" or infinity" if allow_infinity else ""))
        return value


class MM1(Station):
    def __init__(self, lp_id: int, mu: float, rng, service=None, **kwargs: Any) -> None:
        super().__init__(lp_id, mu, rng, c=1, K=INFINITY, service=service, **kwargs)


class MM1K(Station):
    def __init__(self, lp_id: int, mu: float, rng, K: int, service=None, **kwargs: Any) -> None:
        super().__init__(lp_id, mu, rng, **preset_parameters("M/M/1/K", K=K), service=service, **kwargs)


class MMInfinity(Station):
    def __init__(self, lp_id: int, mu: float, rng, service=None, **kwargs: Any) -> None:
        super().__init__(lp_id, mu, rng, c=INFINITY, K=INFINITY, service=service, **kwargs)


class MMNN(Station):
    def __init__(self, lp_id: int, mu: float, rng, n: int, service=None, **kwargs: Any) -> None:
        super().__init__(lp_id, mu, rng, **preset_parameters("M/M/n/n", n=n), service=service, **kwargs)


class MMC(Station):
    def __init__(self, lp_id: int, mu: float, rng, c: int, service=None, **kwargs: Any) -> None:
        super().__init__(lp_id, mu, rng, **preset_parameters("M/M/c", c=c), service=service, **kwargs)


class MMCK(Station):
    def __init__(self, lp_id: int, mu: float, rng, c: int, K: int, service=None, **kwargs: Any) -> None:
        super().__init__(lp_id, mu, rng, **preset_parameters("M/M/c/K", c=c, K=K), service=service, **kwargs)


Server = Station

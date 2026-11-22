"""Shared helpers for the single-server queue examples."""
from __future__ import annotations

import math
from typing import Any

from bkitevsim.core import Simulation, SimulationOptions
from models import MM1, MM1K, Source

SOURCE_ID, SERVER_ID = 0, 1


def build_simulation(
    *,
    model: str,
    lam: float = 5.0,
    mu: float = 10.0,
    end_time: float = 20_000.0,
    seed: int = 42,
    dispatcher: str = "sequential",
    queue: str = "ladder",
    bucket_width: float = 1.0,
    trace_file: str | None = None,
    max_jobs: int | None = None,
    interarrival=None,
    service=None,
    capacity: int | None = None,
) -> Simulation:
    """Build a seeded Source → Server simulation for either Dev 2 model."""
    if model not in {"mm1", "mm1k"}:
        raise ValueError("model must be 'mm1' or 'mm1k'")
    if model == "mm1k" and (
        isinstance(capacity, bool) or not isinstance(capacity, int) or capacity < 1
    ):
        raise ValueError("M/M/1/K requires a positive integer capacity")

    options = SimulationOptions(
        end_time=end_time,
        dispatcher=dispatcher,
        queue=queue,
        bucket_width=bucket_width,
        seed=seed,
        trace_file=trace_file,
    )
    server_class = MM1 if model == "mm1" else MM1K
    sim = Simulation(options, models={"Source": Source, "Server": server_class})
    sim.create_lp(
        SOURCE_ID,
        "Source",
        lam=lam,
        target=SERVER_ID,
        rng=sim.rng("arrival"),
        max_jobs=max_jobs,
        interarrival=interarrival,
    )
    server_params: dict[str, Any] = {
        "mu": mu,
        "rng": sim.rng("service"),
        "service": service,
    }
    if model == "mm1k":
        server_params["K"] = capacity
    sim.create_lp(SERVER_ID, "Server", **server_params)
    return sim


def theoretical_mm1(lam: float, mu: float) -> dict[str, float] | None:
    """Return steady-state M/M/1 metrics, or None when the queue is unstable."""
    if not math.isfinite(lam) or lam <= 0 or not math.isfinite(mu) or mu <= 0:
        raise ValueError("lam and mu must be finite numbers greater than 0")
    if lam >= mu:
        return None
    rho = lam / mu
    return {
        "W": 1.0 / (mu - lam),
        "Wq": rho / (mu - lam),
        "L": rho / (1.0 - rho),
        "Lq": rho * rho / (1.0 - rho),
        "U": rho,
        "P_block": 0.0,
    }


def theoretical_mm1k(lam: float, mu: float, capacity: int) -> dict[str, float]:
    """Return exact steady-state M/M/1/K metrics for finite capacity."""
    if not math.isfinite(lam) or lam <= 0 or not math.isfinite(mu) or mu <= 0:
        raise ValueError("lam and mu must be finite numbers greater than 0")
    if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity < 1:
        raise ValueError("capacity must be a positive integer")

    rho = lam / mu
    # Scale from the larger end of the geometric sequence to avoid overflow.
    weights = [0.0] * (capacity + 1)
    if rho <= 1:
        weights[0] = 1.0
        for n in range(1, capacity + 1):
            weights[n] = weights[n - 1] * rho
    else:
        weights[capacity] = 1.0
        for n in range(capacity - 1, -1, -1):
            weights[n] = weights[n + 1] / rho

    normalizer = sum(weights)
    p0 = weights[0] / normalizer
    p_block = weights[capacity] / normalizer
    mean_jobs = sum(n * weight for n, weight in enumerate(weights)) / normalizer
    lambda_effective = lam * (1.0 - p_block)
    mean_busy = 1.0 - p0
    mean_queue = mean_jobs - mean_busy
    return {
        "W": mean_jobs / lambda_effective,
        "Wq": mean_queue / lambda_effective,
        "L": mean_jobs,
        "Lq": mean_queue,
        "U": mean_busy,
        "P_block": p_block,
    }


def print_metric(name: str, observed: float | None, expected: float | None) -> None:
    if observed is None:
        print(f"{name:<7} mô phỏng: chưa có job hoàn tất")
    elif expected is None:
        print(f"{name:<7} mô phỏng: {observed:.4f}")
    else:
        error = abs(observed - expected) / abs(expected) if expected else abs(observed)
        print(f"{name:<7} mô phỏng: {observed:.4f} | lý thuyết: {expected:.4f} | sai số: {error:.2%}")

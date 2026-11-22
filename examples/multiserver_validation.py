"""Independent Dev 3 harness: python -m examples.multiserver_validation.

Uses demonstration traffic, not Dev 2's production models. Long runs start empty;
the report retains startup bias and uses five independent seeds, with a Student-t
95% interval for replication means (df=4). This is a baseline validation study.
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
from pathlib import Path

from bkitevsim.core import BkSysLogicalProcess, Simulation, SimulationOptions
from models import Station

CASES = {"mm_inf": (math.inf, math.inf), "mm_n_n": (2, 2),
         "mm_c": (2, math.inf), "mm_c_k": (2, 5)}


class DemoSource(BkSysLogicalProcess):
    """Poisson input with integer payloads and a dedicated random stream."""

    def __init__(self, lp_id, lam, rng):
        super().__init__(lp_id)
        self.lam, self.rng, self.generated = lam, rng, 0

    def initialize(self):
        self.schedule(self.rng.expovariate(self.lam), "GENERATE")

    def handle_event(self, event):
        self.generated += 1
        self.schedule(0, "ARRIVAL", receiver_id=1, payload=self.generated, priority=1)
        self.schedule(self.rng.expovariate(self.lam), "GENERATE")


def theory(lam: float, mu: float, c: int | float, K: int | float) -> dict:
    """Stationary birth-death / Erlang-C reference for the small study cases."""
    a = lam / mu
    if c == math.inf:
        L, Lq, block, busy = a, 0.0, 0.0, a
    elif K != math.inf:
        weights = [1.0]
        for n in range(1, K + 1):
            weights.append(weights[-1] * lam / (min(n, c) * mu))
        probabilities = [w / sum(weights) for w in weights]
        L = sum(n * p for n, p in enumerate(probabilities))
        Lq = sum(max(n - c, 0) * p for n, p in enumerate(probabilities))
        block = probabilities[-1]
        busy = L - Lq
    else:
        rho = a / c
        if rho >= 1:
            raise ValueError("infinite-buffer stationary reference requires lam < c*mu")
        tail = a**c / math.factorial(c) / (1 - rho)
        p_wait = tail / (sum(a**n / math.factorial(n) for n in range(c)) + tail)
        Lq = p_wait * rho / (1 - rho)
        L, block, busy = Lq + a, 0.0, a
    effective = lam * (1 - block)
    return {"L": L, "Lq": Lq, "W": L / effective, "Wq": Lq / effective,
            "blocking_probability": block, "throughput": effective,
            "mean_busy_servers": busy}


def run_case(c, K, seed=1, duration=20_000, dispatcher="sequential", queue="heap") -> dict:
    """Run one reproducible replication with arrival rate 3 and service rate 2."""
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("duration must be finite and positive")
    sim = Simulation(SimulationOptions(end_time=duration, seed=seed, dispatcher=dispatcher, queue=queue),
                     models={"source": DemoSource, "station": Station})
    sim.create_lp(0, "source", lam=3, rng=sim.rng("arrival"))
    station = sim.create_lp(1, "station", c=c, K=K, mu=2, rng=sim.rng("service"))
    sim.run()
    return station.get_statistics()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duration", type=float, default=20_000)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = {"duration": args.duration, "seeds": [1, 2, 3, 4, 5],
              "warmup": 0, "ci": "Student-t 95%, df=4; five independent run means", "models": {}}
    for name, (c, K) in CASES.items():
        expected = theory(3, 2, c, K)
        runs = [run_case(c, K, seed, args.duration) for seed in report["seeds"]]
        metrics = {}
        for metric, reference in expected.items():
            values = [run[metric] for run in runs]
            mean = statistics.mean(values)
            half = 2.776445105 * statistics.stdev(values) / math.sqrt(len(values))
            metrics[metric] = {"theory": reference, "mean": mean,
                               "ci95": [mean - half, mean + half], "absolute_error": abs(mean - reference)}
        report["models"][name] = metrics
        print(f"{name}: L={metrics['L']['mean']:.4f} (theory {expected['L']:.4f}); "
              f"Pblock={metrics['blocking_probability']['mean']:.4f} "
              f"(theory {expected['blocking_probability']:.4f})")
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()

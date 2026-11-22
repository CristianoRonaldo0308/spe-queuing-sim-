"""Run a single-server queue experiment from a JSON configuration (FR-16)."""

import argparse
import asyncio
import json
import math
from pathlib import Path

from analysis.replications import run_replications, summarize
from examples._single_server import SERVER_ID, build_simulation, theoretical_mm1, theoretical_mm1k


def run_experiment(config: dict) -> dict:
    """Compare replication metrics with steady-state single-server theory."""
    config = config.copy()
    model = config.pop("model", "mm1_smoke")
    if model not in ("mm1_smoke", "mm1", "mm1k"):
        raise ValueError("model must be mm1_smoke, mm1 or mm1k")
    capacity = config.pop("capacity") if model == "mm1k" else None
    lam = config.pop("lam")
    mu = config.pop("mu")
    end_time = config.pop("end_time")
    seeds = config.pop("seeds")
    workers = config.pop("workers", 1)
    dispatcher = config.pop("dispatcher", "sequential")
    queue = config.pop("queue", "ladder")
    bucket_width = config.pop("bucket_width", 1.0)
    if config:
        raise ValueError(f"unknown configuration keys: {', '.join(sorted(config))}")
    numeric = (lam, mu, end_time, bucket_width)
    if any(type(value) not in (int, float) or not math.isfinite(value) for value in numeric):
        raise ValueError("lam, mu, end_time and bucket_width must be finite numbers")
    if min(lam, mu, end_time, bucket_width) <= 0:
        raise ValueError("lam, mu, end_time and bucket_width must be positive")
    if model == "mm1k":
        theory = theoretical_mm1k(lam, mu, capacity)
    else:
        theory = theoretical_mm1(lam, mu)
        if theory is None:
            raise ValueError("steady-state M/M/1 requires lam < mu")
    if not isinstance(seeds, list) or not seeds or any(type(seed) is not int for seed in seeds):
        raise ValueError("seeds must be a non-empty list of integers")
    if len(set(seeds)) != len(seeds):
        raise ValueError("replication seeds must be distinct")
    if type(workers) is not int or workers < 1:
        raise ValueError("workers must be a positive integer")
    if dispatcher not in ("sequential", "distributed_sequential"):
        raise ValueError("dispatcher must be sequential or distributed_sequential")
    if queue not in ("ladder", "heap"):
        raise ValueError("queue must be ladder or heap")

    def run_once(seed: int) -> dict:
        sim = build_simulation(
            model="mm1k" if model == "mm1k" else "mm1",
            lam=lam,
            mu=mu,
            end_time=end_time,
            seed=seed,
            dispatcher=dispatcher,
            queue=queue,
            bucket_width=bucket_width,
            capacity=capacity,
        )
        sim.run()
        metrics = sim.get_statistics()["lp_statistics"][SERVER_ID]
        return {"seed": seed, "metrics": {key: value for key, value in metrics.items() if key != "records"}}

    if workers == 1:
        runs = [run_once(seed) for seed in seeds]
    else:
        runs = asyncio.run(run_replications(run_once, seeds, workers))
    return {
        "model": model,
        "parameters": {
            "lam": lam,
            "mu": mu,
            "end_time": end_time,
            "dispatcher": dispatcher,
            "queue": queue,
            "bucket_width": bucket_width,
            **({"capacity": capacity} if model == "mm1k" else {}),
        },
        "runs": runs,
        "theory": theory,
        "summary": {
            metric: summarize([run["metrics"][metric] for run in runs if run["metrics"][metric] is not None])
            for metric in theory
        },
    }


def main() -> None:
    """Load a JSON file, run the experiment and write JSON results."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        config = json.loads(args.config.read_text(encoding="utf-8-sig"))
        if not isinstance(config, dict):
            raise ValueError("config must be a JSON object")
        result = json.dumps(run_experiment(config), indent=2, allow_nan=False)
        if args.output:
            args.output.write_text(result + "\n", encoding="utf-8")
        else:
            print(result)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))
    except ModuleNotFoundError as exc:
        if exc.name != "scipy":
            raise
        parser.error("95% intervals require SciPy. Install the analysis extra or use a single seed.")


if __name__ == "__main__":
    main()

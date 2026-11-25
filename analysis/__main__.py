"""Run a queue or four-station network experiment from JSON (FR-07, FR-16)."""

import argparse
import asyncio
import json
import math
from pathlib import Path

from analysis.network_models import build_four_node_network, network_metrics
from analysis.queue_models import MODEL_PRESETS, build_queue, consume_model_parameters, stationary_metrics
from analysis.replications import run_replications, summarize
from bkitevsim.core import SimulationOptions


def run_experiment(config: dict) -> dict:
    """Run independent replications of the requested model."""
    config = config.copy()
    model = config.pop("model", "mm1_smoke")
    if model == "four_node_network":
        model_parameters = {name: config.pop(name) for name in ("station_mu", "routes")}
    elif isinstance(model, str) and model in MODEL_PRESETS:
        capacities, model_parameters = consume_model_parameters(model, config)
        model_parameters["mu"] = config.pop("mu")
    else:
        raise ValueError(f"model must be one of {', '.join(MODEL_PRESETS)}, four_node_network")
    lam = config.pop("lam")
    end_time = config.pop("end_time")
    warmup_time = config.pop("warmup_time", 0.0)
    seeds = config.pop("seeds")
    workers = config.pop("workers", 1)
    dispatcher = config.pop("dispatcher", "sequential")
    queue = config.pop("queue", "ladder")
    bucket_width = config.pop("bucket_width", 1.0)
    if config:
        raise ValueError(f"unknown configuration keys: {', '.join(sorted(config))}")
    for name, value in {"lam": lam, "end_time": end_time, "bucket_width": bucket_width}.items():
        if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name} must be finite and positive")
    if type(warmup_time) not in (int, float) or not 0 <= warmup_time < end_time:
        raise ValueError("require 0 <= warmup_time < end_time")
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

    options = {"end_time": end_time, "dispatcher": dispatcher, "queue": queue, "bucket_width": bucket_width}
    parameters = {"lam": lam, "warmup_time": warmup_time, **options, **model_parameters}
    if model != "four_node_network":
        mu = model_parameters["mu"]
        theory = stationary_metrics(lam, mu, **capacities)

    def run_once(seed: int) -> dict:
        if model == "four_node_network":
            sim = build_four_node_network(
                SimulationOptions(seed=seed, **options),
                lam=lam, warmup_time=warmup_time, **model_parameters,
            )
            sim.run()
            return network_metrics(sim, seed, warmup_time)

        sim = build_queue(
            capacities=capacities,
            lam=lam,
            mu=mu,
            warmup_time=warmup_time,
            seed=seed,
            **options,
        )
        sim.run()
        per_lp = sim.get_statistics()["lp_statistics"]
        return {"seed": seed,
                "metrics": {key: value for key, value in per_lp[1].items() if key != "records"},
                "sink_metrics": {key: value for key, value in per_lp[2].items() if key != "records"}}

    if workers == 1:
        runs = [run_once(seed) for seed in seeds]
    else:
        runs = asyncio.run(run_replications(run_once, seeds, workers))
    result = {"model": model, "parameters": parameters, "runs": runs}
    if model == "four_node_network":
        return result
    return {
        **result,
        "theory": theory,
        "summary": {
            metric: summarize([run["metrics"][metric] for run in runs if run["metrics"][metric] is not None])
            for metric in theory
        },
        "summary_notes": {
            metric: {"missing_replications": sum(run["metrics"][metric] is None for run in runs),
                     "status": ("undefined" if reference is None else
                                "insufficient_data" if any(run["metrics"][metric] is None for run in runs)
                                else "ok")}
            for metric, reference in theory.items()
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
            args.output.parent.mkdir(parents=True, exist_ok=True)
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

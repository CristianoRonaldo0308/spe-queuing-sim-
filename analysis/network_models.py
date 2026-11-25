"""Build and measure the open network from the four-station example."""

import math

from bkitevsim.core import Simulation, SimulationOptions
from models import MM1, Sink, Source, StationRouter

STATION_IDS = {"CPU": 1, "Printer": 2, "Disk": 3, "IO": 4}
SINK_ID = 5
TARGET_IDS = {**STATION_IDS, "Sink": SINK_ID}


def build_four_node_network(
    options: SimulationOptions, *, lam: float, station_mu: dict, routes: dict, warmup_time: float,
) -> Simulation:
    """Build a fresh network with the same LP IDs and RNG streams as Dev 3."""
    if not isinstance(station_mu, dict) or station_mu.keys() != STATION_IDS.keys():
        raise ValueError("station_mu must contain rates for CPU, Printer, Disk and IO")
    if not isinstance(routes, dict) or routes.keys() != STATION_IDS.keys():
        raise ValueError("routes must contain destinations for CPU, Printer, Disk and IO")

    sim = Simulation(options, models={"source": Source, "station": MM1, "sink": Sink})
    sim.create_lp(0, "source", lam=lam, target=STATION_IDS["IO"], rng=sim.rng("arrival"))
    for name, lp_id in STATION_IDS.items():
        mu = station_mu[name]
        if type(mu) not in (int, float) or not math.isfinite(mu) or mu <= 0:
            raise ValueError(f"station_mu.{name} must be finite and positive")
        row = routes[name]
        if not isinstance(row, dict) or not row:
            raise ValueError(f"routes.{name} must be a non-empty object")
        unknown = row.keys() - TARGET_IDS.keys()
        if unknown:
            raise ValueError(f"routes.{name} has unknown destinations: {', '.join(sorted(unknown))}")
        # Canonical order keeps a seed reproducible when JSON keys are rearranged.
        probabilities = {target: row[key] for key, target in TARGET_IDS.items() if key in row}
        try:
            router = StationRouter(probabilities, sim.rng(f"route:{name.lower()}"))
        except ValueError as exc:
            raise ValueError(f"routes.{name}: {exc}") from exc
        if len(probabilities) == 1 and next(iter(probabilities.values())) == 1:
            routing = {"next_station": next(iter(probabilities))}
        else:
            routing = {"router": router}
        sim.create_lp(lp_id, "station", mu=mu, rng=sim.rng(f"service:{name}"),
                      warmup_time=warmup_time, **routing)
    sim.create_lp(SINK_ID, "sink", warmup_time=warmup_time)
    return sim


def network_metrics(sim: Simulation, seed: int, warmup_time: float) -> dict:
    """Read station and end-to-end metrics after a replication."""
    per_lp = sim.get_statistics()["lp_statistics"]
    sink = per_lp[SINK_ID]
    return {
        "seed": seed,
        "measurement_window": {
            "start_time": warmup_time,
            "duration": sink["observation_time"],
        },
        "station_metrics": {
            name: {metric: per_lp[lp_id][metric] for metric in ("throughput", "U")}
            for name, lp_id in STATION_IDS.items()
        },
        "sink_metrics": {metric: sink[metric] for metric in ("throughput", "W", "completed")},
    }

"""Run the four-node open network from the queueing network lecture, slide 4."""
from bkitevsim.core import Simulation, SimulationOptions
from models import MM1, Sink, Source, StationRouter


def run_baseline(seed: int = 42, duration: float = 2500, warmup: float = 250) -> None:
    sim = Simulation(SimulationOptions(seed=seed, end_time=duration),
                     models={"source": Source, "station": MM1, "sink": Sink})
    cpu, printer, disk, io, exit_lp = 1, 2, 3, 4, 5
    sim.create_lp(0, "source", lam=4, target=io, rng=sim.rng("arrival"))
    paths = {
        cpu: {"router": StationRouter({printer: 0.5, disk: 0.5}, sim.rng("route:cpu"))},
        printer: {"next_station": cpu},
        disk: {"router": StationRouter({cpu: 0.6, exit_lp: 0.4}, sim.rng("route:disk"))},
        io: {"next_station": cpu},
    }
    stations = {}
    for lp, name, service_mean in [(cpu, "CPU", .04), (printer, "Printer", .03),
                                   (disk, "Disk", .06), (io, "IO", .05)]:
        stations[name] = sim.create_lp(lp, "station", mu=1 / service_mean,
                                       rng=sim.rng("service:" + name), warmup_time=warmup, **paths[lp])
    sink = sim.create_lp(exit_lp, "sink", warmup_time=warmup)
    sim.run()
    for name, station in stations.items():
        stats = station.get_statistics()
        print(f"{name}: throughput={stats['throughput']:.4f}, U={stats['U']:.4f}")
    stats = sink.get_statistics()
    print(f"Sink: throughput={stats['throughput']:.4f}, W={stats['W']:.4f}")


if __name__ == "__main__":
    run_baseline()

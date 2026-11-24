"""Model configuration and stationary references for the common experiment CLI."""
import math

from bkitevsim.core import Simulation, SimulationOptions
from models import Sink, Source, Station, preset_parameters

MODEL_PRESETS = {"mm1_smoke": "M/M/1", "mm1": "M/M/1", "mm1k": "M/M/1/K",
                 "mm_inf": "M/M/INF", "mm_n_n": "M/M/n/n", "mm_c": "M/M/c", "mm_c_k": "M/M/c/K"}


def consume_model_parameters(model: str, config: dict) -> tuple[dict, dict]:
    """Consume only parameters applicable to the model; preserve old capacity key."""
    if model not in MODEL_PRESETS:
        raise ValueError(f"model must be one of {', '.join(MODEL_PRESETS)}")
    names = {"mm1k": ("capacity",), "mm_n_n": ("n",), "mm_c": ("c",),
             "mm_c_k": ("c", "K")}.get(model, ())
    parameters = {name: config.pop(name) for name in names}
    keywords = {("K" if key == "capacity" else key): value for key, value in parameters.items()}
    return preset_parameters(MODEL_PRESETS[model], **keywords), parameters


def build_queue(*, capacities: dict, lam: float, mu: float, end_time: float, seed: int,
                dispatcher: str, queue: str, bucket_width: float, warmup_time: float = 0.0) -> Simulation:
    """Build Source -> Station -> Sink using independent named random streams."""
    sim = Simulation(SimulationOptions(end_time=end_time, seed=seed, dispatcher=dispatcher,
                                       queue=queue, bucket_width=bucket_width),
                     models={"source": Source, "station": Station, "sink": Sink})
    sim.create_lp(0, "source", lam=lam, target=1, rng=sim.rng("arrival"))
    sim.create_lp(1, "station", mu=mu, rng=sim.rng("service"), next_station=2,
                  warmup_time=warmup_time, **capacities)
    sim.create_lp(2, "sink", warmup_time=warmup_time)
    return sim


def stationary_metrics(lam: float, mu: float, c: int | float, K: int | float) -> dict:
    """Birth-death reference with log weights for finite buffers, Erlang C otherwise.

    mu is per server. U is undefined for infinitely many servers.
    """
    if any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or x <= 0
           for x in (lam, mu)):
        raise ValueError("lam and mu must be finite and positive")
    Station._validate_count("c", c, True)
    Station._validate_count("K", K, True)
    if K < c:
        raise ValueError("K must be at least c")
    a = lam / mu
    if not math.isfinite(a) or a <= 0:
        raise ValueError("lam/mu is outside the supported floating-point range")
    if c == math.inf:
        busy, Lq, block = a, 0.0, 0.0
    elif K == math.inf:
        rho = a / c
        if rho >= 1:
            raise ValueError("steady-state M/M/c requires lam < c*mu")
        erlang_b = 1.0
        for n in range(1, c + 1):
            erlang_b = a * erlang_b / (n + a * erlang_b)
        p_wait = erlang_b / (1 - rho + rho * erlang_b)
        busy, Lq, block = a, p_wait * rho / (1 - rho), 0.0
    else:
        logs = [0.0]
        for n in range(1, K + 1):
            logs.append(logs[-1] + math.log(a) - math.log(min(n, c)))
        largest = max(logs)
        weights = [math.exp(value - largest) for value in logs]
        normalizer = math.fsum(weights)
        probabilities = [value / normalizer for value in weights]
        busy = math.fsum(min(n, c) * p for n, p in enumerate(probabilities))
        Lq = math.fsum(max(n - c, 0) * p for n, p in enumerate(probabilities))
        block = probabilities[-1]
    # Service flow avoids cancellation in lam*(1-P_block) under high blocking.
    throughput = mu * busy
    L = busy + Lq
    return {"L": L, "Lq": Lq, "W": L / throughput, "Wq": Lq / throughput,
            "U": busy / c if math.isfinite(c) else None, "P_block": block,
            "throughput": throughput, "mean_busy_servers": busy}

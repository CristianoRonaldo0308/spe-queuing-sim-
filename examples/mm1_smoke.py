"""Integrated M/M/1 example and comparison with steady-state theory.

Run from the repository root::

    python -m examples.mm1_smoke
    python -m examples.mm1_smoke --lam 9 --mu 10 --end 50000
"""
from __future__ import annotations

import argparse
import logging
import math

from bkitevsim.core import Simulation

from ._single_server import SERVER_ID, build_simulation, print_metric, theoretical_mm1
from ._single_server import SOURCE_ID as SOURCE_ID


def build(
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
) -> Simulation:
    """Build a reproducible Source → M/M/1 simulation."""
    return build_simulation(
        model="mm1",
        lam=lam,
        mu=mu,
        end_time=end_time,
        seed=seed,
        dispatcher=dispatcher,
        queue=queue,
        bucket_width=bucket_width,
        trace_file=trace_file,
        max_jobs=max_jobs,
        interarrival=interarrival,
        service=service,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--lam", type=float, default=5.0, help="arrival rate λ (default: 5)")
    parser.add_argument("--mu", type=float, default=10.0, help="service rate μ (default: 10)")
    parser.add_argument("--end", type=float, default=20_000.0, help="simulation end time")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--dispatcher", default="sequential", choices=["sequential", "distributed_sequential"])
    parser.add_argument("--queue", default="ladder", choices=["ladder", "heap"])
    parser.add_argument("--bucket-width", type=float, default=1.0)
    parser.add_argument("--trace", default=None, help="optional CSV event trace path")
    args = parser.parse_args()
    if not math.isfinite(args.lam) or args.lam <= 0:
        parser.error("--lam must be a finite number greater than 0")
    if not math.isfinite(args.mu) or args.mu <= 0:
        parser.error("--mu must be a finite number greater than 0")
    if not math.isfinite(args.end) or args.end <= 0:
        parser.error("--end must be a finite number greater than 0")
    logging.basicConfig(level=logging.WARNING)

    sim = build(
        lam=args.lam,
        mu=args.mu,
        end_time=args.end,
        seed=args.seed,
        dispatcher=args.dispatcher,
        queue=args.queue,
        bucket_width=args.bucket_width,
        trace_file=args.trace,
    )
    run_stats = sim.run()
    stats = sim.get_lp(SERVER_ID).get_statistics()
    theory = theoretical_mm1(args.lam, args.mu)
    rho = args.lam / args.mu

    print(f"M/M/1  λ={args.lam:g}  μ={args.mu:g}  ρ={rho:.3f}  seed={args.seed}")
    print(
        f"events={run_stats['events_processed']}  arrivals={stats['arrivals']}  "
        f"departures={stats['departures']}  wall={run_stats['wall_time']:.2f}s  "
        f"dispatcher={args.dispatcher}  queue={args.queue}"
    )
    if theory is None:
        print("Không có steady state khi λ ≥ μ; không tồn tại các metric trung bình lý thuyết hữu hạn.")
        for key in ("W", "Wq", "L", "Lq", "U"):
            print_metric(key, stats[key], None)
        print(f"P_block mô phỏng: {stats['P_block']:.4f} | lý thuyết: 0.0000")
    else:
        for key in ("W", "Wq", "L", "Lq", "U", "P_block"):
            print_metric(key, stats[key], theory[key])


if __name__ == "__main__":
    main()

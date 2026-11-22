"""Run independent simulations and summarize replication-level estimates."""

import asyncio
import math
from collections.abc import Callable
from statistics import mean, stdev
from typing import TypeVar

T = TypeVar("T")


async def run_replications(
    run_once: Callable[[int], T], seeds: list[int], workers: int = 1
) -> list[T]:
    """Run a fresh simulation per seed, returning results in seed order."""
    if workers < 1:
        raise ValueError("workers must be positive")
    if len(set(seeds)) != len(seeds):
        raise ValueError("replication seeds must be distinct")

    slots = asyncio.Semaphore(workers)

    async def run(seed: int) -> T:
        async with slots:
            return await asyncio.to_thread(run_once, seed)

    results = await asyncio.gather(*(run(seed) for seed in seeds), return_exceptions=True)
    completed = []
    for result in results:
        if isinstance(result, BaseException):
            raise result
        completed.append(result)
    return completed


def summarize(samples: list[float]) -> dict:
    """Return the sample mean and a two-sided Student t 95% interval."""
    if any(not math.isfinite(value) for value in samples):
        raise ValueError("samples must be finite")
    count = len(samples)
    if count == 0:
        return {"n": 0, "mean": None, "ci95": None}

    center = mean(samples)
    interval = None
    if count > 1:
        from scipy.stats import t

        margin = float(t.ppf(0.975, df=count - 1)) * stdev(samples) / math.sqrt(count)
        interval = [center - margin, center + margin]
    return {"n": count, "mean": center, "ci95": interval}

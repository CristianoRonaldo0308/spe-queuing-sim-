"""Probabilistic next-hop selection for one station in a queueing network."""
import math
from collections.abc import Mapping
from random import Random


class StationRouter:
    """One row of the routing matrix, including any exit via the Sink LP."""

    def __init__(self, probabilities: Mapping[int, float], rng: Random) -> None:
        self._rng = rng
        self._targets: list[int] = []
        self._bounds: list[float] = []
        total = 0.0
        for target, probability in probabilities.items():
            if type(target) is not int or target < 0:
                raise ValueError("route target must be a non-negative LP id")
            if type(probability) not in (int, float) or not 0 <= probability <= 1:
                raise ValueError("route probability must be in [0, 1]")
            if probability:
                total += probability
                self._targets.append(target)
                self._bounds.append(total)
        if not math.isclose(total, 1.0, rel_tol=0, abs_tol=1e-12):
            raise ValueError("route probabilities must sum to one")

    def next_station(self) -> int:
        draw = self._rng.random()
        for target, upper in zip(self._targets, self._bounds, strict=True):
            if draw < upper:
                return target
        return self._targets[-1]  # Round-off in the sum of probabilities.

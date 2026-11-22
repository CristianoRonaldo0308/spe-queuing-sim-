"""Reject configurations that would silently select another queueing model."""
import math
import random

import pytest

from models import MM1, MM1K, MMC, MMCK, MMNN, MMInfinity, Station, preset_parameters


@pytest.mark.parametrize(("model", "kwargs", "expected"), [
    ("M/M/1", {}, (1, math.inf)), ("M/M/1/K", {"K": 4}, (1, 4)),
    ("M/M/∞", {}, (math.inf, math.inf)), ("M/M/INF", {}, (math.inf, math.inf)),
    ("M/M/n/n", {"n": 2}, (2, 2)), ("M/M/c", {"c": 2}, (2, math.inf)),
    ("M/M/c/K", {"c": 2, "K": 4}, (2, 4)),
])
def test_valid_config(model, kwargs, expected):
    config = preset_parameters(model, **kwargs)
    s = Station(1, 1, random.Random(1), **config)
    assert (s.c, s.K) == expected


@pytest.mark.parametrize("invalid", [0, -1, True, 2.5, math.inf, -math.inf, math.nan, "2", None])
@pytest.mark.parametrize(("name", "cls", "field", "base"), [
    ("M/M/1/K", MM1K, "K", {}), ("M/M/n/n", MMNN, "n", {}),
    ("M/M/c", MMC, "c", {}), ("M/M/c/K", MMCK, "c", {"K": 4}),
    ("M/M/c/K", MMCK, "K", {"c": 2}),
])
def test_reject_invalid_finite_counts(invalid, name, cls, field, base):
    kwargs = {**base, field: invalid}
    with pytest.raises(ValueError):
        preset_parameters(name, **kwargs)
    with pytest.raises(ValueError):
        cls(1, 1, random.Random(1), **kwargs)


@pytest.mark.parametrize(("factory", "kwargs"), [
    (Station.erlang_loss, {"n": math.inf}), (Station.mmc, {"c": math.inf}),
    (Station.mmck, {"c": 2, "K": math.inf}), (Station.mmck, {"c": 3, "K": 2}),
])
def test_factories_enforce_model_constraints(factory, kwargs):
    with pytest.raises(ValueError):
        factory(lp_id=1, mu=1, rng=random.Random(1), **kwargs)


def test_capacity_below_servers_rejected():
    with pytest.raises(ValueError):
        preset_parameters("M/M/c/K", c=3, K=2)
    with pytest.raises(ValueError):
        MMCK(1, 1, random.Random(1), c=3, K=2)


def test_required_and_unexpected_parameters():
    with pytest.raises(ValueError):
        preset_parameters("M/M/c/K", c=2)
    with pytest.raises(TypeError):
        preset_parameters("M/M/c", c=2, K=4)
    with pytest.raises(ValueError):
        preset_parameters("unknown")


def test_unbounded_presets_remain_available():
    assert MM1(1, 1, random.Random(1)).K == math.inf
    assert MMInfinity(1, 1, random.Random(1)).c == math.inf

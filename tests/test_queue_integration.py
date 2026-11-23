"""Cross-module checks for the Dev 3/4 CLI, analytical references and Sink."""
import json
import math

import pytest

from analysis.__main__ import run_experiment
from analysis.queue_models import stationary_metrics
from bkitevsim.core import Event, Simulation, SimulationOptions
from examples._single_server import theoretical_mm1, theoretical_mm1k
from models import Sink, Source, Station


@pytest.mark.parametrize(("model", "params"), [
    ("mm1", {}), ("mm1k", {"capacity": 4}), ("mm_inf", {}),
    ("mm_n_n", {"n": 3}), ("mm_c", {"c": 3}), ("mm_c_k", {"c": 3, "K": 6}),
])
def test_cli_models_and_json(model, params):
    config = {"model": model, "lam": 2, "mu": 3, "end_time": 100, "seeds": [42], **params}
    result = run_experiment(config)
    json.dumps(result, allow_nan=False)
    run = result["runs"][0]
    assert run["metrics"]["departures"] == run["sink_metrics"]["completed"] > 0
    assert run["metrics"]["W"] == pytest.approx(run["sink_metrics"]["W"])
    assert result == run_experiment(config)
    if model == "mm_inf":
        assert result["theory"]["U"] is None
        assert result["summary_notes"]["U"]["status"] == "undefined"


@pytest.mark.parametrize(("c", "K"), [(1, math.inf), (1, 1), (1, 5)])
def test_theory_agrees_with_single_server_reference(c, K):
    expected = theoretical_mm1(2, 3) if K == math.inf else theoretical_mm1k(2, 3, K)
    actual = stationary_metrics(2, 3, c, K)
    for key, value in expected.items():
        assert actual[key] == pytest.approx(value)


def test_erlang_loss_and_overload_reference():
    # a=2, n=3 -> Erlang B = (8/6) / (1+2+2+8/6) = 4/19.
    stats = stationary_metrics(4, 2, 3, 3)
    assert stats["P_block"] == pytest.approx(4 / 19)
    assert stats["W"] == pytest.approx(0.5)
    assert stats["Lq"] == stats["Wq"] == 0
    assert all(value is None or math.isfinite(value)
               for value in stationary_metrics(1000, 1, 3, 1000).values())
    with pytest.raises(ValueError, match="lam < c"):
        stationary_metrics(6, 2, 3, math.inf)


@pytest.mark.parametrize(("c", "K", "lam"), [(3, math.inf, 2), (4, 4, 12), (3, 7, 10)])
def test_multiple_loads_against_theory(c, K, lam):
    model = "mm_c" if K == math.inf else "mm_c_k"
    config = {"model": model, "c": c, "lam": lam, "mu": 2, "end_time": 10000, "seeds": [42]}
    if K != math.inf:
        config["K"] = K
    result = run_experiment(config)
    observed = result["runs"][0]["metrics"]
    for metric in ("L", "Lq", "W", "Wq", "U", "P_block"):
        assert observed[metric] == pytest.approx(result["theory"][metric], rel=0.1, abs=0.03)


def test_sink_tandem_measures_end_to_end_not_last_station_time():
    sim = Simulation(SimulationOptions(end_time=20), models={"source": Source, "station": Station, "sink": Sink})
    sim.create_lp(0, "source", lam=1, target=1, rng=None, max_jobs=1,
                  interarrival=lambda _: 1, job_data=lambda _: {"tag": "original"})
    sim.create_lp(1, "station", mu=1, rng=None, c=2, service=lambda _: 2, next_station=2)
    second = sim.create_lp(2, "station", mu=1, rng=None, c=2, service=lambda _: 3, next_station=3)
    sink = sim.create_lp(3, "sink")
    sim.run()
    assert second.get_statistics()["W"] == 3
    assert sink.get_statistics()["W"] == 5
    assert sink.records == [{"job_id": "0:1", "created_at": 1, "completion_time": 6,
                             "response_time": 5, "data": {"tag": "original"}}]


def test_sink_rejects_wrong_event_and_handles_empty_run():
    sink = Sink(1)
    assert sink.get_statistics()["W"] is None
    with pytest.raises(ValueError):
        sink.handle_event(Event(0, 0, 1, "DONE", "raw"))


def test_short_cli_run_marks_missing_samples():
    result = run_experiment({"model": "mm_c", "c": 3, "lam": 2, "mu": 3,
                             "end_time": 1e-10, "seeds": [42]})
    assert result["summary"]["W"] == {"n": 0, "mean": None, "ci95": None}
    assert result["summary_notes"]["W"]["missing_replications"] == 1


def test_threaded_replications_match_sequential():
    pytest.importorskip("scipy")
    config = {"model": "mm_c_k", "c": 3, "K": 6, "lam": 4, "mu": 2,
              "end_time": 100, "seeds": [1, 2, 3]}
    assert run_experiment(config) == run_experiment({**config, "workers": 2})


def test_warmup_keeps_pending_jobs_and_clips_observation_window():
    sim = Simulation(
        SimulationOptions(end_time=8),
        models={"source": Source, "station": Station, "sink": Sink},
    )
    intervals = iter([1, 2])
    sim.create_lp(0, "source", lam=1, target=1, rng=None, max_jobs=2,
                  interarrival=lambda _: next(intervals))
    station = sim.create_lp(1, "station", mu=1, rng=None, service=lambda _: 4,
                            next_station=2, warmup_time=4)
    sink = sim.create_lp(2, "sink", warmup_time=4)
    sim.run()
    metrics = station.get_statistics()
    assert metrics["observation_time"] == 4
    assert metrics["arrivals"] == 0
    assert metrics["departures"] == 1
    assert metrics["in_system"] == 1
    assert metrics["L"] == 1.25
    assert metrics["Lq"] == 0.25
    assert metrics["U"] == 1
    assert metrics["W"] is None
    assert sink.get_statistics()["completed"] == 1
    assert sink.get_statistics()["throughput"] == 0.25
    assert sink.get_statistics()["W"] is None

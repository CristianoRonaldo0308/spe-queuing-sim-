import asyncio
import json
from pathlib import Path

import pytest

from analysis.__main__ import run_experiment
from analysis.replications import run_replications, summarize
from async_layer.completion_demo import Client, ReplyStation, run_demo
from bkitevsim.core import BkSysCoEventLoop


def test_virtual_completion_deadline_and_ignored_replies():
    trace = run_demo()
    expected = {
        "A": [(4, "timed out"), (5, "ignored completed")],
        "B": [(2, "completed"), (3, "ignored deadline")],
        "C": [(1, "cancelled"), (3, "ignored completed"), (6, "ignored deadline")],
        "D": [(1, "communication error"), (3, "ignored completed"), (6, "ignored deadline")],
        "E": [(0, "blocked"), (6, "ignored deadline")],
    }
    for job, outcomes in expected.items():
        assert [(time, status) for time, key, status in trace if key == job] == [(0, "submitted"), *outcomes]


def test_deadline_wins_over_station_completion_at_the_same_time():
    loop = BkSysCoEventLoop(end_time=2)
    trace = []
    station = ReplyStation(0, mu=1, rng=None, service=lambda _: 1)
    client = Client(1, "A", trace, station_id=0, deadline=1)
    for lp in (station, client):
        loop.register_lp(lp)
        lp.set_event_loop(loop)
    loop.run()

    assert trace == [(0, "A", "submitted"), (1, "A", "ignored completed"), (1, "A", "timed out")]
    assert station.departures == 1


def test_replications_return_seed_order():
    assert asyncio.run(run_replications(lambda seed: seed * 2, [7, 2, 4], workers=2)) == [14, 4, 8]


def test_student_t_interval():
    pytest.importorskip("scipy")
    result = summarize([1, 2, 3])
    assert result["n"] == 3
    assert result["mean"] == 2
    assert result["ci95"] == pytest.approx([-0.4841377, 4.4841377])


def test_smoke_json_configuration():
    result = run_experiment({"lam": 5, "mu": 10, "end_time": 20, "seeds": [42]})
    metrics = result["runs"][0]["metrics"]
    assert metrics["departures"] > 0
    assert result["summary"]["W"] == {"n": 1, "mean": metrics["W"], "ci95": None}
    assert result["theory"]["W"] == pytest.approx(0.2)


def test_smoke_reports_missing_samples():
    result = run_experiment({"lam": 5, "mu": 10, "end_time": 1e-10, "seeds": [42]})
    metrics = result["runs"][0]["metrics"]
    assert metrics["departures"] == 0
    assert metrics["W"] is None
    assert result["summary"]["W"] == {"n": 0, "mean": None, "ci95": None}


def test_mm1k_configuration_supports_overload_and_reports_blocking():
    result = run_experiment(
        {"model": "mm1k", "lam": 10, "mu": 5, "capacity": 1, "end_time": 200, "seeds": [42]}
    )
    metrics = result["runs"][0]["metrics"]
    assert result["parameters"]["capacity"] == 1
    assert metrics["blocked"] > 0
    assert metrics["P_block"] > 0
    assert result["theory"]["P_block"] == pytest.approx(2 / 3)
    assert result["summary"]["P_block"]["mean"] == metrics["P_block"]


def test_four_node_network_matches_dev3_baseline():
    config = json.loads(Path("configs/four_node_network.json").read_text(encoding="utf-8"))
    run, = run_experiment(config)["runs"]
    assert run["seed"] == 42
    assert run["measurement_window"] == {"start_time": 250, "duration": 2250}
    expected = {"CPU": (19.6871, 0.7916), "Printer": (9.8387, 0.2942),
                "Disk": (9.8484, 0.5910), "IO": (3.9618, 0.2017)}
    for name, (throughput, utilization) in expected.items():
        assert run["station_metrics"][name] == pytest.approx(
            {"throughput": throughput, "U": utilization}, abs=0.00005,
        )
    assert run["sink_metrics"]["throughput"] == pytest.approx(3.9636, abs=0.00005)
    assert run["sink_metrics"]["W"] == pytest.approx(1.4492, abs=0.00005)


@pytest.mark.parametrize(("route", "error"), [
    ({"Printer": 0.5, "Missing": 0.5}, "unknown destinations"),
    ({"Printer": 0.5, "Disk": 0.4}, "must sum to one"),
    ({"Printer": True}, r"must be in \[0, 1\]"),
])
def test_four_node_network_validates_routes(route, error):
    config = json.loads(Path("configs/four_node_network.json").read_text(encoding="utf-8"))
    config["routes"]["CPU"] = route
    with pytest.raises(ValueError, match=error):
        run_experiment(config)


def test_four_node_network_starts_fresh_for_each_seed():
    config = json.loads(Path("configs/four_node_network.json").read_text(encoding="utf-8"))
    config.update(end_time=100, warmup_time=10, seeds=[17, 5])
    runs = run_experiment(config)["runs"]
    assert [run["seed"] for run in runs] == [17, 5]
    for run in runs:
        assert [run] == run_experiment({**config, "seeds": [run["seed"]]})["runs"]

import asyncio

import pytest

from analysis.__main__ import run_experiment
from analysis.replications import run_replications, summarize
from async_layer.completion_demo import run_demo


def test_virtual_completion_deadline_and_ignored_replies():
    trace = run_demo()
    assert trace == [
        (0.0, "A", "submitted", None),
        (0.0, "B", "submitted", None),
        (2.0, "B", "completed", 42),
        (2.5, "B", "ignored DONE", None),
        (3.0, "B", "ignored DEADLINE", None),
        (4.0, "A", "timed out", None),
        (5.0, "A", "ignored DONE", None),
        (6.0, "A", "timeout observed", None),
        (6.0, "B", "result", 42),
    ]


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

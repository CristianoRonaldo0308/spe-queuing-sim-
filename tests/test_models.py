"""Functional tests for Dev 2's single-server queue models."""
from __future__ import annotations

from collections.abc import Callable

import pytest

from examples._single_server import SERVER_ID, SOURCE_ID
from examples.mm1_smoke import build as build_mm1
from examples.mm1k_smoke import build as build_mm1k


def fixed_sampler(*values: float) -> Callable:
    """Return a deterministic sampler that yields the supplied values in order."""
    remaining = iter(values)
    return lambda _rng: next(remaining)


def run_mm1_deterministic(end_time: float = 3.0):
    sim = build_mm1(
        lam=5.0,
        mu=10.0,
        end_time=end_time,
        seed=7,
        # A fourth arrival beyond the horizon keeps a queued event after t=2,
        # so the dispatcher advances to end_time=3 before finalizing statistics.
        max_jobs=4,
        interarrival=fixed_sampler(0.0, 0.1, 0.1, 10.0),
        service=lambda _rng: 1.0,
    )
    sim.run()
    return sim


def test_source_generates_and_server_receives_expected_arrivals():
    sim = run_mm1_deterministic()
    source = sim.get_lp(SOURCE_ID).get_statistics()
    server = sim.get_lp(SERVER_ID).get_statistics()

    assert source["generated"] == 3
    assert server["arrivals"] == 3
    assert [record["job_id"] for record in server["records"]] == ["0:1", "0:2", "0:3"]
    assert [record["arrival_time"] for record in server["records"]] == pytest.approx([0.0, 0.1, 0.2])


def test_single_server_serves_fifo_with_expected_start_and_departure_times():
    server = run_mm1_deterministic().get_lp(SERVER_ID).get_statistics()
    records = server["records"]

    assert [record["job_id"] for record in records] == ["0:1", "0:2", "0:3"]
    assert [record["start_time"] for record in records] == pytest.approx([0.0, 1.0, 2.0])
    assert [record["departure_time"] for record in records] == pytest.approx([1.0, 2.0, 3.0])
    assert [record["outcome"] for record in records] == ["departed"] * 3
    assert [record["waiting_time"] for record in records] == pytest.approx([0.0, 0.9, 1.8])
    assert [record["response_time"] for record in records] == pytest.approx([1.0, 1.9, 2.8])


def test_mm1_time_weighted_and_per_job_statistics():
    server = run_mm1_deterministic().get_lp(SERVER_ID).get_statistics()

    assert server["departures"] == 3
    assert server["in_system"] == 0
    assert server["W"] == pytest.approx(1.9)
    assert server["Wq"] == pytest.approx(0.9)
    assert server["L"] == pytest.approx(1.9)
    assert server["Lq"] == pytest.approx(0.9)
    assert server["busy_server_area"] == pytest.approx(3.0)
    assert server["U"] == pytest.approx(1.0)
    assert server["P_block"] == 0.0


def test_mm1k_blocks_arrival_when_total_capacity_including_service_is_full():
    sim = build_mm1k(
        capacity=2,
        lam=5.0,
        mu=10.0,
        end_time=3.0,
        seed=7,
        max_jobs=4,
        interarrival=fixed_sampler(0.0, 0.1, 0.1, 10.0),
        service=lambda _rng: 1.0,
    )
    sim.run()
    server = sim.get_lp(SERVER_ID).get_statistics()
    records = server["records"]

    assert server["arrivals"] == 3
    assert server["accepted"] == 2
    assert server["blocked"] == 1
    assert server["departures"] == 2
    assert server["in_system"] == 0
    assert server["P_block"] == pytest.approx(1 / 3)
    assert records[2]["job_id"] == "0:3"
    assert records[2]["outcome"] == "blocked"
    assert records[2]["start_time"] is None
    assert records[2]["departure_time"] is None


def test_mm1k_statistics_match_deterministic_trace():
    sim = build_mm1k(
        capacity=2,
        lam=5.0,
        mu=10.0,
        end_time=3.0,
        seed=7,
        max_jobs=4,
        interarrival=fixed_sampler(0.0, 0.1, 0.1, 10.0),
        service=lambda _rng: 1.0,
    )
    sim.run()
    server = sim.get_lp(SERVER_ID).get_statistics()

    assert server["W"] == pytest.approx(1.45)
    assert server["Wq"] == pytest.approx(0.45)
    assert server["L"] == pytest.approx(2.9 / 3.0)
    assert server["Lq"] == pytest.approx(0.3)
    assert server["busy_server_area"] == pytest.approx(2.0)
    assert server["U"] == pytest.approx(2 / 3)


def test_same_seed_produces_identical_arrival_service_and_statistics():
    def run(seed: int):
        sim = build_mm1(lam=5.0, mu=10.0, end_time=100.0, seed=seed)
        sim.run()
        return (
            sim.get_lp(SOURCE_ID).get_statistics(),
            sim.get_lp(SERVER_ID).get_statistics(),
        )

    assert run(seed=123) == run(seed=123)

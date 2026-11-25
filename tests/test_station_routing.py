from random import Random
from unittest.mock import Mock

import pytest

from bkitevsim.core import Simulation, SimulationOptions
from models import MM1, Sink, Source, StationRouter


@pytest.mark.parametrize("row", [{}, {2: .4}, {2: .8, 3: .3}, {2: -1}, {2: float("nan")},
                                 {True: 1}, {-1: 1}, {2: True}])
def test_invalid_row(row):
    with pytest.raises(ValueError):
        StationRouter(row, Random(0))


def test_reproducible_and_zero_probability():
    def sequence():
        router = StationRouter({1: 0, 2: .6, 3: .4}, Random(10))
        return [router.next_station() for _ in range(100)]

    assert sequence() == sequence()
    assert set(sequence()) == {2, 3}
    with pytest.raises(ValueError, match="either"):
        MM1(1, 1, Random(1), next_station=2, router=StationRouter({2: 1}, Random(2)))


def test_feedback_trace():
    # IO -> CPU -> Printer -> CPU -> Disk -> CPU -> Disk -> Sink
    sim = Simulation(SimulationOptions(end_time=20), models={"source": Source, "mm1": MM1, "sink": Sink})
    sim.create_lp(0, "source", target=4, lam=1, rng=None, interarrival=lambda _: 1, max_jobs=1)
    def row(probabilities, draws):
        return StationRouter(probabilities, Mock(random=Mock(side_effect=draws)))

    common = dict(mu=1, rng=None, service=lambda _: 1)
    cpu = sim.create_lp(1, "mm1", router=row({2: .5, 3: .5}, [0, .5, .9]), **common)
    sim.create_lp(2, "mm1", next_station=1, **common)
    disk = sim.create_lp(3, "mm1", router=row({1: .6, 5: .4}, [.59, .6]), **common)
    sim.create_lp(4, "mm1", next_station=1, **common)
    sink = sim.create_lp(5, "sink")
    sim.run()
    assert [(r["arrival_time"], r["departure_time"], r["routed_to"]) for r in cpu.records] == [
        (2, 3, 2), (4, 5, 3), (6, 7, 3)]
    assert [r["routed_to"] for r in disk.records] == [1, 5]
    assert all(r["job_id"] == "0:1" and r["created_at"] == 1 for r in cpu.records)
    assert len(sink.records) == 1
    assert sink.records[0]["job_id"] == "0:1"
    assert sink.records[0]["response_time"] == 7

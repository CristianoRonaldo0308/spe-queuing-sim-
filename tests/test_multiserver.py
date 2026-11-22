"""Dev 3 deterministic verification and production Source/Job integration."""
import math
import random

import pytest

from bkitevsim.core import BkSysLogicalProcess, Simulation, SimulationOptions
from models import MMC, MMCK, MMNN, Job, MMInfinity, Source, Station


class TraceSource(BkSysLogicalProcess):
    def __init__(self, lp_id, arrivals):
        super().__init__(lp_id)
        self.arrivals = arrivals

    def initialize(self):
        for time, job in self.arrivals:
            self.schedule(time, "ARRIVAL", receiver_id=1, payload=job, priority=1)

    def handle_event(self, event):
        raise AssertionError("source should receive no events")


class RecordingSink(BkSysLogicalProcess):
    def __init__(self, lp_id):
        super().__init__(lp_id)
        self.records = []

    def initialize(self):
        pass

    def handle_event(self, event):
        self.records.append((self.now, event.payload))


class CheckedStation(Station):
    def handle_event(self, event):
        super().handle_event(event)
        stats = self.get_statistics()
        assert 0 <= self.busy_servers <= self.c
        assert 0 <= self.number_in_system <= self.K
        assert stats["arrivals"] == stats["blocked"] + stats["completed"] + self.number_in_system


@pytest.fixture(params=[(d, q) for d in ("sequential", "distributed_sequential") for q in ("heap", "ladder")])
def engine(request):
    return request.param


def run_trace(engine, arrivals, durations, c=2, K=4, end_time=10):
    dispatcher, queue = engine
    sim = Simulation(SimulationOptions(end_time=end_time, dispatcher=dispatcher, queue=queue),
                     models={"source": TraceSource, "station": CheckedStation, "sink": RecordingSink})
    sim.create_lp(0, "source", arrivals=arrivals)
    services = iter(durations)
    station = sim.create_lp(1, "station", c=c, K=K, mu=1, rng=sim.rng("service"),
                           service=lambda _: next(services), next_station=2)
    sink = sim.create_lp(2, "sink")
    sim.run()
    return station, sink


def test_fifo_capacity_and_hand_calculated_areas(engine):
    station, sink = run_trace(engine, [(0, "A"), (0, "B"), (1, "C"), (2, "D"), (2, "E")],
                              [3, 5, 2, 1])
    assert [(time, job.job_id) for time, job in sink.records] == [(3, "A"), (5, "B"), (5, "C"), (6, "D")]
    stats = station.get_statistics()
    for key, value in {"arrivals": 5, "blocked": 1, "completed": 4, "number_in_system": 0,
                       "L": 16 / 6, "Lq": 5 / 6, "W": 4, "Wq": 1.25,
                       "utilization": 11 / 12, "throughput": 4 / 6}.items():
        assert stats[key] == pytest.approx(value)
    station.finalize()
    assert station.get_statistics() == stats


def test_departure_before_arrival_at_capacity(engine):
    station, sink = run_trace(engine, [(0, "A"), (0, "B"), (2, "C")], [2, 2, 2], K=2)
    assert station.get_statistics()["blocked"] == 0
    assert [(time, job.job_id) for time, job in sink.records] == [(2, "A"), (2, "B"), (4, "C")]


def test_infinite_servers_immediate_service_and_payload_identity(engine):
    jobs = [Job(str(i), 0, {"id": i}) for i in range(10)]
    station, sink = run_trace(engine, [(0, job) for job in jobs], [2] * 10, c=math.inf, K=math.inf)
    assert all(record[1] is job for record, job in zip(sink.records, jobs, strict=True))
    stats = station.get_statistics()
    assert (stats["blocked"], stats["Lq"], stats["Wq"], stats["W"]) == (0, 0, 0, 2)
    assert stats["utilization"] is None
    assert stats["mean_busy_servers"] == 10


def test_loss_system_has_no_waiting_room(engine):
    station, sink = run_trace(engine, [(0, i) for i in range(5)], [2, 2], K=2)
    stats = station.get_statistics()
    assert stats["blocked"] == 3
    assert stats["Wq"] == stats["Lq"] == 0
    assert len(sink.records) == 2


def test_horizon_includes_unfinished_jobs(engine):
    station, sink = run_trace(engine, [(0, i) for i in range(3)], [5, 5], end_time=1)
    stats = station.get_statistics()
    assert not sink.records
    assert (stats["L"], stats["Lq"], stats["utilization"]) == (3, 1, 1)
    assert stats["number_in_system"] == 3
    assert stats["observation_time"] == 1
    assert stats["W"] is None and stats["Wq"] is None


@pytest.mark.parametrize(("c", "K"), [(0, 2), (True, 2), (2.5, 3), (2, True), (2, 1),
                                      (math.inf, 5), (-math.inf, math.inf), (math.nan, 3)])
def test_invalid_capacity(c, K):
    with pytest.raises(ValueError):
        Station(1, 1, random.Random(1), c=c, K=K)


@pytest.mark.parametrize("mu", [0, -1, math.nan, math.inf])
def test_invalid_service_rate(mu):
    with pytest.raises(ValueError):
        Station(1, mu, random.Random(1), c=2, K=4)


@pytest.mark.parametrize("duration", [-1, math.nan, math.inf])
def test_invalid_service_duration(duration):
    with pytest.raises(ValueError):
        run_trace(("sequential", "heap"), [(0, 1)], [duration])


def test_presets():
    rng = random.Random(1)
    for station, expected in [(Station.mm_infinite(1, 1, rng), (math.inf, math.inf)),
                              (Station.erlang_loss(1, 3, 1, rng), (3, 3)),
                              (Station.mmc(1, 3, 1, rng), (3, math.inf)),
                              (Station.mmck(1, 3, 5, 1, rng), (3, 5))]:
        assert (station.c, station.K) == expected


@pytest.mark.parametrize(("model", "parameters", "blocked", "completed", "wait"), [
    (MMInfinity, {}, 0, 5, 0), (MMNN, {"n": 2}, 3, 2, 0),
    (MMC, {"c": 2}, 0, 5, 0.8), (MMCK, {"c": 2, "K": 4}, 1, 4, 0.5),
])
def test_production_source_to_multiserver(engine, model, parameters, blocked, completed, wait):
    dispatcher, queue = engine
    sim = Simulation(SimulationOptions(end_time=10, dispatcher=dispatcher, queue=queue),
                     models={"source": Source, "station": model, "sink": RecordingSink})
    source = sim.create_lp(0, "source", lam=1, target=1, rng=sim.rng("arrival"),
                           max_jobs=5, interarrival=lambda _: 0, job_data=lambda i: {"sequence": i})
    station = sim.create_lp(1, "station", mu=1, rng=sim.rng("service"),
                            service=lambda _: 1, next_station=2, **parameters)
    sink = sim.create_lp(2, "sink")
    sim.run()
    stats = station.get_statistics()
    assert source.generated == stats["arrivals"] == 5
    assert (stats["blocked"], stats["completed"], stats["in_system"]) == (blocked, completed, 0)
    assert stats["Wq"] == pytest.approx(wait)
    assert stats["W"] == pytest.approx(wait + 1)
    assert [job.job_id for _, job in sink.records] == [f"0:{i}" for i in range(1, completed + 1)]
    assert all(job.created_at == 0 and job.data == {"sequence": i}
               for i, (_, job) in enumerate(sink.records, 1))

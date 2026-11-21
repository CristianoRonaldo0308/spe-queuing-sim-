"""FR-04 – Simulation/SimulationOptions (C9, C13–C15)."""
import csv
import os

import pytest

from bkitevsim.core import BkSysLogicalProcess, Simulation, SimulationOptions
from bkitevsim.dispatchers import DistributedEventDispatcher, SequentialEventDispatcher
from bkitevsim.queues import HeapEventQueue, LadderQueue


class Tick(BkSysLogicalProcess):
    def __init__(self, lp_id, n=3, **kw):
        super().__init__(lp_id)
        self.n, self.count = n, 0

    def initialize(self):
        for k in range(1, self.n + 1):
            self.schedule(float(k), "TICK")

    def handle_event(self, event):
        self.count += 1

    def get_statistics(self):
        return {"count": self.count}


def make(**opt):
    sim = Simulation(SimulationOptions(**opt), models={"tick": Tick})
    sim.create_lp(0, "tick", n=3)
    return sim


def test_defaults_are_backward_compatible():
    o = SimulationOptions()
    assert (o.end_time, o.dispatcher, o.bucket_width) == (100.0, "sequential", 1.0)
    assert (o.queue, o.strict, o.trace_file, o.seed) == ("ladder", True, None, 0)


@pytest.mark.parametrize("disp,cls", [("sequential", SequentialEventDispatcher),
                                      ("distributed_sequential", DistributedEventDispatcher)])
@pytest.mark.parametrize("queue,qcls", [("ladder", LadderQueue), ("heap", HeapEventQueue)])
def test_options_select_dispatcher_and_queue(disp, cls, queue, qcls):
    sim = make(dispatcher=disp, queue=queue)
    st = sim.run()
    assert type(sim.dispatcher) is cls and isinstance(sim.dispatcher.event_queue, qcls)
    assert st["events_processed"] == 3
    assert sim.get_statistics()["lp_statistics"][0] == {"count": 3}


def test_unknown_dispatcher():
    with pytest.raises(ValueError):
        make(dispatcher="parallel").run()


def test_unregistered_model_and_duplicate_id():
    sim = make()
    with pytest.raises(ValueError):
        sim.create_lp(1, "nope")
    with pytest.raises(ValueError):
        sim.create_lp(0, "tick")


def test_run_twice_rejected():
    sim = make()
    sim.run()
    with pytest.raises(RuntimeError):
        sim.run()


def test_empty_simulation():
    assert Simulation().run()["events_processed"] == 0


def test_trace_file_written(tmp_path):
    path = os.path.join(tmp_path, "t.csv")
    make(trace_file=path).run()
    rows = list(csv.reader(open(path, encoding="utf-8")))
    assert rows[0][:3] == ["seq", "time", "event_type"] and len(rows) == 4
    assert [float(r[1]) for r in rows[1:]] == [1.0, 2.0, 3.0]


def test_rng_streams_reproducible_and_independent():
    a = Simulation(SimulationOptions(seed=7))
    b = Simulation(SimulationOptions(seed=7))
    c = Simulation(SimulationOptions(seed=8))
    ra, rb = a.rng("arrival"), b.rng("arrival")
    xs = [ra.random() for _ in range(3)]
    assert xs == [rb.random() for _ in range(3)] and len(set(xs)) == 3
    assert a.rng("arrival").random() != a.rng("service").random()
    assert a.rng("arrival").random() != c.rng("arrival").random()

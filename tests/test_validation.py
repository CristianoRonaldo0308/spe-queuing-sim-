"""Verification/validation đầu-cuối của core: trace tính tay, M/M/1 so lý thuyết, tái lập (NFR-1, NFR-2)."""
import csv
import os
import statistics

import pytest

from examples.mm1_smoke import SERVER_ID, build
from examples.trace_dd1 import EXPECTED
from examples.trace_dd1 import run as run_dd1


@pytest.mark.parametrize("dispatcher", ["sequential", "distributed_sequential"])
def test_dd1_matches_hand_calculation(dispatcher):
    assert run_dd1(dispatcher=dispatcher) == EXPECTED


def test_dd1_trace_file(tmp_path):
    path = os.path.join(tmp_path, "dd1.csv")
    run_dd1(trace_file=path)
    rows = list(csv.reader(open(path, encoding="utf-8")))[1:]
    times = [float(r[1]) for r in rows]
    assert times == sorted(times)
    assert [float(r[1]) for r in rows if r[2] == "DEPARTURE"] == [2.5, 4.0, 5.5, 7.0, 8.5]


def server_stats(**kw):
    sim = build(**kw)
    st = sim.run()
    return st, sim.get_lp(SERVER_ID).get_statistics()


def test_same_seed_same_result_and_different_seed_differs():
    a = server_stats(end_time=2000, seed=3)[1]
    assert a == server_stats(end_time=2000, seed=3)[1]
    assert a != server_stats(end_time=2000, seed=4)[1]


@pytest.mark.parametrize("dispatcher", ["sequential", "distributed_sequential"])
@pytest.mark.parametrize("queue,bw", [("ladder", 1.0), ("ladder", 0.001), ("heap", 1.0)])
def test_all_dispatcher_queue_combinations_identical(dispatcher, queue, bw):
    """NFR-2 mở rộng: cùng seed -> giống hệt dù đổi dispatcher, queue hay bucket width."""
    ref = server_stats(end_time=3000, seed=11)[1]
    assert server_stats(end_time=3000, seed=11, dispatcher=dispatcher, queue=queue,
                        bucket_width=bw)[1] == ref


def test_regression_C1_long_run_clock_never_decreases(tmp_path):
    """Chạy qua mốc 1024*bucket_width nhiều lần – bản gốc cho W âm ở đây."""
    path = os.path.join(tmp_path, "t.csv")
    st, s = server_stats(lam=9, mu=10, end_time=3000, bucket_width=0.001, trace_file=path)
    times = [float(r[1]) for r in list(csv.reader(open(path, encoding="utf-8")))[1:]]
    assert all(b >= a for a, b in zip(times, times[1:], strict=False))
    assert s["W"] > 0


def test_mm1_light_load_close_to_theory():
    st, s = server_stats(lam=5, mu=10, end_time=20_000, seed=1)
    assert abs(s["W"] - 0.2) / 0.2 < 0.05
    assert abs(s["U"] - 0.5) < 0.02
    assert s["departures"] > 95_000 and st["wall_time"] < 30      # NFR-3


def test_mm1_heavy_load_replications_contain_theory():
    """rho=0.9: trung bình 5 replication nằm trong ±5% giá trị lý thuyết W=1.0."""
    ws = [server_stats(lam=9, mu=10, end_time=10_000, seed=s)[1]["W"] for s in range(5)]
    assert abs(statistics.mean(ws) - 1.0) < 0.05

"""Statistical regression checks with fixed seeds and an analytical oracle."""
import pytest

from examples.multiserver_validation import CASES, run_case, theory


@pytest.mark.parametrize(("c", "K"), CASES.values(), ids=CASES.keys())
def test_stationary_metrics(c, K):
    result = run_case(c, K, seed=42, duration=30_000)
    for name, expected in theory(3, 2, c, K).items():
        assert result[name] == pytest.approx(expected, rel=0.08, abs=0.025), name
    assert result["arrivals"] == result["blocked"] + result["completed"] + result["number_in_system"]
    assert result["L"] == pytest.approx(result["throughput"] * result["W"], rel=0.01, abs=0.01)


def test_identical_streams_across_dispatchers_and_queues():
    baseline = run_case(2, 5, duration=100)
    for dispatcher in ("sequential", "distributed_sequential"):
        for queue in ("heap", "ladder"):
            assert run_case(2, 5, duration=100, dispatcher=dispatcher, queue=queue) == baseline

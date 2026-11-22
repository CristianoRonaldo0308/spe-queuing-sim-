"""Statistical regression checks with fixed seeds and an analytical oracle."""
import json
import sys

import pytest

from examples.multiserver_validation import CASES, main, run_case, summarize_metric, theory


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


@pytest.mark.parametrize("values", [[None] * 5, [1.0, None, 2.0, 3.0, 4.0]])
def test_missing_replications_are_not_zero_or_silently_dropped(values):
    result = summarize_metric(values, 1)
    assert result["status"] == "insufficient_data"
    assert result["mean"] is result["ci95"] is result["absolute_error"] is None
    assert result["observed_replications"] == sum(x is not None for x in values)
    json.dumps(result, allow_nan=False)


def test_five_run_confidence_interval():
    result = summarize_metric([1, 2, 3, 4, 5], 3)
    assert result["mean"] == 3
    assert result["ci95"] == pytest.approx([3 - 2.776445105 / 2**0.5, 3 + 2.776445105 / 2**0.5])
    with pytest.raises(ValueError):
        summarize_metric([1, 2], 1)


def test_short_run_cli_exports_missing_metrics(tmp_path, monkeypatch, capsys):
    output = tmp_path / "short.json"
    monkeypatch.setattr(sys, "argv", ["validation", "--duration", "0.001", "--output", str(output)])
    main()
    report = json.loads(output.read_text(encoding="utf-8"))
    assert set(report["models"]) == set(CASES)
    for metrics in report["models"].values():
        assert metrics["W"]["mean"] is None
        assert metrics["Wq"]["ci95"] is None
        assert metrics["L"]["mean"] == 0
    assert "Insufficient data" in capsys.readouterr().out

"""Các ví dụ mẫu của giảng viên phải cho kết quả như bản gốc sau khi sửa core."""
import logging

from apps.distributed_sequential_app import run_bksys_distributed_demo
from apps.synchronous_sequential_app import run_sync_demo
from scenarios.coroutine_network_sim import create_bksys_network_sim


def test_sync_app(caplog):
    caplog.set_level(logging.WARNING)
    st = run_sync_demo()
    assert st["events_processed"] == 12


def test_distributed_app(caplog):
    caplog.set_level(logging.WARNING)
    st = run_bksys_distributed_demo()
    assert st["events_processed"] == 24


def test_coroutine_network_scenario(caplog):
    caplog.set_level(logging.WARNING)
    loop, sock, app = create_bksys_network_sim(end_time=1.0)
    st = loop.run()
    assert st["events_processed"] == 15
    assert sock.state.stats == {"received": 5, "delivered": 5, "dropped": 0, "pushed": 5}
    assert app.state.stats == {"processed": 5}

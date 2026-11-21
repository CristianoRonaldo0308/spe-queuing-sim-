"""Vòng lặp coroutine BkSysCoEventLoop (C16–C21) – nền cho phần async của Dev 4."""
import time

import pytest

from bkitevsim.core import TIMEOUT_ERROR, BkSysCoEventLoop, BkSysCoLogicalProcess, Event
from bkitevsim.core.errors import CausalityError


def run_loop(*lps, end=10.0):
    loop = BkSysCoEventLoop(end_time=end, bucket_width=0.1)
    for lp in lps:
        loop.register_lp(lp)
        lp.set_event_loop(loop)
    return loop, loop.run()


class Rx(BkSysCoLogicalProcess):
    """Gửi 1 PING cho chính mình tại t=1."""
    def __init__(self, lp_id, script):
        super().__init__(lp_id)
        self.script, self.got = script, []

    async def coroutine_run(self):
        self.send_event(Event(1.0, self.lp_id, self.lp_id, "PING", "p1"))
        await self.script(self)


def test_C17_wait_for_after_event_arrived_is_not_lost():
    async def script(lp):
        await lp.advance_time(2.0)               # PING tới lúc LP chưa chờ
        lp.got.append((await lp.wait_for("PING")).payload)
    lp = Rx(0, script)
    run_loop(lp)
    assert lp.got == ["p1"] and lp._pending_events == []


def test_C18_event_is_delivered_only_once():
    async def script(lp):
        lp.got.append((await lp.wait_for("PING")).payload)
        try:
            ev = await lp.wait_for_multiple(["PING"], timeout=3.0)
            lp.got.append(ev.payload)
        except TIMEOUT_ERROR:
            lp.got.append("timeout")
    lp = Rx(0, script)
    run_loop(lp)
    assert lp.got == ["p1", "timeout"]


def test_C16_timeout_is_virtual_time_not_wall_clock():
    class W(BkSysCoLogicalProcess):
        async def coroutine_run(self):
            t0 = time.perf_counter()
            try:
                await self.wait_for("NEVER", timeout=0.5)
                self.res = "event"
            except TIMEOUT_ERROR:
                self.res = "timeout"
            self.vt, self.wall = self._event_loop.current_time, time.perf_counter() - t0

    class Clock(BkSysCoLogicalProcess):
        async def coroutine_run(self):
            for _ in range(20):
                await self.advance_time(0.1)

    w = W(0)
    run_loop(w, Clock(1))
    assert w.res == "timeout" and w.vt == pytest.approx(0.5) and w.wall < 0.5


def test_wait_for_with_timeout_returns_event_when_it_arrives_first():
    async def script(lp):
        lp.got.append((await lp.wait_for("PING", timeout=5.0)).payload)
        lp.got.append(lp._event_loop.current_time)
    lp = Rx(0, script)
    run_loop(lp)
    assert lp.got == ["p1", 1.0]


def test_C20_scheduling_into_the_past_raises():
    class Bad(BkSysCoLogicalProcess):
        async def coroutine_run(self):
            await self.advance_time(2.0)
            self.send_event(Event(1.0, self.lp_id, self.lp_id, "X"))
    with pytest.raises(CausalityError):
        run_loop(Bad(0))


def test_C19_errors_in_handle_event_are_not_swallowed():
    class Boom(BkSysCoLogicalProcess):
        async def coroutine_run(self):
            self.send_event(Event(1.0, self.lp_id, self.lp_id, "X"))
            await self.advance_time(2.0)

        def handle_event(self, event):
            raise ZeroDivisionError("model bug")
    with pytest.raises(ZeroDivisionError):
        run_loop(Boom(0))

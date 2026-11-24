"""Exercise Station completion and client deadlines on the virtual event loop."""
from asyncio import CancelledError
from typing import Any

from bkitevsim.core import (
    TIMEOUT_ERROR,
    BkSysCoEventLoop,
    BkSysCoLogicalProcess,
    Event,
)
from models import Job, Station

REPLY = "REPLY"
Trace = list[tuple[float, str, str]]


class ReplyStation(Station, BkSysCoLogicalProcess):
    """Send a terminal event to the submitting client when Station decides a job."""

    def __init__(self, lp_id: int, **kwargs: Any) -> None:
        super().__init__(lp_id, **kwargs)
        self.submitters: dict[str, int] = {}

    async def coroutine_run(self) -> None:
        # Service is driven by handle_event(), including after this coroutine ends.
        pass

    def handle_event(self, event: Event) -> None:
        job = event.payload
        if not isinstance(job, Job):
            raise ValueError("ReplyStation requires a Job payload")
        if event.event_type == "ARRIVAL" and job.job_id in self.submitters:
            raise ValueError(f"duplicate active job ID {job.job_id!r}")
        blocked_before = self.blocked
        super().handle_event(event)
        if event.event_type == "ARRIVAL":
            if self.blocked > blocked_before:
                self.schedule(0, REPLY, event.sender_id, "blocked")
            else:
                self.submitters[job.job_id] = event.sender_id
        elif event.event_type == "DEPARTURE":
            self.schedule(0, REPLY, self.submitters.pop(job.job_id), "completed")


class Client(BkSysCoLogicalProcess):
    """One in-flight job per client, with a single Future for its terminal event."""

    def __init__(
        self, lp_id: int, key: str, trace: Trace, *, station_id: int,
        deadline: float, interrupt: tuple[float, str] | None = None,
    ) -> None:
        super().__init__(lp_id)
        self.key = key
        self.trace = trace
        self.station_id = station_id
        self.deadline = deadline
        self.interrupt = interrupt
        self.settled = False

    async def request(self) -> str:
        self.trace.append((self.now, self.key, "submitted"))
        self.schedule(0, "ARRIVAL", self.station_id, Job(self.key, self.now), priority=1)
        self.schedule(self.deadline, REPLY, payload="deadline", priority=-1)
        if self.interrupt is not None:
            delay, outcome = self.interrupt
            self.schedule(delay, REPLY, payload=outcome, priority=-1)

        # wait_for registers the Future with the virtual event loop before yielding.
        reply = await self.wait_for(REPLY)
        if reply.payload == "deadline":
            raise TIMEOUT_ERROR(self.key)
        if reply.payload == "cancel":
            raise CancelledError(self.key)
        if reply.payload == "link failure":
            raise ConnectionError(self.key)
        return reply.payload

    async def coroutine_run(self) -> None:
        try:
            outcome = await self.request()
        except TIMEOUT_ERROR:
            outcome = "timed out"
        except CancelledError:
            outcome = "cancelled"
        except ConnectionError:
            outcome = "communication error"
        self.trace.append((self.now, self.key, outcome))

    def handle_event(self, event: Event) -> None:
        if self.settled:
            self.trace.append((self.now, self.key, f"ignored {event.payload}"))
        else:
            self.settled = True


def run_demo() -> Trace:
    """Run deterministic success, deadline, cancellation, failure and blocking cases."""
    loop = BkSysCoEventLoop(end_time=6)
    trace: Trace = []
    delays = iter((5, 2, 3, 3))
    station = ReplyStation(0, mu=1, rng=None, c=4, K=4, service=lambda _: next(delays))
    cases = (
        ("A", 4, None),
        ("B", 3, None),
        ("C", 6, (1, "cancel")),
        ("D", 6, (1, "link failure")),
        ("E", 6, None),
    )
    clients = [Client(i, key, trace, station_id=station.lp_id, deadline=deadline, interrupt=interrupt)
               for i, (key, deadline, interrupt) in enumerate(cases, 1)]
    for lp in (station, *clients):
        loop.register_lp(lp)
        lp.set_event_loop(loop)
    loop.run()
    return trace


if __name__ == "__main__":
    for timestamp, request, status in run_demo():
        print(f"t={timestamp:g} {request}: {status}")

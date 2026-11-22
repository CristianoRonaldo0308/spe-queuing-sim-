"""Deterministic request and completion example for FR-10–12."""

from bkitevsim.core import (
    TIMEOUT_ERROR,
    BkSysCoEventLoop,
    BkSysCoLogicalProcess,
    Event,
)


class Client(BkSysCoLogicalProcess):
    def __init__(self, lp_id: int, loop: BkSysCoEventLoop):
        super().__init__(lp_id)
        self.loop = loop
        self.pending = {}
        self.trace = []

    async def coroutine_run(self) -> None:
        """Submit both requests and collect their final outcomes."""
        self.pending = {key: self.loop.create_future() for key in ("A", "B")}
        futures = self.pending.copy()
        for key, deadline in (("A", 4.0), ("B", 3.0)):
            self.trace.append((0.0, key, "submitted", None))
            self.schedule(0.0, "REQUEST", receiver_id=1, payload=key)
            self.schedule(deadline, "DEADLINE", payload=key, priority=-1)

        # Wait through t=5 so the demo shows how the late reply is handled.
        await self.wait_until(6.0)
        for key, future in futures.items():
            try:
                result = await future
                self.trace.append((self.loop.current_time, key, "result", result))
            except TIMEOUT_ERROR:
                self.trace.append((self.loop.current_time, key, "timeout observed", None))

    def handle_event(self, event: Event) -> None:
        """Complete a request once, by response or by virtual deadline."""
        request_id = event.payload["request_id"] if event.event_type == "DONE" else event.payload
        future = self.pending.pop(request_id, None)
        if future is None:
            self.trace.append((self.now, request_id, f"ignored {event.event_type}", None))
            return
        if event.event_type == "DONE":
            result = event.payload["result"]
            future.set_result(result)
            self.trace.append((self.now, request_id, "completed", result))
        else:
            future.set_exception(TIMEOUT_ERROR(f"{request_id} exceeded its virtual deadline"))
            self.trace.append((self.now, request_id, "timed out", None))


class Worker(BkSysCoLogicalProcess):
    async def coroutine_run(self) -> None:
        """Keep the LP alive while scheduled requests are served."""
        await self.wait_until(6.0)

    def handle_event(self, event: Event) -> None:
        """Schedule replies independently of the client's wait."""
        key = event.payload
        delay, result = (5.0, 10) if key == "A" else (2.0, 42)
        payload = {"request_id": key, "result": result}
        self.schedule(delay, "DONE", receiver_id=event.sender_id, payload=payload)
        if key == "B":
            self.schedule(2.5, "DONE", receiver_id=event.sender_id, payload=payload)


def run_demo() -> list[tuple[float, str, str, int | None]]:
    """Run the example and return a trace in virtual time."""
    loop = BkSysCoEventLoop(end_time=6.0)
    client = Client(0, loop)
    for lp in (client, Worker(1)):
        loop.register_lp(lp)
        lp.set_event_loop(loop)
    loop.run()
    return client.trace


if __name__ == "__main__":
    for timestamp, request, status, result in run_demo():
        suffix = "" if result is None else f" ({result})"
        print(f"t={timestamp:g} {request}: {status}{suffix}")

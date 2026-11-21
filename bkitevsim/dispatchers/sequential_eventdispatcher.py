# Copyright (C) 2026 pdnguyen of HCMC University of Technology VNU-HCM
#
# BkitTEvSim release
# Source Code License Grant: The authors hereby grant to Licensee
# personal permission to use and modify the Licensed Source Code
# for the sole purpose of studying while attending the course CO3007.
#
# Sequential Event Dispatcher
#
# [SPE-Dev1] Modified for the course project – see docs/CORE_CHANGES.md (C5–C11).
#
"""
Sequential Event Dispatcher.

A single-threaded event dispatcher that processes events in strict timestamp order
using a centralized priority queue. Ideal for debugging and small simulations.

Both dispatchers share one event loop (``run``); they differ only in how the next
event is selected (``_peek_next``/``_pop_next``). With the global tie-break
(timestamp, priority, scheduling order) they therefore process events in exactly
the same order (NFR-2).
"""
from __future__ import annotations
from typing import Callable, Dict, List, Optional
import itertools
import math
import time
import logging

from bkitevsim.core.event import Event
from bkitevsim.core.errors import CausalityError, UnknownReceiverError
from bkitevsim.core.logical_process import BkSysLogicalProcess
from bkitevsim.queues import LadderQueue, make_event_queue

logger = logging.getLogger(__name__)


class SequentialEventDispatcher:
    """
    Sequential (single-threaded) event dispatcher.

    Processes events in strict timestamp order using a central priority queue.
    No parallelism - simple and deterministic execution.

    Attributes:
        lps: Dictionary mapping LP ID to LogicalProcess instance.
        event_queue: Central priority queue for all events (LadderQueue by default).
        current_time: Global simulation time (virtual time only, FR-05).
        end_time: Simulation end time.
        strict: If True (default), events addressed to unknown LPs raise
            UnknownReceiverError. If False, they are logged and counted in
            stats["events_dropped"] (the original behaviour). Scheduling into the
            past always raises CausalityError.
        tracer: Optional callable(event) invoked for every processed event (FR-18).
        stats: Performance statistics dictionary.
    """

    def __init__(
        self,
        end_time: float = float('inf'),
        bucket_width: float = 1.0,
        queue: str = "ladder",
        strict: bool = True,
        tracer: Optional[Callable[[Event], None]] = None,
    ):
        """Initialize the SequentialEventDispatcher.

        Args:
            end_time: Simulation end time. Defaults to infinity.
            bucket_width: Bucket width for LadderQueue. Defaults to 1.0.
            queue: "ladder" (default) or "heap".
            strict: See class docstring. Defaults to True.
            tracer: Optional callable(event) called before each event is handled.
        """
        self.lps: Dict[int, BkSysLogicalProcess] = {}
        self.end_time = end_time
        self.current_time = 0.0
        self.bucket_width = bucket_width
        self.queue_kind = queue
        self.strict = strict
        self.tracer = tracer
        self.stats = {
            "events_processed": 0,
            "events_dropped": 0,
            "final_time": 0.0,
            "start_time": 0.0,
            "end_time": 0.0,
            "wall_time": 0.0
        }

        self.event_queue = make_event_queue(queue, bucket_width)

        # LP to queue mapping (for multi-queue variants)
        self._lp_queues: Dict[int, LadderQueue] = {}
        self._seq = itertools.count()
        self._has_run = False

    # ------------------------------------------------------------------ registry
    def register_lp(self, lp: BkSysLogicalProcess) -> None:
        """Register a Logical Process with the dispatcher.

        Raises:
            ValueError: If an LP with the same ID is already registered.
        """
        if lp.lp_id in self.lps:
            raise ValueError(f"LP with ID {lp.lp_id} already registered")
        self.lps[lp.lp_id] = lp
        # Set the dispatcher's schedule_event as the LP's send_event method
        lp.send_event = self.schedule_event
        logger.debug(f"Registered LP {lp.lp_id}")

    # ---------------------------------------------------------------- scheduling
    def _admit(self, event: Event) -> bool:
        """Validate an event before it enters a queue. Returns False if it is dropped."""
        if event.timestamp < self.current_time:  # always an error (FR-13, C5)
            raise CausalityError(
                f"Event {event} scheduled at t={event.timestamp} but the simulation "
                f"clock is already at t={self.current_time}")
        if event.receiver_id not in self.lps:
            msg = f"No LP found for receiver_id={event.receiver_id}"
            if self.strict:
                raise UnknownReceiverError(msg)
            logger.warning(msg + ", dropping event")
            self.stats["events_dropped"] += 1
            return False
        # global scheduling order -> deterministic tie-break across queues
        event._bk_seq = next(self._seq)
        return True

    def schedule_event(self, event: Event) -> None:
        """Schedule an event for processing."""
        if self._admit(event):
            self.event_queue.push(event)
            logger.debug(f"Scheduled: {event}")

    def schedule_initial_events(self) -> None:
        """Allow all LPs to schedule their initial events by calling their initialize() method."""
        for lp in self.lps.values():
            lp.initialize()

    # ------------------------------------------------- next-event selection hooks
    def _peek_next(self) -> Optional[Event]:
        return self.event_queue.peek()

    def _pop_next(self) -> Event:
        return self.event_queue.pop()

    # ------------------------------------------------------------------ main loop
    def run(self) -> Dict:
        """
        Run the simulation until end_time or no more events.

        Returns:
            Dictionary with simulation statistics including events_processed,
            events_dropped, final_time and wall_time.
        """
        if self._has_run:
            raise RuntimeError("A dispatcher can run only once; create a new one "
                               "(new Simulation) for each replication")
        self._has_run = True
        logger.info(f"Starting {type(self).__name__} until t={self.end_time}")
        self.stats["start_time"] = time.perf_counter()

        self.schedule_initial_events()

        while True:
            event = self._peek_next()
            if event is None:
                break
            # Check simulation end condition before removing the event (C7)
            if event.timestamp > self.end_time:
                self.current_time = self.end_time
                break
            self._pop_next()

            # Queue invariant: time never goes backwards (FR-05, FR-13)
            if event.timestamp < self.current_time:
                raise CausalityError(
                    f"Event queue returned t={event.timestamp} after t={self.current_time}")
            self.current_time = event.timestamp

            receiver = self.lps.get(event.receiver_id)
            if receiver is None:  # defensive: _admit already filtered these
                self.stats["events_dropped"] += 1
                continue

            receiver.set_local_virt_time(event.timestamp)
            if self.tracer is not None:
                self.tracer(event)

            try:
                receiver.handle_event(event)
                self.stats["events_processed"] += 1
            except Exception as e:
                logger.error(f"Error processing event {event}: {e}")
                raise

        self._finalize_lps()

        self.stats["final_time"] = self.current_time
        self.stats["end_time"] = time.perf_counter()
        self.stats["wall_time"] = self.stats["end_time"] - self.stats["start_time"]

        logger.info(f"Simulation completed. Events processed: {self.stats['events_processed']}, "
                    f"Wall time: {self.stats['wall_time']:.4f}s, Final time: {self.current_time:.4f}")

        return self.stats

    def _finalize_lps(self) -> None:
        """Bring every LP's clock to the final simulation time, then finalize (C8)."""
        for lp in self.lps.values():
            if math.isfinite(self.current_time) and lp.local_virt_time < self.current_time:
                lp.set_local_virt_time(self.current_time)
            lp.finalize()

    def get_lp(self, lp_id: int) -> Optional[BkSysLogicalProcess]:
        """Get LP by ID."""
        return self.lps.get(lp_id)

    def get_all_lps(self) -> List[BkSysLogicalProcess]:
        """Get all registered LPs."""
        return list(self.lps.values())

    def __repr__(self) -> str:
        return (f"{type(self).__name__}(lps={len(self.lps)}, "
                f"queue_size={len(self.event_queue)}, time={self.current_time:.4f})")


class DistributedEventDispatcher(SequentialEventDispatcher):
    """
    Sequential dispatcher with per-LP queues (partitioned).

    Each LP has its own local event queue. The dispatcher selects the LP
    with the minimum next event (timestamp, priority, scheduling order). This
    mimics the structure of parallel dispatchers but runs sequentially.

    Attributes:
        _lp_queues: Dictionary mapping LP IDs to their local queue instances.
        _lp_next_event: Dictionary mapping LP IDs to their next pending event.
    """

    def __init__(self, end_time: float = float('inf'), bucket_width: float = 1.0,
                 queue: str = "ladder", strict: bool = True,
                 tracer: Optional[Callable[[Event], None]] = None):
        super().__init__(end_time, bucket_width, queue, strict, tracer)
        self._lp_queues: Dict[int, LadderQueue] = {}
        self._lp_next_event: Dict[int, Optional[Event]] = {}

    def register_lp(self, lp: BkSysLogicalProcess) -> None:
        """Register a Logical Process with the dispatcher."""
        super().register_lp(lp)
        self._lp_queues[lp.lp_id] = make_event_queue(self.queue_kind, self.bucket_width)
        self._lp_next_event[lp.lp_id] = None

    def schedule_event(self, event: Event) -> None:
        """Schedule event in the receiver's local queue."""
        if self._admit(event):
            self._lp_queues[event.receiver_id].push(event)
            self._update_next_event(event.receiver_id)

    def _update_next_event(self, lp_id: int) -> None:
        """Update the cached next event for an LP."""
        queue = self._lp_queues.get(lp_id)
        self._lp_next_event[lp_id] = queue.peek() if queue else None

    @staticmethod
    def _key(event: Event):
        return (event.timestamp, event.priority, event._bk_seq)

    def _find_min_event(self) -> Optional[Event]:
        """Find the pending event with the minimum (timestamp, priority, scheduling order) (C10)."""
        best = None
        for event in self._lp_next_event.values():
            if event is not None and (best is None or self._key(event) < self._key(best)):
                best = event
        return best

    def _peek_next(self) -> Optional[Event]:
        return self._find_min_event()

    def _pop_next(self) -> Event:
        event = self._find_min_event()
        self._lp_queues[event.receiver_id].pop()
        self._update_next_event(event.receiver_id)
        logger.debug(f"SYNC: LP {event.receiver_id} LVT -> {event.timestamp:.3f}")
        return event

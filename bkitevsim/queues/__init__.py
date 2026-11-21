# Copyright (C) 2026 pdnguyen of HCMC University of Technology VNU-HCM
#
# BkitTEvSim release
# Source Code License Grant: The authors hereby grant to Licensee
# personal permission to use and modify the Licensed Source Code
# for the sole purpose of studying while attending the course CO3007.
#
# Queue module for BkitTEvSim Simulation Framework
#

"""Priority queue implementations for PDES."""
from .ladder_queue import LadderQueue
from .priority_queue import PriorityQueue
from .heap_queue import HeapEventQueue  # [SPE-Dev1]

__all__ = ["LadderQueue", "PriorityQueue", "HeapEventQueue"]


def make_event_queue(kind: str = "ladder", bucket_width: float = 1.0):
    """[SPE-Dev1] Factory: kind = "ladder" (default) or "heap"."""
    kind = kind.lower()
    if kind == "ladder":
        return LadderQueue(bucket_width=bucket_width)
    if kind == "heap":
        return HeapEventQueue(bucket_width=bucket_width)
    raise ValueError(f"Unknown queue kind: {kind!r} (use 'ladder' or 'heap')")
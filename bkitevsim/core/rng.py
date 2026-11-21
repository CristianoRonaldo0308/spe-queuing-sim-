# [SPE-Dev1] Added for the course project – reproducible random streams (NFR-2, A5).
"""
Named random-number streams.

``make_rng(seed, "arrival")`` and ``make_rng(seed, "service")`` are independent,
deterministic streams derived from (seed, name). They do not depend on call order
or on PYTHONHASHSEED, so the same configuration + seed always gives the same run,
and one stream can be kept fixed while another factor changes (common random numbers).

Never use the global ``random`` module inside models.
"""
from __future__ import annotations

import random


def make_rng(seed: int, name: str) -> random.Random:
    return random.Random(f"{seed}:{name}")

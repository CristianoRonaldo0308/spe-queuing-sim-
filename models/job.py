"""Job records shared by queueing logical processes."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class Job:
    """A request created by a :class:`Source`.

    ``job_id`` includes the source LP id, so independent sources cannot
    accidentally generate colliding identifiers. ``created_at`` is virtual
    time and is retained when the job moves between LPs.
    """

    job_id: str
    created_at: float
    data: Any = field(default=None, compare=False)

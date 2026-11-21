# [SPE-Dev1] Added for the course project – see docs/CORE_CHANGES.md.
"""Exceptions raised by the simulation core."""


class CausalityError(RuntimeError):
    """An event would be processed (or was scheduled) before the current simulation time (FR-13)."""


class UnknownReceiverError(KeyError):
    """An event was addressed to an LP that is not registered with the dispatcher."""

"""Service ownership for serialized CD7 operations within one application."""

import asyncio
from dataclasses import dataclass, field

from .profile import Cd7Profile


@dataclass
class Cd7Session:
    """Caller-owned services/channel and one application-level operation lock.

    All collaborating local workflows must share this session. It cannot lock
    another process or the ZEN GUI; the gateway has no proven atomic idle-and-
    move transaction. Create/use the session on a single event loop.
    """

    profile: Cd7Profile
    experiment: object
    stage: object
    focus: object
    objective: object
    optovar: object
    carrier: object
    live_scan: object
    definite_focus: object | None = None
    lock: asyncio.Lock = field(default_factory=asyncio.Lock, init=False, repr=False)

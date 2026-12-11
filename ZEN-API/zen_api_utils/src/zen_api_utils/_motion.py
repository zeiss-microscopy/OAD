"""Shared verification, without automatic replay of uncertain hardware moves."""

import asyncio
from collections.abc import Awaitable, Callable

from grpclib.exceptions import GRPCError

from .validation import finite


async def verified_move(
    move: Callable[[], Awaitable[object]],
    distance: Callable[[], Awaitable[float]],
    *,
    tolerance_m: float,
    settle_s: float = 0,
    recoverable: Callable[[GRPCError], bool] | None = None,
) -> None:
    """Check arrival after success or a caller-recognized not-reached error.

    Unknown failures propagate and are never accepted based on proximity.
    No movement is retried. A timeout never establishes hardware state.
    """
    finite(tolerance_m, "tolerance_m", minimum=0)
    finite(settle_s, "settle_s", minimum=0)
    original = None
    try:
        await move()
    except GRPCError as error:
        if recoverable is None or not recoverable(error):
            raise
        original = error
    if settle_s:
        await asyncio.sleep(settle_s)
    measured = finite(await distance(), "readback distance_m", minimum=0)
    if measured > tolerance_m:
        if original is not None:
            raise original
        raise RuntimeError(
            f"Movement readback is {measured} m from target; tolerance {tolerance_m} m"
        )

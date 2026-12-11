"""General DefiniteFocus operations; requires DF hardware, not CD7 specifically.

The search start, permissible surface window and retry classification are
explicit. No blind retraction or instrument-specific positive-Z assumption.
"""

# Adapted from SmartMic, Copyright (c) 2026 ETH Zurich (ScopeM), MIT License.
# Based on ZEISS examples, Copyright(c) 2025 Carl Zeiss AG, Germany.
# Permission is granted to use, modify and distribute this code,
# as long as this copyright notice remains part of the code.
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from grpclib.exceptions import GRPCError

from .compatibility import api_capabilities
from .focus import get_current_z_position, move_focus_to_new_z_position
from .validation import AxisRange, boolean, finite, integer


@dataclass(frozen=True)
class FocusResult:
    """A focus position in meters and the number of search attempts."""

    z_m: float
    attempts: int

    def __post_init__(self) -> None:
        finite(self.z_m, "focus z_m")
        integer(self.attempts, "attempts", minimum=1)


class FocusSearchFailed(RuntimeError):
    """A classified search failed; original RPC errors remain the cause."""

    def __init__(self, method: str, attempts: int):
        self.method, self.attempts = method, attempts
        super().__init__(f"{method} failed after {attempts} attempt(s)")


class DefiniteFocusFault(RuntimeError):
    """Too many consecutive focus failures or an implausible focus result."""


class CarrierChanged(DefiniteFocusFault):
    """The caller-supplied carrier/container/objective identity changed."""


async def _search(operation, *, method: str, max_attempts: int, retryable=None):
    integer(max_attempts, "max_attempts", minimum=1)
    for attempt in range(1, max_attempts + 1):
        try:
            return await operation(), attempt
        except GRPCError as error:
            # Authentication, connectivity, timeouts and unknown physical
            # states are never generic search failures or automatic retries.
            if retryable is None or not retryable(error):
                raise
            if attempt == max_attempts:
                raise FocusSearchFailed(method, attempt) from error


async def store_focus(service) -> None:
    """Explicitly store the current DF offset; no search is performed."""
    with api_capabilities("DefiniteFocus store", service, methods=("store_focus",)):
        from zen_api.lm.acquisition.v1 import DefiniteFocusServiceStoreFocusRequest

        await service.store_focus(DefiniteFocusServiceStoreFocusRequest())


async def find_surface(
    service,
    focus_service,
    *,
    start_z_m: float | None = None,
    bounds: AxisRange | None = None,
    max_attempts: int = 1,
    retryable=None,
    store: bool = False,
) -> FocusResult:
    """Find a surface, verify Z in a configured window, optionally store it.

    All generated DF and Z-drive positions use meters. Store occurs only once,
    after success and result validation. Retry only a caller-classified search
    failure; no nudges or full-range fallback are introduced.
    """
    integer(max_attempts, "max_attempts", minimum=1)
    if start_z_m is not None:
        finite(start_z_m, "start_z_m")
        if bounds is not None:
            bounds.require(start_z_m, "start_z_m")
    boolean(store, "store")
    methods = ("find_surface", "store_focus") if store else ("find_surface",)
    with api_capabilities("DefiniteFocus surface search", service, methods=methods):
        from zen_api.lm.acquisition.v1 import DefiniteFocusServiceFindSurfaceRequest

        if start_z_m is not None:
            await move_focus_to_new_z_position(focus_service, start_z_m, limits=bounds)
        response, attempts = await _search(
            lambda: service.find_surface(DefiniteFocusServiceFindSurfaceRequest()),
            method="FindSurface",
            max_attempts=max_attempts,
            retryable=retryable,
        )
        reported = finite(response.zposition, "DF reported z_m")
        actual = await get_current_z_position(focus_service)
        if bounds is not None:
            bounds.require(reported, "DF reported z_m")
            bounds.require(actual, "DF actual z_m")
    if store:
        await store_focus(service)
    return FocusResult(actual, attempts)


async def recall_focus(
    service,
    focus_service,
    *,
    bounds: AxisRange | None = None,
    max_attempts: int = 1,
    retryable=None,
) -> FocusResult:
    """Recall a previously stored DF offset; verify the returned surface window."""
    with api_capabilities("DefiniteFocus recall", service, methods=("recall_focus",)):
        from zen_api.lm.acquisition.v1 import DefiniteFocusServiceRecallFocusRequest

        response, attempts = await _search(
            lambda: service.recall_focus(DefiniteFocusServiceRecallFocusRequest()),
            method="RecallFocus",
            max_attempts=max_attempts,
            retryable=retryable,
        )
        reported = finite(response.zposition, "DF reported z_m")
        actual = await get_current_z_position(focus_service)
        if bounds is not None:
            bounds.require(reported, "DF reported z_m")
            bounds.require(actual, "DF actual z_m")
    return FocusResult(actual, attempts)


class DefiniteFocusTracker:
    """Async tracking with caller-supplied bounded search and identity providers.

    The state provider should identify carrier, container AND objective. It must
    not return a changing live-position snapshot. A reset clears seed/identity
    while retaining consecutive failures, matching SmartMic's reset contract.
    """

    def __init__(
        self,
        search: Callable[[float | None], Awaitable[FocusResult]],
        *,
        start_for: Callable[[float | None], float | None],
        result_bounds: AxisRange,
        surface_z_m: float | None = None,
        max_consecutive_failures: int = 5,
        state_provider: Callable[[], Awaitable[object]] | None = None,
    ):
        integer(max_consecutive_failures, "max_consecutive_failures", minimum=1)
        if surface_z_m is not None:
            result_bounds.require(surface_z_m, "surface_z_m")
        self.search, self.start_for, self.result_bounds = (
            search,
            start_for,
            result_bounds,
        )
        self.last_surface_z_m = surface_z_m
        self.max_consecutive_failures = max_consecutive_failures
        self.state_provider = state_provider
        self.consecutive_failures = 0
        self.last_message = ""
        self._state = None
        self._has_state = False

    def reset(self) -> None:
        """Invalidate seed and identity; keep the failure count."""
        self.last_surface_z_m = None
        self._state = None
        self._has_state = False

    async def find_surface(self) -> FocusResult | None:
        """Return one plausible result, or None for a classified search failure."""
        if self.state_provider is not None:
            state = await self.state_provider()
            if self._has_state and state != self._state:
                raise CarrierChanged(
                    "Carrier/container/objective identity changed; reset focus state"
                )
            self._state, self._has_state = state, True
        start = self.start_for(self.last_surface_z_m)
        if start is not None:
            self.result_bounds.require(start, "tracker start_z_m")
        try:
            result = await self.search(start)
        except FocusSearchFailed as error:
            self.consecutive_failures += 1
            self.last_message = str(error)
            if self.consecutive_failures >= self.max_consecutive_failures:
                raise DefiniteFocusFault(self.last_message) from error
            return None
        try:
            self.result_bounds.require(result.z_m, "tracker result z_m")
        except ValueError as error:
            raise DefiniteFocusFault(
                "Implausible surface outside configured window"
            ) from error
        self.last_surface_z_m = result.z_m
        self.consecutive_failures = 0
        self.last_message = ""
        return result

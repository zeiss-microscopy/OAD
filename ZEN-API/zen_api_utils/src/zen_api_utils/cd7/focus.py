"""CD7 focus tracking with an explicit calibrated seed and surface window."""

from ..definite_focus import DefiniteFocusFault, DefiniteFocusTracker, find_surface
from ..objective import get_current_objective_and_optovar
from .sample_carrier import (
    CarrierBottom,
    get_current_container,
    get_sample_carrier_info,
)
from .motion import _require_idle
from .session import Cd7Session


class Cd7FocusTracker(DefiniteFocusTracker):
    """Serialize the entire state-check/search with guarded CD7 motion.

    A None container remains unknown, not proof of container identity. All
    application-controlled tray/slide/optics changes must invalidate this
    tracker. Re-seed after changes; no blind/full-range fallback is allowed.
    """

    def __init__(
        self,
        session: Cd7Session,
        *,
        surface_z_m: float,
        max_consecutive_failures: int = 5,
    ):
        if session.definite_focus is None:
            raise ValueError("CD7 focusing requires a DefiniteFocus service")
        session.profile.focus_start(surface_z_m)
        self.session = session

        async def state():
            bottom = CarrierBottom.from_info(
                await get_sample_carrier_info(
                    session.carrier, units=session.profile.carrier_units
                )
            )
            container = await get_current_container(session.carrier)
            optics = await get_current_objective_and_optovar(
                session.objective, session.optovar
            )
            return bottom, container, optics

        async def search(start):
            result = await find_surface(
                session.definite_focus,
                session.focus,
                start_z_m=start,
                bounds=session.profile.surface_window,
            )
            if (
                abs(result.z_m - self.last_surface_z_m)
                > session.profile.max_surface_change_m
            ):
                raise DefiniteFocusFault(
                    "CD7 focus result jumps beyond calibrated surface-change tolerance"
                )
            return result

        super().__init__(
            search,
            start_for=session.profile.focus_start,
            result_bounds=session.profile.surface_window,
            surface_z_m=surface_z_m,
            state_provider=state,
            max_consecutive_failures=max_consecutive_failures,
        )

    def seed_surface(self, z_m: float) -> None:
        """Set a newly calibrated surface after invalidation; retain failures."""
        self.session.profile.focus_start(z_m)
        self.reset()
        self.last_surface_z_m = z_m

    async def find_surface(self):
        async with self.session.lock:
            await _require_idle(self.session)
            return await super().find_surface()

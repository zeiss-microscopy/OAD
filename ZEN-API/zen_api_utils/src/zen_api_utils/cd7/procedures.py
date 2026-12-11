"""CD7 only — guarded LiveScan tray workflows, with explicit postconditions."""

from dataclasses import dataclass

from ..changers import set_optics_verified
from ..focus import get_current_z_position
from ..objective import (
    get_current_objective_and_optovar,
    is_immersion_objective,
    require_objective,
)
from ..preflight import PreflightFailed, preflight
from .sample_carrier import CarrierBottom, CarrierInfo, get_sample_carrier_info
from ..compatibility import api_capabilities
from . import live_scan
from .diagnostics import check_carrier_for_df, wait_for_df_bottom
from .motion import _require_idle, immersion_objective_active
from .session import Cd7Session


@dataclass(frozen=True)
class TrayResult:
    """Notifications and verified post-load state; None means not queried."""

    operation: str
    notifications: tuple[str, ...]
    carrier: CarrierInfo | None = None
    optics: tuple[int, int] | None = None
    z_m: float | None = None
    bottom: CarrierBottom | None = None


class Cd7WorkflowError(RuntimeError):
    """A tray RPC was attempted; hardware may have moved. Inspect phase/cause."""

    def __init__(self, operation: str, phase: str, notifications=()):
        self.operation, self.phase = operation, phase
        self.notifications = tuple(notifications)
        super().__init__(
            f"CD7 {operation} failed during {phase}; tray state must be checked"
        )


async def eject_tray(session: Cd7Session, *, focus_tracker=None) -> TrayResult:
    """CD7 only: refuse busy, invalidate focus, confirm dry optics, then eject.

    ZEN performs the tray-related Z retraction. This workflow never makes an
    independent Z=0 move and never automatically repeats a failed eject.
    """
    async with session.lock:
        await _require_idle(session)
        if focus_tracker is not None:
            focus_tracker.reset()
        if await immersion_objective_active(session):
            with api_capabilities(
                "CD7 dry-objective validation",
                session.objective,
                methods=("get_objectives",),
            ):
                from zen_api.lm.hardware.v2 import (
                    ObjectiveChangerServiceGetObjectivesRequest,
                )

                inventory = await session.objective.get_objectives(
                    ObjectiveChangerServiceGetObjectivesRequest()
                )
            dry = require_objective(inventory, session.profile.dry_objective_slot)
            if is_immersion_objective(dry):
                raise PreflightFailed(
                    "Configured dry eject objective is not reported as AIR"
                )
            _, optovar = await get_current_objective_and_optovar(
                session.objective, session.optovar
            )
            await set_optics_verified(
                session.objective,
                session.optovar,
                session.profile.dry_objective_slot,
                optovar,
                timeout_s=session.profile.optics_timeout_s,
                settle_s=session.profile.optics_settle_s,
                poll_s=session.profile.poll_s,
            )
        try:
            notifications = await live_scan.eject_tray(
                session.live_scan, timeout_s=session.profile.eject_timeout_s
            )
        except Exception as error:
            raise Cd7WorkflowError("eject", "tray RPC (completion unknown)") from error
        return TrayResult("eject", tuple(notifications))


async def load_tray_and_prescan(
    session: Cd7Session,
    *,
    focus_tracker=None,
    require_df_bottom: bool = True,
    expected_carrier: str | None = None,
    expected_material: str | None = None,
) -> TrayResult:
    """CD7 only: serialized load, optional DF readiness and post-load readbacks.

    Does not restore previous optics. Notifications remain available on a
    post-load failure. An accepted RPC alone is not carrier/focus readiness.
    """
    from ..validation import boolean

    boolean(require_df_bottom, "require_df_bottom")
    async with session.lock:
        await _require_idle(session)
        if focus_tracker is not None:
            focus_tracker.reset()
        notifications = []
        phase = "tray RPC (completion unknown)"
        try:
            notifications = await live_scan.load_tray_and_prescan(
                session.live_scan, timeout_s=session.profile.load_timeout_s
            )
            phase = "post-load checks (tray RPC accepted)"
            bottom = (
                await wait_for_df_bottom(
                    session.carrier,
                    units=session.profile.carrier_units,
                    timeout_s=session.profile.bottom_timeout_s,
                    poll_s=session.profile.poll_s,
                    expected_material=expected_material,
                )
                if require_df_bottom
                else None
            )
            carrier = await get_sample_carrier_info(
                session.carrier, units=session.profile.carrier_units
            )
            if expected_carrier is not None and carrier.name != expected_carrier:
                raise PreflightFailed("Loaded carrier differs from expected carrier")
            if (
                expected_material is not None
                and carrier.material.casefold() != expected_material.casefold()
            ):
                raise PreflightFailed(
                    "Loaded carrier material differs from expected material"
                )
            if bottom is not None:
                from .diagnostics import _same_bottom

                if not _same_bottom(bottom, CarrierBottom.from_info(carrier), 0.5e-6):
                    raise PreflightFailed(
                        "Carrier bottom changed during post-load readback"
                    )
            optics = await get_current_objective_and_optovar(
                session.objective, session.optovar
            )
            z_m = await get_current_z_position(session.focus)
        except Exception as error:
            raise Cd7WorkflowError("load", phase, notifications) from error
        return TrayResult("load", tuple(notifications), carrier, optics, z_m, bottom)


async def check_immersion_guard(session: Cd7Session) -> bool:
    """Compare the instrument's explicit overrides with current inventory."""
    from ..objective import get_immersion_objective_positions

    return set(await get_immersion_objective_positions(session.objective)) == set(
        session.profile.immersion_slots
    )


async def preflight_cd7(
    session: Cd7Session,
    *,
    expected_carrier: str,
    expected_material: str | None = None,
    thickness_range_m: tuple[float, float] | None = None,
) -> CarrierBottom:
    """CD7 read-only required checks. Stage settings remain an explicit apply step."""
    async with session.lock:
        await preflight(session.experiment)
        # GetInfo is a live CD7 carrier query, independent of experiment XML.
        carrier = await get_sample_carrier_info(
            session.carrier, units=session.profile.carrier_units
        )
        if carrier.name != expected_carrier:
            raise PreflightFailed(
                f"Expected CD7 carrier {expected_carrier!r}, found {carrier.name!r}"
            )
        if not await check_immersion_guard(session):
            raise PreflightFailed(
                "CD7 immersion profile differs from current objective inventory"
            )
        config = await live_scan.get_live_scan_configuration(session.live_scan)
        from ..sample_carrier import strip_czsht

        if strip_czsht(config.sample_holder_template) != strip_czsht(expected_carrier):
            raise PreflightFailed("CD7 LiveScan template differs from expected carrier")
        return await check_carrier_for_df(
            session.carrier,
            units=session.profile.carrier_units,
            expected_material=expected_material,
            thickness_range_m=thickness_range_m,
        )

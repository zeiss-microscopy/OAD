"""Guarded CD7 motion with explicit retraction policy; coordinates in meters."""

from ..experiment import is_microscope_busy
from ..focus import move_focus_to_new_z_position
from ..objective import get_active_objective, is_immersion_objective
from .sample_carrier import (
    get_sample_carrier_info,
    move_to_container as basic_container_move,
)
from ..stage import StageXYPosition, move_to_stageXY_position_simple
from ..validation import ImmersionObjectiveActive, integer
from .session import Cd7Session


async def _require_idle(session: Cd7Session) -> None:
    if await is_microscope_busy(session.experiment):
        raise RuntimeError("CD7 is busy; no guarded movement permitted")


async def immersion_objective_active(session: Cd7Session) -> bool:
    """Classify inventory plus this instrument's explicit immersion overrides."""
    objective = await get_active_objective(session.objective)
    return (
        is_immersion_objective(objective)
        or objective.position in session.profile.immersion_slots
    )


async def refuse_if_immersion_active(session: Cd7Session, action: str) -> None:
    """Refuse before a retraction could break the CD7 immersion bridge."""
    if await immersion_objective_active(session):
        raise ImmersionObjectiveActive(
            f"CD7 {action} would retract an immersion objective; use an appropriately configured ZEN acquisition"
        )


async def move_stage_to_new_xy_position(
    session: Cd7Session, x_m: float, y_m: float, *, focus_tracker=None
) -> None:
    """CD7 only: idle/dry guard, retract, verified XY, leave Z retracted.

    Refocus before acquisition. This policy is separate from the general XY
    primitive. Failed/uncertain operations are not automatically replayed.
    """
    session.profile.limits.require_xy(x_m, y_m)
    async with session.lock:
        await _require_idle(session)
        await refuse_if_immersion_active(session, "XY movement")
        if focus_tracker is not None:
            focus_tracker.reset()
        await move_focus_to_new_z_position(
            session.focus,
            session.profile.retract_z_m,
            limits=session.profile.limits.z,
            tolerance_m=session.profile.motion_tolerance_m,
        )
        await move_to_stageXY_position_simple(
            session.stage,
            StageXYPosition(x_m, y_m),
            tolerance_m=session.profile.motion_tolerance_m,
        )


async def move_to_container(
    session: Cd7Session, row_index: int, column_index: int, *, focus_tracker=None
) -> None:
    """CD7 only: validate container, guard immersion, retract and change slide.

    Focus state is invalidated before motion; Z remains near retraction. A
    NOT_FOUND current-container result is never used as proof of arrival.
    """
    integer(row_index, "row_index")
    integer(column_index, "column_index")
    async with session.lock:
        await _require_idle(session)
        info = await get_sample_carrier_info(session.carrier)
        if row_index >= info.rows or column_index >= info.columns:
            raise ValueError("Container outside the configured carrier")
        await refuse_if_immersion_active(session, "container movement")
        if focus_tracker is not None:
            focus_tracker.reset()
        await move_focus_to_new_z_position(
            session.focus,
            session.profile.retract_z_m,
            limits=session.profile.limits.z,
            tolerance_m=session.profile.motion_tolerance_m,
        )
        await basic_container_move(session.carrier, row_index, column_index)

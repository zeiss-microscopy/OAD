#################################################################
# Copyright(c) 2025 Carl Zeiss AG, Germany. All Rights Reserved.
#
# Permission is granted to use, modify and distribute this code,
# as long as this copyright notice remains part of the code.
#################################################################

"""C01: guarded CD7 well steps, supported clone edits and owned acquisition.

Hardware operations stay sequential. Background file/analysis work is owned
by the caller. No experimental XML editing or private package helpers are used.
"""

# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))


import asyncio
import shutil
from datetime import UTC, datetime
from uuid import uuid4

from zen_api.acquisition.v1beta import (
    ExperimentServiceCloneRequest,
    ExperimentServiceGetImageOutputPathRequest,
)
from zen_api.lm.acquisition.v1 import ZStackServiceModifyZStackCenterRangeRequest
from zen_api_utils.autofocus import run_software_autofocus
from zen_api_utils.cd7.focus import Cd7FocusTracker
from zen_api_utils.cd7.motion import move_to_container
from zen_api_utils.changers import set_optics_verified
from zen_api_utils.experiment import run_experiment, stop_experiment
from zen_api_utils.focus import get_current_z_position
from zen_api_utils.misc import set_logging
from zen_api_utils.objective import get_current_objective_and_optovar
from zen_api_utils.preflight import preflight
from zen_api_utils.sample_carrier import WellPlate
from zen_api_utils.validation import finite, positive

from python_examples.cd7.common.well_order import (
    optimize_well_order as optimize_well_order,
)

logger = set_logging()


async def switch_objective(session, position: int) -> None:
    """Preserve optovar, validate the pair and verify arrival with calibrated settling.

    Caller must discard/reseed its focus tracker after this operation. This is
    an intentional dry-travel workflow, not immersion-preserving travel.
    """
    await preflight(session.experiment)
    _, optovar = await get_current_objective_and_optovar(
        session.objective, session.optovar
    )
    await set_optics_verified(
        session.objective,
        session.optovar,
        position,
        optovar,
        timeout_s=session.profile.optics_timeout_s,
        settle_s=session.profile.optics_settle_s,
        poll_s=session.profile.poll_s,
    )


async def move_to_well(
    session, plate: WellPlate, well_id: str, settle_s: float = 0.5
) -> None:
    row, column = plate.well_to_index(well_id)
    finite(settle_s, "settle_s", minimum=0)
    # Guarded motion refuses immersion, retracts using the calibrated profile,
    # invalidates focus if passed a tracker, and leaves Z retracted.
    await move_to_container(session, row, column)
    await asyncio.sleep(settle_s)


async def find_surface(session, *, surface_seed_m: float) -> float:
    # A fresh tracker after every well/optics change prevents stale focus reuse.
    tracker = Cd7FocusTracker(session, surface_z_m=surface_seed_m)
    result = await tracker.find_surface()
    return result.z_m


async def run_swaf(
    swaf_service,
    focus_service,
    experiment_id: str,
    *,
    bounds,
    timeout_s: float = 15,
    rpc_timeout_s: float = 25,
) -> float:
    await run_software_autofocus(
        swaf_service,
        experiment_id,
        timeout_s=timeout_s,
        rpc_timeout_s=rpc_timeout_s,
        bounds=bounds,
    )
    # Keep the original workflow's independent drive readback, in meters.
    return bounds.require(
        await get_current_z_position(focus_service), "post-SWAF drive Z"
    )


async def clone_acquisition_experiment(exp_service, base_experiment_id: str) -> str:
    clone = await exp_service.clone(
        ExperimentServiceCloneRequest(experiment_id=base_experiment_id)
    )
    return clone.experiment_id


async def update_zstack_experiment(
    zstack_service,
    experiment_id: str,
    z_center_m: float,
    z_range_m: float,
    z_interval_m: float,
    *,
    limits,
) -> None:
    positive(z_range_m, "z_range_m")
    positive(z_interval_m, "z_interval_m")
    limits.require(z_center_m - z_range_m / 2, "Z-stack lower end")
    limits.require(z_center_m + z_range_m / 2, "Z-stack upper end")
    await zstack_service.modify_z_stack_center_range(
        ZStackServiceModifyZStackCenterRangeRequest(
            experiment_id=experiment_id,
            center=z_center_m,
            interval=z_interval_m,
            range=z_range_m,
        )
    )


async def get_image_output_folder(exp_service) -> Path:
    response = await exp_service.get_image_output_path(
        ExperimentServiceGetImageOutputPathRequest()
    )
    return Path(response.image_output_path)


async def run_acquisition(
    exp_service,
    experiment_id: str,
    well_id: str,
    zen_output_folder: Path,
    timestamp_format: str = "%Y%m%d_%H%M%S",
) -> Path:
    date, time = datetime.now(UTC).strftime(timestamp_format).rsplit("_", 1)
    # Keep exactly two suffix fields: the unchanged analysis worker removes
    # those fields to recover well_id. The random token prevents repeat-run collisions.
    output_name = f"{well_id}_{date}{uuid4().hex[:12]}_{time}"
    if (zen_output_folder / f"{output_name}.czi").exists():
        raise FileExistsError(output_name)
    try:
        path = await run_experiment(exp_service, experiment_id, output_name=output_name)
    except BaseException:
        try:
            await asyncio.wait_for(
                stop_experiment(exp_service, experiment_id, wait_s=5), timeout=10
            )
        except Exception as cleanup_error:
            logger.warning(f"Owned acquisition stop failed: {cleanup_error}")
        raise  # Never continue the plate after an uncertain acquisition.
    if path.parent.resolve() != zen_output_folder.resolve():
        raise ValueError(f"Unexpected ZEN output path: {path}")
    # Path is the actual ZEN response. Collection/readiness is scheduled by main.
    return path


async def wait_for_file_ready(path: Path, *, poll_s: float, settle_s: float) -> None:
    """Application-local stable-size polling; caller supplies a bounded deadline."""
    positive(poll_s, "poll_s")
    finite(settle_s, "settle_s", minimum=0)
    last_size = None
    stable_since = None
    loop = asyncio.get_running_loop()
    while True:
        try:
            size = path.stat().st_size
        except FileNotFoundError:
            size = None
        if size is not None and size > 0 and size == last_size:
            if stable_since is None:
                stable_since = loop.time()
            if loop.time() - stable_since >= settle_s:
                return
        else:
            stable_since = None
        last_size = size
        await asyncio.sleep(poll_s)


async def prepare_output(
    path: Path,
    *,
    destination: Path | None,
    queue,
    poll_s: float,
    settle_s: float,
    timeout_s: float,
) -> Path:
    """Wait/move one owned CZI, then enqueue it only when analysis is enabled."""
    positive(timeout_s, "file-ready timeout")
    await asyncio.wait_for(
        wait_for_file_ready(path, poll_s=poll_s, settle_s=settle_s), timeout=timeout_s
    )
    if destination is not None and destination.resolve() != path.parent.resolve():
        destination.mkdir(parents=True, exist_ok=True)
        target = destination / path.name
        if target.exists():
            raise FileExistsError(target)
        # A local synchronous move cannot be abandoned in a cancelled worker
        # thread. It may briefly block for cross-volume copies; use ZEN's folder
        # directly for best acquisition/analysis overlap.
        shutil.move(str(path), str(target))
        path = target
    if queue is not None:
        await queue.put(path)
    return path

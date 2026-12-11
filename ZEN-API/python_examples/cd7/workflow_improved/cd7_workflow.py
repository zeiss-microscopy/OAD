#################################################################
# Copyright(c) 2025 Carl Zeiss AG, Germany. All Rights Reserved.
#
# Permission is granted to use, modify and distribute this code,
# as long as this copyright notice remains part of the code.
#################################################################

"""C01: CD7 dry-travel acquisition with background file readiness and analysis.

Edit workflow_config.py, then run this script. This is CD7-only: live carrier,
LiveScan readiness, guarded retraction and objective-specific focus calibration.
Both workflows use cd7.common support; original helper paths remain compatibility exports.
"""

# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))


# Imports below follow a path bootstrap for direct script execution.
# ruff: noqa: E402

import asyncio
from uuid import uuid4

from zen_api.acquisition.v1beta import ExperimentServiceStub
from zen_api.hardware.v1 import SimpleStageServiceStub
from zen_api.lm.acquisition.v1 import (
    DefiniteFocusServiceStub,
    ExperimentSwAutofocusServiceStub,
    ZStackServiceGetZStackInfoRequest,
    ZStackServiceStub,
)
from zen_api.lm.hardware.v1 import FocusServiceStub, SampleCarrierServiceStub
from zen_api.lm.hardware.v2 import (
    ObjectiveChangerServiceGetObjectivesRequest,
    ObjectiveChangerServiceStub,
    OptovarServiceStub,
)
from zen_api.lm.live_scan.v1 import LiveScanServiceStub
from zen_api_utils.cd7.procedures import preflight_cd7
from zen_api_utils.cd7.sample_carrier import get_sample_carrier_info
from zen_api_utils.cd7.session import Cd7Session
from zen_api_utils.experiment import load_experiment, show_zstack_info_LM
from zen_api_utils.focus import move_focus_to_new_z_position
from zen_api_utils.misc import RpcTimeoutPolicy, open_zen_channel
from zen_api_utils.objective import (
    get_current_objective_and_optovar,
    is_immersion_objective,
    require_objective,
)
from zen_api_utils.sample_carrier import WellPlate
from zen_api_utils.validation import finite, integer, positive

from python_examples.cd7.workflow_improved import workflow_config as cfg
from python_examples.cd7.workflow_improved.well_tasks import (
    clone_acquisition_experiment,
    find_surface,
    get_image_output_folder,
    move_to_well,
    optimize_well_order,
    prepare_output,
    run_acquisition,
    run_swaf,
    switch_objective,
    update_zstack_experiment,
)
from python_examples.cd7.zenapi_cd7_utils import load_profile


def validate_settings() -> None:
    if cfg.PROFILE_FILE is None or not cfg.EXPECTED_CARRIER:
        raise ValueError("Set calibrated PROFILE_FILE and EXPECTED_CARRIER")
    if cfg.DRY_TRAVEL_POLICY_CONFIRMED is not True:
        raise ValueError(
            "Validate dry objective switching/travel/refocus, then confirm DRY_TRAVEL_POLICY_CONFIRMED"
        )
    integer(cfg.EXPECTED_OPTOVAR_POSITION, "EXPECTED_OPTOVAR_POSITION", minimum=1)
    if not cfg.WELLS:
        raise ValueError("WELLS must contain at least one well")
    for name in (
        "SWAF_TIMEOUT_S",
        "SWAF_RPC_TIMEOUT_S",
        "POLL_INTERVAL_S",
        "FILE_READY_TIMEOUT_S",
        "ANALYSIS_DRAIN_TIMEOUT_S",
    ):
        positive(getattr(cfg, name), name)
    if cfg.SWAF_RPC_TIMEOUT_S <= cfg.SWAF_TIMEOUT_S:
        raise ValueError("SWAF_RPC_TIMEOUT_S must exceed SWAF_TIMEOUT_S")
    for name in ("MOVE_SETTLE_S", "FILE_SETTLE_S"):
        finite(getattr(cfg, name), name, minimum=0)
    if cfg.MODIFY_ZSTACK:
        positive(cfg.ZSTACK_RANGE_M, "ZSTACK_RANGE_M")
        positive(cfg.ZSTACK_INTERVAL_M, "ZSTACK_INTERVAL_M")
    # The reused analysis worker derives well names from the final two fields.
    if cfg.FILENAME_TIMESTAMP_FORMAT.count("_") != 1:
        raise ValueError(
            "FILENAME_TIMESTAMP_FORMAT must contain exactly one underscore"
        )


async def drain_analysis(queue, worker, timeout_s: float) -> None:
    """A failed worker must not leave queue.join() waiting forever."""
    joined = asyncio.create_task(queue.join())
    try:
        done, _ = await asyncio.wait(
            {joined, worker}, timeout=timeout_s, return_when=asyncio.FIRST_COMPLETED
        )
        if worker in done:
            await worker  # Propagate its failure instead of silently reporting success.
            raise RuntimeError("Analysis worker stopped before shutdown")
        if joined not in done:
            raise TimeoutError("Analysis did not drain before ANALYSIS_DRAIN_TIMEOUT_S")
        await joined
    finally:
        joined.cancel()
        await asyncio.gather(joined, return_exceptions=True)


async def focus_for_objective(session, slot: int) -> float:
    await switch_objective(session, slot)
    # Optics changes invalidate earlier results. Use an explicit seed for this
    # objective/carrier/optovar combination; never reuse another objective's Z.
    return await find_surface(session, surface_seed_m=cfg.SURFACE_SEEDS_M[slot])


async def main() -> None:
    validate_settings()  # No connection or motion while calibration is incomplete.
    profile = load_profile(str(cfg.PROFILE_FILE))
    async with open_zen_channel(cfg.CONFIG_FILE, timeout_policy=RpcTimeoutPolicy()) as (
        channel,
        metadata,
    ):

        def service(stub):
            return stub(channel=channel, metadata=metadata)

        session = Cd7Session(
            profile=profile,
            experiment=service(ExperimentServiceStub),
            stage=service(SimpleStageServiceStub),
            focus=service(FocusServiceStub),
            objective=service(ObjectiveChangerServiceStub),
            optovar=service(OptovarServiceStub),
            carrier=service(SampleCarrierServiceStub),
            live_scan=service(LiveScanServiceStub),
            definite_focus=service(DefiniteFocusServiceStub),
        )
        swaf_service = service(ExperimentSwAutofocusServiceStub)
        zstack_service = service(ZStackServiceStub)
        # Required read-only CD7 checks precede ALL movement. Optional output
        # diagnostics below are independent of these readiness requirements.
        await preflight_cd7(
            session,
            expected_carrier=cfg.EXPECTED_CARRIER,
            expected_material=cfg.EXPECTED_MATERIAL,
            thickness_range_m=cfg.THICKNESS_RANGE_M,
        )
        info = await get_sample_carrier_info(
            session.carrier, units=profile.carrier_units
        )
        plate = WellPlate(info.rows, info.columns)
        for well in cfg.WELLS:
            plate.well_to_index(well)  # Validate the entire worklist before moving.
        wells = (
            optimize_well_order(plate, cfg.WELLS)
            if cfg.OPTIMIZE_WELL_ORDER
            else list(cfg.WELLS)
        )
        initial_obj, initial_opt = await get_current_objective_and_optovar(
            session.objective, session.optovar
        )
        if initial_opt != cfg.EXPECTED_OPTOVAR_POSITION:
            raise ValueError(
                "Current optovar differs from the calibrated EXPECTED_OPTOVAR_POSITION"
            )
        acq_slot = cfg.OBJECTIVE_POS_ACQ if cfg.CHANGE_TO_ACQ_OBJECTIVE else initial_obj
        swaf_slot = cfg.OBJECTIVE_POS_SWAF if cfg.CHANGE_TO_SWAF_OBJECTIVE else acq_slot
        inventory = await session.objective.get_objectives(
            ObjectiveChangerServiceGetObjectivesRequest()
        )
        dry = require_objective(inventory, profile.dry_objective_slot)
        if is_immersion_objective(dry):
            raise ValueError("The dry-travel slot must be reported as AIR")
        focus_slots = {acq_slot} | ({swaf_slot} if cfg.RUN_SWAF else set())
        for slot in focus_slots:
            require_objective(inventory, slot)
            if slot not in cfg.SURFACE_SEEDS_M:
                raise ValueError(
                    f"Missing calibrated surface seed for objective {slot}"
                )
            profile.focus_start(cfg.SURFACE_SEEDS_M[slot])
        # A SWAF result belongs to its optics. After changing to a different
        # acquisition objective, find its surface again and apply its calibrated
        # imaging offset. Do not transfer the previous objective's focus value.
        needs_offset = not cfg.RUN_SWAF or swaf_slot != acq_slot
        if needs_offset:
            if acq_slot not in cfg.IMAGING_OFFSETS_M:
                raise ValueError(
                    f"Missing calibrated imaging offset for objective {acq_slot}"
                )
            finite(cfg.IMAGING_OFFSETS_M[acq_slot], "imaging offset")
        swaf_id = (
            await load_experiment(session.experiment, cfg.SWAF_EXPERIMENT)
            if cfg.RUN_SWAF
            else None
        )
        base_id = await load_experiment(session.experiment, cfg.ACQ_EXPERIMENT)
        acq_id = await clone_acquisition_experiment(session.experiment, base_id)
        zen_folder = await get_image_output_folder(session.experiment)
        run_folder = (
            zen_folder
            if cfg.USE_ZEN_OUTPUT_FOLDER_DIRECTLY
            else cfg.IMAGE_FOLDER / f"Experiment_{uuid4().hex[:12]}"
        )
        destination = None if cfg.USE_ZEN_OUTPUT_FOLDER_DIRECTLY else run_folder
        queue = asyncio.Queue()
        results = []
        worker = None
        pending = []
        seen_paths = set()
        wells_by_file = {}
        progress = None
        try:
            if cfg.RUN_IMAGE_ANALYSIS:
                # Reuse the common analysis code; both workflow entry points
                # share this queue implementation and counting algorithm.
                from tqdm import tqdm

                from python_examples.cd7.common.analysis_queue import analysis_worker

                progress = tqdm(total=len(wells), desc="Image analysis", unit="well")
                worker = asyncio.create_task(
                    analysis_worker(queue, results, pbar=progress)
                )
            for well in wells:
                print("Acquiring:", well)
                # Intentionally change to the calibrated dry objective before
                # guarded travel. The motion guard itself is never bypassed.
                await switch_objective(session, profile.dry_objective_slot)
                await move_to_well(session, plate, well, settle_s=cfg.MOVE_SETTLE_S)
                if cfg.RUN_SWAF:
                    await focus_for_objective(session, swaf_slot)
                    z_focus = await run_swaf(
                        swaf_service,
                        session.focus,
                        swaf_id,
                        bounds=profile.limits.z,
                        timeout_s=cfg.SWAF_TIMEOUT_S,
                        rpc_timeout_s=cfg.SWAF_RPC_TIMEOUT_S,
                    )
                if needs_offset:
                    surface = await focus_for_objective(session, acq_slot)
                    z_focus = profile.limits.z.require(
                        surface + cfg.IMAGING_OFFSETS_M[acq_slot], "imaging focus"
                    )
                    await move_focus_to_new_z_position(
                        session.focus,
                        z_focus,
                        limits=profile.limits.z,
                        tolerance_m=profile.motion_tolerance_m,
                    )
                # Confirm focus operations/loaded experiments did not change optics.
                if await get_current_objective_and_optovar(
                    session.objective, session.optovar
                ) != (acq_slot, initial_opt):
                    raise RuntimeError(
                        "Optics changed unexpectedly during focusing; aborting before acquisition"
                    )
                if cfg.MODIFY_ZSTACK:
                    await update_zstack_experiment(
                        zstack_service,
                        acq_id,
                        z_focus,
                        cfg.ZSTACK_RANGE_M,
                        cfg.ZSTACK_INTERVAL_M,
                        limits=profile.limits.z,
                    )
                    if cfg.SHOW_ZSTACK_INFO:
                        show_zstack_info_LM(
                            await zstack_service.get_z_stack_info(
                                ZStackServiceGetZStackInfoRequest(experiment_id=acq_id)
                            )
                        )
                path = await run_acquisition(
                    session.experiment,
                    acq_id,
                    well,
                    zen_folder,
                    timestamp_format=cfg.FILENAME_TIMESTAMP_FORMAT,
                )
                if path in seen_paths:
                    raise ValueError(f"ZEN reused an output path: {path}")
                seen_paths.add(path)
                wells_by_file[path.stem] = well
                pending.append(
                    asyncio.create_task(
                        prepare_output(
                            path,
                            destination=destination,
                            queue=queue if cfg.RUN_IMAGE_ANALYSIS else None,
                            poll_s=cfg.POLL_INTERVAL_S,
                            settle_s=cfg.FILE_SETTLE_S,
                            timeout_s=cfg.FILE_READY_TIMEOUT_S,
                        )
                    )
                )
                # Surface failures/uncertain RPC completion abort the workflow;
                # no silent full-range fallback, retry or move to the next well.
                for task in pending:
                    if task.done():
                        task.result()  # Fail promptly on collection/readiness errors.
                if worker is not None and worker.done():
                    await worker
                    raise RuntimeError("Analysis worker stopped unexpectedly")
            await asyncio.gather(*pending)
            if worker is not None:
                await drain_analysis(queue, worker, cfg.ANALYSIS_DRAIN_TIMEOUT_S)
            if results:
                # ZEN may change a basename: map actual returned files to the
                # requested well instead of relying on filename parsing alone.
                for row in results:
                    row["well_id"] = wells_by_file[row["czi_file"]]
                import pandas as pd

                run_folder.mkdir(parents=True, exist_ok=True)
                csv_path = run_folder / f"analysis_results_{uuid4().hex[:12]}.csv"
                frame = pd.DataFrame(results).sort_values(["well_id", "z_plane"])
                with csv_path.open("x", encoding="utf-8", newline="") as stream:
                    frame.to_csv(stream, index=False)
                print("Analysis results:", csv_path)
        finally:
            # Own every background task on success, failure and cancellation.
            # Cancelling a worker cannot interrupt CPU work already in its thread;
            # that work is analysis-only and performs no microscope operations.
            tasks = pending + ([worker] if worker is not None else [])
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            if progress is not None:
                progress.close()
        # No automatic optics/focus restore after an error or at shutdown.


if __name__ == "__main__":
    asyncio.run(main())

#################################################################
# File        : zenapi_swaf_improved.py
# Institution : Carl Zeiss Microscopy GmbH
#
#
# Copyright(c) 2025 Carl Zeiss AG, Germany. All Rights Reserved.
#
# Permission is granted to use, modify and distribute this code,
# as long as this copyright notice remains part of the code.
#################################################################

"""H05: supported SWAF parameter edits on a clone, then bounded autofocus.

No XML modification is involved. The experiment/channel and search settings
must suit the microscope. SWAF is not CD7-specific. Hardware validation pending.
"""

# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio
from uuid import uuid4

from zen_api.acquisition.v1beta import (
    ExperimentServiceCloneRequest,
    ExperimentServiceStub,
)
from zen_api.lm.acquisition.v1 import (
    AutofocusContrastMeasure,
    AutofocusMode,
    AutofocusSampling,
    ExperimentSwAutofocusServiceGetAutofocusParametersRequest,
    ExperimentSwAutofocusServiceSetAutofocusParametersRequest,
    ExperimentSwAutofocusServiceStub,
)
from zen_api.lm.hardware.v1 import FocusServiceStub
from zen_api_utils.autofocus import run_software_autofocus
from zen_api_utils.experiment import load_experiment, save_experiment, show_swaf_info_LM
from zen_api_utils.focus import get_current_z_position
from zen_api_utils.misc import RpcTimeoutPolicy, open_zen_channel
from zen_api_utils.preflight import preflight
from zen_api_utils.validation import AxisRange, positive

from python_examples.shared.paths import CONFIG_DIR

CONFIG_FILE = CONFIG_DIR / "config.ini"
EXPERIMENT_NAME = "ZEN_API_SWAF"
REFERENCE_CHANNEL = "EGFP"  # Must exist in the chosen experiment.
SEARCH_RANGE_M = 123e-6
FOCUS_BOUNDS_M: AxisRange | None = None  # Calibrated acceptable result window.
SEARCH_TIMEOUT_S = 12.0
RPC_TIMEOUT_S = 20.0  # Larger than the ZEN search timeout.
SAVE_CLONE = True  # Saves under a unique name; does not overwrite the template.


async def main() -> None:
    if FOCUS_BOUNDS_M is None:
        raise ValueError("Set calibrated FOCUS_BOUNDS_M before autofocus")
    positive(SEARCH_RANGE_M, "SEARCH_RANGE_M")
    positive(SEARCH_TIMEOUT_S, "SEARCH_TIMEOUT_S")
    positive(RPC_TIMEOUT_S, "RPC_TIMEOUT_S")
    if RPC_TIMEOUT_S <= SEARCH_TIMEOUT_S:
        raise ValueError("RPC_TIMEOUT_S must exceed SEARCH_TIMEOUT_S")
    async with open_zen_channel(CONFIG_FILE, timeout_policy=RpcTimeoutPolicy()) as (
        channel,
        metadata,
    ):
        experiment = ExperimentServiceStub(channel=channel, metadata=metadata)
        swaf = ExperimentSwAutofocusServiceStub(channel=channel, metadata=metadata)
        focus = FocusServiceStub(channel=channel, metadata=metadata)
        await preflight(experiment)  # Acquisition state only; no CD7 carrier query.
        original_id = await load_experiment(experiment, EXPERIMENT_NAME)
        show_swaf_info_LM(
            await swaf.get_autofocus_parameters(
                ExperimentSwAutofocusServiceGetAutofocusParametersRequest(
                    experiment_id=original_id
                )
            )
        )
        clone = await experiment.clone(
            ExperimentServiceCloneRequest(experiment_id=original_id)
        )
        await swaf.set_autofocus_parameters(
            ExperimentSwAutofocusServiceSetAutofocusParametersRequest(
                experiment_id=clone.experiment_id,
                autofocus_mode=AutofocusMode.CONTRAST,
                contrast_measure=AutofocusContrastMeasure.LOW_SIGNAL,
                search_strategy="Full",
                autofocus_sampling=AutofocusSampling.MEDIUM,
                use_acquisition_roi=True,
                reference_channel_name=REFERENCE_CHANNEL,
                relative_search_range=SEARCH_RANGE_M,
            )
        )
        if SAVE_CLONE:
            saved = await save_experiment(
                clone,
                experiment,
                expname=f"{EXPERIMENT_NAME}_improved_{uuid4().hex[:12]}",
                overwrite=False,
            )
            if not saved:
                raise RuntimeError(
                    "Saving the SWAF clone failed; autofocus was not started"
                )
        show_swaf_info_LM(
            await swaf.get_autofocus_parameters(
                ExperimentSwAutofocusServiceGetAutofocusParametersRequest(
                    experiment_id=clone.experiment_id
                )
            )
        )
        print(f"Z before SWAF [um]: {(await get_current_z_position(focus)) * 1e6:.3f}")
        try:
            # Run the SAME edited clone; loading the original path would lose edits.
            # Current generated APIs report meters; no micrometer override is needed.
            result = await run_software_autofocus(
                swaf,
                clone.experiment_id,
                timeout_s=SEARCH_TIMEOUT_S,
                rpc_timeout_s=RPC_TIMEOUT_S,
                bounds=FOCUS_BOUNDS_M,
            )
        except Exception:
            try:
                print(
                    f"Actual Z after SWAF failure [um]: {(await get_current_z_position(focus)) * 1e6:.3f}"
                )
            except Exception as read_error:
                print(f"Post-failure Z readback unavailable: {read_error}")
            raise  # Preserve the autofocus error, including when readback failed.
        print(f"SWAF result [um]: {result.z_m * 1e6:.3f}")
        print(f"Drive readback [um]: {(await get_current_z_position(focus)) * 1e6:.3f}")


if __name__ == "__main__":
    asyncio.run(main())

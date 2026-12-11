#################################################################
# File        : zenapi_stage_LM_improved.py
# Institution : Carl Zeiss Microscopy GmbH
#
#
# Copyright(c) 2025 Carl Zeiss AG, Germany. All Rights Reserved.
#
# Permission is granted to use, modify and distribute this code,
# as long as this copyright notice remains part of the code.
#################################################################

"""H02: general XY motion with readback; no implicit CD7 retraction or speed change."""

# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio

from zen_api.hardware.v1 import SimpleStageServiceStub
from zen_api_utils.misc import RpcTimeoutPolicy, open_zen_channel
from zen_api_utils.stage import (
    StageXYPosition,
    get_stageXY_position_simple,
    move_to_stageXY_position_simple,
)
from zen_api_utils.validation import AxisRange, finite

from python_examples.shared.paths import CONFIG_DIR

CONFIG_FILE = CONFIG_DIR / "config.ini"
X_LIMITS_M: AxisRange | None = None  # Calibrated permitted coordinates, in meters.
Y_LIMITS_M: AxisRange | None = None
# These preserve the original example's two destinations; replace for your setup.
TARGETS_M = [StageXYPosition(4500e-6, 8500e-6), StageXYPosition(103500e-6, 71500e-6)]
TOLERANCE_M = 1e-6
SETTLE_S = 0.0  # Select a settling policy for your instrument.
PAUSE_S = 3.0
RETURN_TO_START = True


async def main() -> None:
    if X_LIMITS_M is None or Y_LIMITS_M is None:
        raise ValueError("Set calibrated X_LIMITS_M and Y_LIMITS_M before stage motion")
    finite(TOLERANCE_M, "TOLERANCE_M", minimum=0)
    finite(SETTLE_S, "SETTLE_S", minimum=0)
    finite(PAUSE_S, "PAUSE_S", minimum=0)
    # Validate the entire route before the first RPC, not one target at a time.
    targets = [
        StageXYPosition(X_LIMITS_M.require(p.x, "X"), Y_LIMITS_M.require(p.y, "Y"))
        for p in TARGETS_M
    ]
    async with open_zen_channel(CONFIG_FILE, timeout_policy=RpcTimeoutPolicy()) as (
        channel,
        metadata,
    ):
        stage = SimpleStageServiceStub(channel=channel, metadata=metadata)
        initial = await get_stageXY_position_simple(stage)
        X_LIMITS_M.require(initial.x, "initial X")
        Y_LIMITS_M.require(initial.y, "initial Y")
        if RETURN_TO_START:
            targets.append(initial)
        for target in targets:
            await move_to_stageXY_position_simple(
                stage, target, tolerance_m=TOLERANCE_M, settle_s=SETTLE_S
            )
            actual = await get_stageXY_position_simple(stage)
            print(f"Verified XY [um]: {actual.x * 1e6:.3f}, {actual.y * 1e6:.3f}")
            await asyncio.sleep(PAUSE_S)
        # There is deliberately no finally-based restoration after a failed move.


if __name__ == "__main__":
    asyncio.run(main())

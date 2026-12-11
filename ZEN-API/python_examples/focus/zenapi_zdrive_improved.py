#################################################################
# File        : zenapi_zdrive_improved.py
# Institution : Carl Zeiss Microscopy GmbH
#
#
# Copyright(c) 2025 Carl Zeiss AG, Germany. All Rights Reserved.
#
# Permission is granted to use, modify and distribute this code,
# as long as this copyright notice remains part of the code.
#################################################################

"""H01: verified Z motion on microscopes exposing FocusService; not CD7-only.

Edit the settings, then run this Python script. No hardware validation yet.
Axis limits check coordinates; they cannot establish collision clearance.
"""

# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio

from zen_api.lm.hardware.v1 import FocusServiceStub
from zen_api_utils.focus import get_current_z_position, move_focus_to_new_z_position
from zen_api_utils.misc import RpcTimeoutPolicy, open_zen_channel
from zen_api_utils.validation import AxisRange, finite

from python_examples.shared.paths import CONFIG_DIR

CONFIG_FILE = CONFIG_DIR / "config.ini"
Z_LIMITS_M: AxisRange | None = None  # Replace with calibrated AxisRange(min_m, max_m).
DELTA_Z_M = 500e-6  # 500 micrometers; check direction and clearance on your instrument.
TOLERANCE_M = 0.25e-6
PAUSE_S = 1.0
RETURN_TO_START = True


async def main() -> None:
    if Z_LIMITS_M is None:
        raise ValueError("Set calibrated Z_LIMITS_M before moving the focus drive")
    finite(DELTA_Z_M, "DELTA_Z_M")
    finite(TOLERANCE_M, "TOLERANCE_M", minimum=0)
    finite(PAUSE_S, "PAUSE_S", minimum=0)
    async with open_zen_channel(CONFIG_FILE, timeout_policy=RpcTimeoutPolicy()) as (
        channel,
        metadata,
    ):
        focus = FocusServiceStub(channel=channel, metadata=metadata)
        initial_z = Z_LIMITS_M.require(await get_current_z_position(focus), "initial Z")
        target_z = Z_LIMITS_M.require(initial_z + DELTA_Z_M, "target Z")
        print(f"Initial Z: {initial_z * 1e6:.3f} um")
        await asyncio.sleep(PAUSE_S)
        actual_z = await move_focus_to_new_z_position(
            focus, target_z, limits=Z_LIMITS_M, tolerance_m=TOLERANCE_M
        )
        print(f"Verified Z: {actual_z * 1e6:.3f} um")
        if RETURN_TO_START:
            await asyncio.sleep(PAUSE_S)
            # Return only after success, to the captured original coordinate.
            # A failed move propagates without an automatic recovery move.
            await move_focus_to_new_z_position(
                focus, initial_z, limits=Z_LIMITS_M, tolerance_m=TOLERANCE_M
            )


if __name__ == "__main__":
    asyncio.run(main())

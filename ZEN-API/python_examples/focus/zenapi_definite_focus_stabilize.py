#################################################################
# File        : zenapi_definite_focus_stabilize.py
# Institution : Carl Zeiss Microscopy GmbH
#
#
# Copyright(c) 2025 Carl Zeiss AG, Germany. All Rights Reserved.
#
# Permission is granted to use, modify and distribute this code,
# as long as this copyright notice remains part of the code.
#################################################################


# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio

from grpclib import GRPCError

# import the auto-generated python modules
from zen_api.lm.acquisition.v1 import (
    DefiniteFocusServiceLockFocusRequest,
    DefiniteFocusServiceStub,
    DefiniteFocusServiceUnlockFocusRequest,
)

# import the auto-generated python modules
from zen_api.lm.hardware.v2 import (
    FocusServiceGetPositionRequest,
    FocusServiceMoveToRequest,
    FocusServiceStub,
)
from zen_api_utils.misc import open_zen_channel, set_logging

from python_examples.shared.paths import CONFIG_DIR

# Get the directory where the current script is located
script_dir = Path(__file__).parent

# Resolve config.ini in the shared python_examples/config folder
config_path = CONFIG_DIR / "config.ini"


logger = set_logging()


async def main(args):
    del args

    # get the gRPC channel and the metadata
    async with open_zen_channel(config_path) as (channel, metadata):
        # get the definite focus service
        definite_focus_service = DefiniteFocusServiceStub(
            channel=channel, metadata=metadata
        )
        focus_service = FocusServiceStub(channel=channel, metadata=metadata)

        # move z-drive
        await focus_service.move_to(FocusServiceMoveToRequest(value=0.0))
        zpos = await focus_service.get_position(FocusServiceGetPositionRequest())
        logger.info(f"Initial Z-position (ZDrive): {zpos.value * 1e6:.3f} [micron]")

        try:
            # lock the focus - timeout in [s]
            await definite_focus_service.lock_focus(
                DefiniteFocusServiceLockFocusRequest(timeout=5)
            )
            logger.info("Focus locked.")

            await asyncio.sleep(3)  # just wait a few seconds

            # unlock the focus
            await definite_focus_service.unlock_focus(
                DefiniteFocusServiceUnlockFocusRequest()
            )
            logger.info("Focus unlocked.")

        except GRPCError as e:
            logger.error(f"Error occurred: {e}")

        # close the channel


if __name__ == "__main__":
    # create logger

    # run the main function
    asyncio.run(main(sys.argv))

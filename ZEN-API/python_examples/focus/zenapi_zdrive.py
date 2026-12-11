#################################################################
# File        : zenapi_zdrive.py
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

delta_z = 500 * 1e-6  # move Z-drive by this value in micron


logger = set_logging()


async def main(args):
    del args

    # get the gRPC channel and the metadata
    async with open_zen_channel(config_path) as (channel, metadata):
        # get Z-stage service
        focus_service = FocusServiceStub(channel=channel, metadata=metadata)

        # find the surface at the current position
        initial_zpos = await focus_service.get_position(
            FocusServiceGetPositionRequest()
        )
        logger.info(f"Initial Z-position:  {initial_zpos.value * 1e6:.3f}  [micron]")

        # wait a few seconds
        await asyncio.sleep(1)

        # move z-drive
        await focus_service.move_to(
            FocusServiceMoveToRequest(value=initial_zpos.value + delta_z)
        )
        new_posZ = await focus_service.get_position(FocusServiceGetPositionRequest())
        logger.info(f"New Z-Position: {new_posZ.value * 1e6:.3f} [micron]")

        # wait a few seconds
        await asyncio.sleep(1)

        # move z-drive
        await focus_service.move_to(
            FocusServiceMoveToRequest(value=new_posZ.value - delta_z)
        )
        new_posZ = await focus_service.get_position(FocusServiceGetPositionRequest())
        logger.info(
            f"Return to initial Z-Position: {new_posZ.value * 1e6:.3f} [micron]"
        )

        # close the channel


if __name__ == "__main__":
    # create logger

    # run the main function
    asyncio.run(main(sys.argv))

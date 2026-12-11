#################################################################
# File        : zenapi_definite_focus_find.py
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

from zen_api.lm.acquisition.v1 import (
    DefiniteFocusServiceFindSurfaceRequest,
    DefiniteFocusServiceRecallFocusRequest,
    DefiniteFocusServiceStoreFocusRequest,
    DefiniteFocusServiceStub,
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
        # get the stage and definite focus service
        definite_focus_service = DefiniteFocusServiceStub(
            channel=channel, metadata=metadata
        )
        focus_service = FocusServiceStub(channel=channel, metadata=metadata)

        # move z-drive
        await focus_service.move_to(FocusServiceMoveToRequest(value=-300 * 1e-6))
        zpos = await focus_service.get_position(FocusServiceGetPositionRequest())
        logger.info(f"Initial Z-Position (ZDrive): {zpos.value * 1e6:.3f} [micron]")

        # find the surface --> z-position is returned in [microns]
        zpos_find_surface = await definite_focus_service.find_surface(
            DefiniteFocusServiceFindSurfaceRequest()
        )
        logger.info(
            f"Z-Position (FindSurface): {zpos_find_surface.zposition * 1e6:.3f} [micron]"
        )

        zpos = await focus_service.get_position(FocusServiceGetPositionRequest())
        logger.info(f"Z-Position (ZDrive) after FS: {zpos.value * 1e6:.3f} [micron]")

        # store the z-value
        await definite_focus_service.store_focus(
            DefiniteFocusServiceStoreFocusRequest()
        )
        logger.info(f"Focus Position {zpos.value * 1e6:.3f} [micron] stored.")

        # move z-drive by ... [microns]
        await focus_service.move_to(
            FocusServiceMoveToRequest(value=zpos.value + 500 * 1e-6)
        )
        new_posZ = await focus_service.get_position(FocusServiceGetPositionRequest())
        logger.info(f"New Z-Drive: {new_posZ.value * 1e6:.3f} [micron]")

        # use recall focus to return
        zpos_recall = await definite_focus_service.recall_focus(
            DefiniteFocusServiceRecallFocusRequest()
        )
        logger.info(
            f"Z-Position (RecallFocus): {zpos_recall.zposition * 1e6:.3f} [micron]"
        )

        # close the channel


if __name__ == "__main__":
    # create logger

    # run the main function
    asyncio.run(main(sys.argv))

#################################################################
# File        : zenapi_camera_LM.py
# Institution : Carl Zeiss Microscopy GmbH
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
from dataclasses import asdict
from pprint import pprint

# Import auto-generated ZEN API modules for stage control
from zen_api.lm.hardware.v2 import (
    CameraServiceStub,  # Camera service interface
)
from zen_api_utils.cameras import get_camera_info_LM, get_cameras_info_LM
from zen_api_utils.misc import open_zen_channel, set_logging

from python_examples.shared.paths import CONFIG_DIR

# Configuration file path for ZEN API connection
# Get the directory where the current script is located
script_dir = Path(__file__).parent

# Resolve config.ini in the shared python_examples/config folder
config_path = CONFIG_DIR / "config.ini"


logger = set_logging()


async def main(args):
    del args

    # Establish gRPC connection to ZEN API
    async with open_zen_channel(config_path) as (channel, metadata):
        # Create simple stage service stub for basic operations
        camera_service = CameraServiceStub(channel=channel, metadata=metadata)

        # get the information for all cameras
        cameras_info = await get_cameras_info_LM(camera_service)

        for camera in cameras_info:
            pprint(camera)

        # get the information for a single camera (the first one in the list)
        single_camera_info = await get_camera_info_LM(
            camera_service, camera_id=cameras_info[0].id
        )
        pprint(asdict(single_camera_info))

        # Clean up gRPC connection


if __name__ == "__main__":
    # Initialize logging for the application

    # Run the main asynchronous function with command line arguments
    asyncio.run(main(sys.argv))

#################################################################
# File        : zenapi_handling_CD7.py
# Institution : Carl Zeiss Microscopy GmbH
#
#
# Remark: This works right now only for CellDiscoverer 7 !!!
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

from zen_api.lm.live_scan.v1 import (
    LiveScanServiceEjectTrayRequest,
    LiveScanServiceGetConfigurationRequest,
    LiveScanServiceLoadTrayAndPrescanRequest,
    LiveScanServiceSetConfigurationRequest,
    LiveScanServiceStub,
)
from zen_api_utils.misc import open_zen_channel, set_logging

from python_examples.shared.paths import CONFIG_DIR

# Get the directory where the current script is located
script_dir = Path(__file__).parent

# Resolve config.ini in the shared python_examples/config folder - please adapt the path to your config.ini if necessary
# config_path = CONFIG_DIR / "config.ini"
config_path = CONFIG_DIR / "my_config.ini"
eject = True

carrier_template = "Multichamber 96.czsht"  # Sample holder template for the carrier
# carrier_template = "Insert - 2x Slide - Long.czsht"  # Sample holder template for the carrier


logger = set_logging()


async def main(args):
    del args

    # get the gRPC channel and the metadata
    async with open_zen_channel(config_path) as (channel, metadata):
        # get the sample carrier service
        lsc_service = LiveScanServiceStub(channel=channel, metadata=metadata)

        lsc = await lsc_service.get_configuration(
            LiveScanServiceGetConfigurationRequest()
        )

        logger.info(
            f"LiveScanConfig - Sample Holder Template: {lsc.config.sample_holder_template}"
        )
        logger.info(f"LiveScanConfig - Bottom Material: {lsc.config.material}")
        logger.info(f"LiveScanConfig - Refractive Index: {lsc.config.refractive_index}")
        logger.info(
            f"LiveScanConfig - Measure Bottom Thickness: {lsc.config.measure_bottom_thickness}"
        )
        logger.info(
            f"LiveScanConfig - Determine Bottom Material: {lsc.config.determine_bottom_material}"
        )
        logger.info(
            f"LiveScanConfig - Automatic Carrier Detection: {lsc.config.live_scan_detection}"
        )
        logger.info(
            f"LiveScanConfig - Create Carrier Overview: {lsc.config.create_carrier_overview}"
        )
        logger.info(f"LiveScanConfig - Read Barcodes: {lsc.config.read_barcodes}")
        logger.info(f"LiveScanConfig - Use Left Barcode: {lsc.config.use_left_barcode}")
        logger.info(
            f"LiveScanConfig - Use Right Barcode: {lsc.config.use_right_barcode}"
        )
        logger.info(
            f"LiveScanConfig - Automatic Carrier Calibration: {lsc.config.automatic_live_scan_calibration}"
        )

        # modify parameters for the sample loading process
        lsc.config.sample_holder_template = (
            carrier_template  # Set the sample holder template for the carrier
        )
        # lsc.config.live_scan_detection = True
        lsc.config.refractive_index = 1.234
        lsc.config.create_carrier_overview = False
        lsc.config.read_barcodes = False
        lsc.config.use_left_barcode = False
        lsc.config.use_right_barcode = False
        lsc.config.measure_bottom_thickness = False
        lsc.config.automatic_live_scan_calibration = False
        lsc.config.determine_bottom_material = False

        # apply the modified configuration to the live scan service
        await lsc_service.set_configuration(
            LiveScanServiceSetConfigurationRequest(config=lsc.config)
        )
        logger.info(f"LiveScanConfig - Refractive Index: {lsc.config.refractive_index}")

        # load the sample carrier
        logger.info("Loading sample carrier...")
        # returns object with error messages, warnings and result messages
        result_messages = await lsc_service.load_tray_and_prescan(
            LiveScanServiceLoadTrayAndPrescanRequest()
        )

        # check if list of notifications is empty
        if result_messages.notifications:
            for notification in result_messages.notifications:
                logger.warning(f"Notification: {notification}")
        else:
            logger.info("No Loading & PreScan notifications.")

        logger.info("Sample carrier loaded and prescan completed.")

        await asyncio.sleep(2)  # wait a bit before ejecting the tray

        if eject:
            await lsc_service.eject_tray(LiveScanServiceEjectTrayRequest())
            logger.info("Sample carrier ejected.")
            return

        # close the channel


if __name__ == "__main__":
    # create logger

    # run the main function
    asyncio.run(main(sys.argv))

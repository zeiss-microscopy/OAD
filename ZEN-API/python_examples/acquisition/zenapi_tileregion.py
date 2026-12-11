#################################################################
# File        : zenapi_tileregion.py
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

import numpy as np

# import the auto-generated python modules
from zen_api.acquisition.v1beta import (
    ExperimentServiceCloneRequest,
    ExperimentServiceLoadRequest,
    ExperimentServiceSaveRequest,
    ExperimentServiceStub,
)
from zen_api.lm.acquisition.v1 import (
    TilesServiceAddRectangleTileRegionRequest,
    TilesServiceClearRequest,
    TilesServiceIsTilesExperimentRequest,
    TilesServiceStub,
)
from zen_api_utils.misc import open_zen_channel, set_logging

from python_examples.shared.paths import CONFIG_DIR

exp_folder = Path(r"f:\Documents\Carl Zeiss\ZEN\Documents\Experiment Setups")
my_experiments = ["ZEN_API_TileRegion_Test"]  # , "ZEN_API_TileRegion_Test_notiles"]

# Get the directory where the current script is located
script_dir = Path(__file__).parent

# Resolve config.ini in the shared python_examples/config folder
config_path = CONFIG_DIR / "config.ini"


logger = set_logging()


ALLOW_EXPERIMENT_OVERWRITE = False


async def main(args):
    del args

    # get the gRPC channel and the metadata
    async with open_zen_channel(config_path) as (channel, metadata):
        # create the experiment service
        exp_service = ExperimentServiceStub(channel=channel, metadata=metadata)

        # get TileService
        tile_service = TilesServiceStub(channel=channel, metadata=metadata)

        for expname in my_experiments:
            # load experiment by its name without the *.czexp extension
            my_exp = await exp_service.load(
                ExperimentServiceLoadRequest(experiment_name=expname)
            )

            # do something with the TileRegions
            has_tiles = await tile_service.is_tiles_experiment(
                TilesServiceIsTilesExperimentRequest(experiment_id=my_exp.experiment_id)
            )

            logger.info(
                f"ExperimentName: {expname} Reference Id: {my_exp.experiment_id} has TileRegions: {has_tiles.is_tiles_experiment}"
            )

            if has_tiles.is_tiles_experiment:
                expname_cloned = expname + "_cloned"

                my_exp_cloned = await exp_service.clone(
                    ExperimentServiceCloneRequest(experiment_id=my_exp.experiment_id)
                )

                # clear existing tile region
                logger.info("Clearing TileRegions ...")
                await tile_service.clear(
                    TilesServiceClearRequest(experiment_id=my_exp_cloned.experiment_id)
                )

                # add a tile region to the experiment (experiment needs to have a tileRegion already)
                center_x = 58500 * 1e-6
                center_y = 35500 * 1e-6
                width = 2000 * 1e-6
                height = 1000 * 1e-6
                z = -7000 * 1e-6

                logger.info(
                    f"Adding TileRegion at X: {np.round(center_x, 3)} Y: {np.round(center_y, 3)} Z: {np.round(z, 3)} [micron]"
                )

                # remarks only works in "TileMode" but in "CarrierMode" right now
                await tile_service.add_rectangle_tile_region(
                    TilesServiceAddRectangleTileRegionRequest(
                        experiment_id=my_exp_cloned.experiment_id,
                        center_x=center_x,
                        center_y=center_y,
                        width=width,
                        height=height,
                        z=z,
                    )
                )

                # save the clones experiment using a defined name without the *.czexp extension
                logger.info(f"Saving cloned Experiment: {expname_cloned}")
                await exp_service.save(
                    ExperimentServiceSaveRequest(
                        experiment_id=my_exp_cloned.experiment_id,
                        experiment_name=expname_cloned,
                        allow_override=ALLOW_EXPERIMENT_OVERWRITE,
                    )
                )

        # close the channel


if __name__ == "__main__":
    # create logger

    # run the main function
    asyncio.run(main(sys.argv))

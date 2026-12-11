#################################################################
# File        : zenapi_tracks.py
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
from zen_api.acquisition.v1beta import (
    ExperimentServiceCloneRequest,
    ExperimentServiceLoadRequest,
    ExperimentServiceSaveRequest,
    ExperimentServiceStub,
)
from zen_api.lm.acquisition.v1 import (
    TrackServiceDeactivateChannelRequest,
    TrackServiceDeactivateTrackRequest,
    TrackServiceGetTrackInfoRequest,
    TrackServiceStub,
)
from zen_api_utils.experiment import show_track_info_LM
from zen_api_utils.misc import open_zen_channel, set_logging

from python_examples.shared.paths import CONFIG_DIR

# Get the directory where the current script is located
script_dir = Path(__file__).parent

# Resolve config.ini in the shared python_examples/config folder
config_path = CONFIG_DIR / "config.ini"

expname = "ZEN_API_Tracks_LSM"
expname_cloned = "ZEN_API_Tracks_LSM_cloned"
image_folder = Path(r"f:\Zen_Output\temp")
exp_folder = Path(r"f:\Documents\Carl Zeiss\ZEN\Documents\Experiment Setups")


logger = set_logging()


ALLOW_EXPERIMENT_OVERWRITE = False  # Explicit opt-in to replace a saved ZEN setup.


async def main(args):
    del args

    # get the gRPC channel and the metadata
    async with open_zen_channel(config_path) as (channel, metadata):
        # create the experiment service
        exp_service = ExperimentServiceStub(channel=channel, metadata=metadata)

        # get track service
        track_service = TrackServiceStub(channel=channel, metadata=metadata)

        # load experiment by its name without the *.czexp extension
        my_exp = await exp_service.load(
            ExperimentServiceLoadRequest(experiment_name=expname)
        )

        # get the information about the track parameters
        track_info = await track_service.get_track_info(
            TrackServiceGetTrackInfoRequest(experiment_id=my_exp.experiment_id)
        )

        # show the track parameters
        show_track_info_LM(track_info)

        # clone the experiment
        logger.info("Cloning Experiment ...")
        my_exp_cloned = await exp_service.clone(
            ExperimentServiceCloneRequest(experiment_id=my_exp.experiment_id)
        )

        await track_service.deactivate_track(
            TrackServiceDeactivateTrackRequest(
                experiment_id=my_exp_cloned.experiment_id, track_index=1
            )
        )

        await track_service.deactivate_track(
            TrackServiceDeactivateTrackRequest(
                experiment_id=my_exp_cloned.experiment_id, track_index=2
            )
        )

        await track_service.deactivate_channel(
            TrackServiceDeactivateChannelRequest(
                experiment_id=my_exp_cloned.experiment_id,
                track_index=2,
                channel_index=0,
            )
        )

        # check if such an experiment already exists and delete it
        # Save policy is enforced by ZEN; no local CZEXP is deleted.

        # save the cloned experiment using a defined name without the *.czexp extension
        logger.info("Saving Experiment ...")
        await exp_service.save(
            ExperimentServiceSaveRequest(
                allow_override=ALLOW_EXPERIMENT_OVERWRITE,
                experiment_id=my_exp_cloned.experiment_id,
                experiment_name=expname_cloned,
            )
        )

        # get the information about the tracks
        track_info = await track_service.get_track_info(
            TrackServiceGetTrackInfoRequest(experiment_id=my_exp_cloned.experiment_id)
        )

        # show the track parameters
        show_track_info_LM(track_info)

        # close the channel


if __name__ == "__main__":
    # create logger

    # run the main function
    asyncio.run(main(sys.argv))

#################################################################
# File        : zenapi_zstack.py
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
    ExperimentServiceGetImageOutputPathRequest,
    ExperimentServiceLoadRequest,
    ExperimentServiceRunExperimentRequest,
    ExperimentServiceStub,
)
from zen_api.lm.acquisition.v1 import (
    ZStackServiceGetZStackInfoRequest,
    ZStackServiceModifyZStackCenterRangeRequest,
    ZStackServiceModifyZStackFirstLastRequest,
    ZStackServiceStub,
)

# import the auto-generated python modules
from zen_api.lm.hardware.v2 import (
    FocusServiceGetPositionRequest,
    FocusServiceMoveToRequest,
    FocusServiceStub,
)
from zen_api_utils.experiment import (
    show_zstack_info_LM,
)
from zen_api_utils.misc import open_zen_channel, set_logging

from python_examples.shared.control import require_new_output, save_experiment_checked
from python_examples.shared.paths import CONFIG_DIR

# Get the directory where the current script is located
script_dir = Path(__file__).parent

# Resolve config.ini in the shared python_examples/config folder
config_path = CONFIG_DIR / "config.ini"

expname = "ZEN_API_ZStack"
expname_mod1 = "ZEN_API_ZStack_mod1"
expname_mod2 = "ZEN_API_ZStack_mod2"
czi_name_orig = "zstack_orig"
czi_name_mod1 = "zstack_mod1"
czi_name_mod2 = "zstack_mod2"
image_folder = Path(r"f:\Zen_Output\temp")
exp_folder = Path(r"f:\Documents\Carl Zeiss\ZEN\Documents\Experiment Setups")


logger = set_logging()


async def main(args):
    del args

    # get the gRPC channel and the metadata
    async with open_zen_channel(config_path) as (channel, metadata):
        # create the experiment service
        exp_service = ExperimentServiceStub(channel=channel, metadata=metadata)
        output = await exp_service.get_image_output_path(
            ExperimentServiceGetImageOutputPathRequest()
        )
        output_folder = Path(output.image_output_path)
        # Check the entire named-output batch before any focus movement.
        for name in (czi_name_orig, czi_name_mod1, czi_name_mod2):
            require_new_output(output_folder, name)

        # get stage service
        focus_service = FocusServiceStub(channel=channel, metadata=metadata)

        # get zstack_service
        zstack_service = ZStackServiceStub(channel=channel, metadata=metadata)

        # move z-drive to zero
        await focus_service.move_to(FocusServiceMoveToRequest(value=0.0))
        new_posZ = await focus_service.get_position(FocusServiceGetPositionRequest())
        logger.info(f"Initial Z-Drive: {np.round(new_posZ.value, 2)} [micron]")

        # load experiment by its name without the *.czexp extension
        my_exp = await exp_service.load(
            ExperimentServiceLoadRequest(experiment_name=expname)
        )

        # get the information about the stack
        zstack_info1 = await zstack_service.get_z_stack_info(
            ZStackServiceGetZStackInfoRequest(experiment_id=my_exp.experiment_id)
        )

        show_zstack_info_LM(zstack_info1)

        # execute experiment
        logger.info(f"Experiment Execution: {expname}")

        require_new_output(output_folder, czi_name_orig)

        await exp_service.run_experiment(
            ExperimentServiceRunExperimentRequest(
                experiment_id=my_exp.experiment_id, output_name=czi_name_orig
            )
        )

        # clone the original experiment
        logger.info("Cloning Experiment ...")
        my_exp_mod1 = await exp_service.clone(
            ExperimentServiceCloneRequest(experiment_id=my_exp.experiment_id)
        )

        # modify the z-stack center and range
        await zstack_service.modify_z_stack_center_range(
            ZStackServiceModifyZStackCenterRangeRequest(
                experiment_id=my_exp_mod1.experiment_id,
                center=123 * 1e-6,
                interval=5 * 1e-6,
                range=100 * 1e-6,
            )
        )

        # get the information about the mdoified stack
        zstack_info2 = await zstack_service.get_z_stack_info(
            ZStackServiceGetZStackInfoRequest(experiment_id=my_exp_mod1.experiment_id)
        )

        # show z-stack info
        show_zstack_info_LM(zstack_info2)

        # delete already existing CZI files with same name
        require_new_output(output_folder, czi_name_mod1)

        # run the modified experiment
        logger.info(f"Experiment Execution: {expname_mod1}")
        await exp_service.run_experiment(
            ExperimentServiceRunExperimentRequest(
                experiment_id=my_exp_mod1.experiment_id, output_name=czi_name_mod1
            )
        )

        # save the modified experiment to disk as an *.czexp file
        await save_experiment_checked(
            my_exp_mod1, exp_service, expname=expname_mod1, overwrite=False
        )

        # modify the experiment again
        await zstack_service.modify_z_stack_first_last(
            ZStackServiceModifyZStackFirstLastRequest(
                experiment_id=my_exp_mod1.experiment_id,
                first=10 * 1e-6,
                last=50 * 1e-6,
                interval=2 * 1e-6,
            )
        )

        zstack_info3 = await zstack_service.get_z_stack_info(
            ZStackServiceGetZStackInfoRequest(experiment_id=my_exp_mod1.experiment_id)
        )

        show_zstack_info_LM(zstack_info3)
        require_new_output(output_folder, czi_name_mod2)

        # execute experiment
        logger.info(f"Experiment Execution: {expname_mod2}")
        await exp_service.run_experiment(
            ExperimentServiceRunExperimentRequest(
                experiment_id=my_exp_mod1.experiment_id, output_name=czi_name_mod2
            )
        )

        await save_experiment_checked(
            my_exp_mod1, exp_service, expname=expname_mod2, overwrite=False
        )

        # close the channel


if __name__ == "__main__":
    # create logger

    # run the main function
    asyncio.run(main(sys.argv))

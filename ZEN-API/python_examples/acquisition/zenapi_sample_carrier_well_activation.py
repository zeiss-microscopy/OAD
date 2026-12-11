#################################################################
# File        : zenapi_sample__well_activation.py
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

from grpclib.exceptions import GRPCError

# import the auto-generated python modules
from zen_api.acquisition.v1beta import (
    ExperimentServiceCloneRequest,
    ExperimentServiceDeleteRequest,
    ExperimentServiceExportRequest,
    ExperimentServiceGetImageOutputPathRequest,
    ExperimentServiceLoadRequest,
    ExperimentServiceRunExperimentRequest,
    ExperimentServiceSaveRequest,
    ExperimentServiceStub,
)
from zen_api.lm.hardware.v1 import (
    SampleCarrierServiceActivateContainersRequest,
    SampleCarrierServiceDeactivateContainersRequest,
    SampleCarrierServiceGetConfiguredContainersRequest,
    SampleCarrierServiceGetInfoRequest,
    SampleCarrierServiceStub,
)
from zen_api_utils.experiment import get_configured_containernames
from zen_api_utils.extract_czexp_plan import extract_plan_xml
from zen_api_utils.misc import open_zen_channel, set_logging
from zen_api_utils.sample_carrier import WellPlate
from zen_api_utils.zen_tcpip import ZenCommands

from python_examples.shared.control import require_new_output
from python_examples.shared.paths import CONFIG_DIR
from zen_api_utils import zen_tcpip_commands

# Get the directory where the current script is located
script_dir = Path(__file__).parent

# Resolve config.ini in the shared python_examples/config folder
# config_path = CONFIG_DIR / "config.ini"
config_path = CONFIG_DIR / "my_config.ini"
expname: str = "ZEN_API_Well_Activation2"
exp_cloned_name: str = expname + "_Cloned"
czi_name: str = "zenapi_well_activation"
output_folder = r"f:\Zen_Output\temp"
overwrite = True


logger = set_logging()


ALLOW_EXPERIMENT_OVERWRITE = False  # Explicit opt-in to replace a saved ZEN setup.

DELETE_SAVED_CLONE = False  # Opt in only for a saved setup you intend to delete.


async def main(args):
    del args

    # get the gRPC channel and the metadata
    async with open_zen_channel(config_path) as (channel, metadata):
        # get the sample carrier and experiment service
        sample_carrier_service = SampleCarrierServiceStub(
            channel=channel, metadata=metadata
        )
        exp_service = ExperimentServiceStub(channel=channel, metadata=metadata)
        sample_carrier_info = await sample_carrier_service.get_info(
            SampleCarrierServiceGetInfoRequest()
        )
        WellPlate(sample_carrier_info.rows, sample_carrier_info.columns)

        # show output path for images
        save_path = await exp_service.get_image_output_path(
            ExperimentServiceGetImageOutputPathRequest()
        )
        logger.info("Saving Location for CZI Images:" + save_path.image_output_path)

        require_new_output(save_path.image_output_path, czi_name)

        try:
            # load experiment by its name without the *.czexp extension
            exp = await exp_service.load(
                ExperimentServiceLoadRequest(experiment_name=expname)
            )
            logger.info(f"ExperimentName: {expname} Reference Id: {exp.experiment_id}")

            # export the loaded experiment and extract its acquisition plan
            exp_xml = await exp_service.export(
                ExperimentServiceExportRequest(experiment_id=exp.experiment_id)
            )
            plan = extract_plan_xml(exp_xml.xml, expname)
            for block in plan["acquisition_blocks"]:
                logger.info(
                    f"Acquisition Block {block['block_index']} Dimensions: {block['dimensions']}"
                )
                logger.info(
                    f"Channels: {[channel['name'] for channel in block['channels']]}"
                )
                logger.info(
                    f"Wells: {block['well_count']}, Positions: {block['position_count']}, "
                    f"Planned CZI files: {block['planned_czi_count']}"
                )
                for position in block["positions"]:
                    logger.info(
                        f"Position: {position['position_name']} Well: {position['well_id']} "
                        f"Stage: {position['stage_position']}"
                    )
                for output in block["planned_outputs"]:
                    logger.info(
                        f"Planned output: {output['suggested_filename']} "
                        f"Dimensions: {output['dimensions']} Wells: {output['well_ids']}"
                    )

            # clone the experiment
            try:
                if DELETE_SAVED_CLONE:
                    await exp_service.delete(
                        ExperimentServiceDeleteRequest(experiment_name=exp_cloned_name)
                    )
            except Exception as e:
                logger.warning(
                    f"Could not delete cloned experiment: {e}. Maybe it does not exist."
                )

            logger.info("Cloning Experiment ...")
            exp_cloned = await exp_service.clone(
                ExperimentServiceCloneRequest(experiment_id=exp.experiment_id)
            )
            logger.info(
                f"Cloned ExperimentName: {expname} Reference Id: {exp_cloned.experiment_id}"
            )

            # get "configured" containers
            configured_containers = (
                await sample_carrier_service.get_configured_containers(
                    SampleCarrierServiceGetConfiguredContainersRequest(
                        experiment_id=exp_cloned.experiment_id
                    )
                )
            )

            # check if there any configure containers or if ths list is empty
            if not configured_containers.configured_containers:
                logger.warning("No configured containers found.")

                # stop script run
                return

            for container in configured_containers.configured_containers:
                logger.info(
                    f"Configured Container: {container.container_name}, is_activated {container.is_activated}"
                )

            # get the names of all configured containers as a list of strings
            configured_containers_ids = await get_configured_containernames(
                sample_carrier_service=sample_carrier_service,
                experiment_id=exp_cloned.experiment_id,
            )
            logger.info(f"Configured Containers: {configured_containers_ids}")

            try:
                # deactivate all configured wells
                logger.info(
                    f"Deactivating all configured containers: {configured_containers_ids}"
                )
                await sample_carrier_service.deactivate_containers(
                    SampleCarrierServiceDeactivateContainersRequest(
                        experiment_id=exp_cloned.experiment_id,
                        container_names=configured_containers_ids,
                    )
                )
            except Exception as e:
                logger.error(f"Error deactivating all configure containers: {e}")

            # get "configured" containers
            configured_containers = (
                await sample_carrier_service.get_configured_containers(
                    SampleCarrierServiceGetConfiguredContainersRequest(
                        experiment_id=exp_cloned.experiment_id
                    )
                )
            )
            for container in configured_containers.configured_containers:
                logger.info(
                    f"Configured Container: {container.container_name}, is_activated {container.is_activated}"
                )

            try:
                # create a list of containers to be activated
                containers_to_activate = [
                    configured_containers.configured_containers[0].container_name,
                    configured_containers.configured_containers[1].container_name,
                ]

                # do some modifications of the experiment
                await sample_carrier_service.activate_containers(
                    SampleCarrierServiceActivateContainersRequest(
                        experiment_id=exp_cloned.experiment_id,
                        container_names=containers_to_activate,
                    )
                )
                logger.info(f"Activated Container: {containers_to_activate}")
            except Exception as e:
                logger.error(
                    f"Error activating container {containers_to_activate}: {e}"
                )

            # save the cloned experiment using a defined name without the *.czexp extension
            logger.info("Saving Cloned Experiment ...")
            await exp_service.save(
                ExperimentServiceSaveRequest(
                    allow_override=ALLOW_EXPERIMENT_OVERWRITE,
                    experiment_id=exp_cloned.experiment_id,
                    experiment_name=exp_cloned_name,
                )
            )

            # execute experiment
            logger.info("Starting Experiment Execution ...")
            exp_result = await exp_service.run_experiment(
                ExperimentServiceRunExperimentRequest(
                    experiment_id=exp_cloned.experiment_id, output_name=czi_name
                )
            )

            # get the location of the CZI file that was saved to disk
            save_path = Path(save_path.image_output_path) / (
                exp_result.output_name + ".czi"
            )
            logger.info("Saving Location Experiment Run: " + str(save_path))

            # close the channel

            # open the image in ZEN (for demo purposes) using TCP-IP
            commandlist = zen_tcpip_commands.add_image(str(save_path))
            my_commands = ZenCommands(commandlist)
            my_commands.execute()

        except GRPCError as e:
            logger.error(f"gRPC error occurred: {e}")
            # close the channel


if __name__ == "__main__":
    # create logger

    # Existing outputs are checked against the actual server output folder in main.

    # run the main function
    asyncio.run(main(sys.argv))

#################################################################
# File        : zenapi_experiment_status.py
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

from matplotlib import pyplot as plt
from pylibCZIrw import czi as pyczi

# import the auto-generated python modules
from zen_api.acquisition.v1beta import (
    ExperimentServiceGetImageOutputPathRequest,
    ExperimentServiceLoadRequest,
    ExperimentServiceRegisterOnStatusChangedRequest,
    ExperimentServiceStartExperimentRequest,
    ExperimentServiceStub,
)
from zen_api_utils.experiment import stop_experiment
from zen_api_utils.misc import open_zen_channel, set_logging

from python_examples.shared.paths import CONFIG_DIR

czi_name = "test_czi"
# exp_folder = Path(r"f:\Documents\Carl Zeiss\ZENCore\Documents\Experiment Setups")
exp_folder = Path(r"f:\Documents\Carl Zeiss\ZEN\Documents\Experiment Setups")
my_experiment = "ZEN_API_Test_w96_1024x1024_CH=2"
# image_folder = Path(r"f:\AppData_TEMP\Temp\Zeiss\ZENCore\SavingPath\temp")
image_folder = Path(r"f:\Zen_Output\temp")
overwrite = False
open_czi = True

# Get the directory where the current script is located
script_dir = Path(__file__).parent

# Resolve config.ini in the shared python_examples/config folder
config_path = CONFIG_DIR / "config.ini"


logger = set_logging()


async def main(args):
    del args
    # get the gRPC channel and the metadata
    async with open_zen_channel(config_path) as (channel, metadata):
        # create the experiment service
        exp_service = ExperimentServiceStub(channel=channel, metadata=metadata)

        # load experiment by its name without the *.czexp extension
        my_exp = await exp_service.load(
            ExperimentServiceLoadRequest(experiment_name=my_experiment)
        )
        logger.info(
            f"ExperimentName: {my_experiment} Reference Id: {my_exp.experiment_id}"
        )

        # show output path for images
        save_path = await exp_service.get_image_output_path(
            ExperimentServiceGetImageOutputPathRequest()
        )
        logger.info(f"Saving Location for CZI Images: {save_path.image_output_path}")

        output_path = Path(save_path.image_output_path) / (czi_name + ".czi")
        if output_path.exists():
            raise FileExistsError(
                f"Output exists: {output_path}; choose a new czi_name"
            )

        api_method = None
        try:
            # start the actual experiment
            exp_result = await exp_service.start_experiment(
                ExperimentServiceStartExperimentRequest(
                    experiment_id=my_exp.experiment_id, output_name=czi_name
                )
            )

            # define api method for the "observable"
            api_method = exp_service.register_on_status_changed(
                ExperimentServiceRegisterOnStatusChangedRequest(my_exp.experiment_id)
            )

            while True:
                # stream is closed after 30 seconds of inactivity
                response = await asyncio.wait_for(api_method.__anext__(), timeout=30)

                # stop observing if the experiment has stopped
                if (
                    not response.status.is_experiment_running
                    and not response.status.is_acquisition_running
                ):
                    break

                logger.info(
                    f"Exp. running: {response.status.is_experiment_running} "
                    + f"Acq. running: {response.status.is_acquisition_running} "
                    + f"Scenes Index: {response.status.scenes_index} "
                    + f"Tiles Index: {response.status.tiles_index} "
                    + f"Time Index: {response.status.time_points_index} "
                    + f"Channel Index: {response.status.channels_index} "
                    + f"ZPlane Index: {response.status.zstack_slices_index} "
                    + f"Images Acq-Index: {response.status.images_acquired_index}"
                )

        except BaseException as exc:
            # Observation failure is not acquisition completion. Stop only the
            # explicitly owned experiment, preserve the failure, and never open its CZI.
            try:
                await asyncio.wait_for(
                    stop_experiment(exp_service, my_exp.experiment_id, wait_s=5),
                    timeout=10,
                )
            except Exception as cleanup_error:
                logger.warning(f"Owned acquisition stop failed: {cleanup_error}")
            if isinstance(exc, asyncio.CancelledError):
                raise
            raise RuntimeError("Acquisition completion could not be confirmed") from exc
        finally:
            if api_method is not None and hasattr(api_method, "aclose"):
                try:
                    await api_method.aclose()
                except Exception as cleanup_error:
                    logger.warning(f"Status observer cleanup failed: {cleanup_error}")

        # close the channel

    if open_czi:
        czi_fullpath = str(
            Path(save_path.image_output_path) / (exp_result.output_name + ".czi")
        )

        with pyczi.open_czi(czi_fullpath) as czidoc:
            # read a 2d image plane
            t = 0
            c = 0
            s = 0
            z = 0

            # read the actual pixel data
            img2d = czidoc.read(plane={"C": c, "T": t, "Z": z}, scene=s)
            logger.info(f"Shape of 2D plane: {img2d.shape}")

            # get the total size of all existing dimension for this CZI image
            total_bounding_box = czidoc.total_bounding_box
            logger.info(f"Total BBox: {total_bounding_box}")

        # show the 2D image plane
        logger.info("Displaying CZI image data ...")
        _, ax = plt.subplots(1, 1, figsize=(12, 8))
        ax.imshow(img2d[..., 0], cmap=plt.get_cmap("inferno"), vmin=100, vmax=5000)
        ax.set_title(f"{czi_fullpath}: S={s} T={t} C={c} Z={z}")
        plt.show()


if __name__ == "__main__":
    # create logger

    asyncio.run(main(sys.argv))

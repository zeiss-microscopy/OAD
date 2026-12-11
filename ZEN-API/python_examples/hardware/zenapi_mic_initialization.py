# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio

from grpclib import GRPCError
from grpclib.const import Status

# import the auto-generated python modules
from zen_api_utils.compatibility import api_capabilities
from zen_api_utils.misc import open_zen_channel, set_logging

from python_examples.shared.paths import CONFIG_DIR

# Get the directory where the current script is located
script_dir = Path(__file__).parent

# Resolve config.ini in the shared python_examples/config folder
# config_path = CONFIG_DIR / "config.ini"
config_path = CONFIG_DIR / "my_config.ini"


logger = set_logging()


async def main(args):
    # Historical RPC tour: prefer zenapi_mic_initialization_improved.py.
    with api_capabilities(
        "Historical initialization example; use zenapi_mic_initialization_improved.py"
    ):
        from zen_api.lm.hardware.v1 import (
            MicroscopeServiceGetFocusStateRequest,
            MicroscopeServiceGetFocusStateResponse,
            MicroscopeServiceGetStageStateRequest,
            MicroscopeServiceGetStageStateResponse,
            MicroscopeServiceGetStateRequest,
            MicroscopeServiceGetStateResponse,
            MicroscopeServiceStartInitializationRequest,
            MicroscopeServiceStub,
        )
    del args

    # get the gRPC channel and the metadata
    async with open_zen_channel(config_path) as (channel, metadata):
        # get services
        microscope_service = MicroscopeServiceStub(channel=channel, metadata=metadata)

        # check if microscope is already initialized
        mic_state_response: MicroscopeServiceGetStateResponse = (
            await microscope_service.get_state(MicroscopeServiceGetStateRequest())
        )

        if mic_state_response.is_initialized:
            logger.info("Microscope is already initialized.")

            # check if focus is already calibrated
            try:
                focus_state_response: MicroscopeServiceGetFocusStateResponse = (
                    await microscope_service.get_focus_state(
                        MicroscopeServiceGetFocusStateRequest()
                    )
                )
            except GRPCError as exc:
                if exc.status != Status.FAILED_PRECONDITION:
                    raise
                logger.warning(
                    f"Focus calibration state is unavailable on this microscope: {exc}"
                )
            else:
                if focus_state_response.is_calibrated:
                    logger.info("Focus is already calibrated.")
                else:
                    logger.warning("Focus is not calibrated.")

            try:
                stage_state_response: MicroscopeServiceGetStageStateResponse = (
                    await microscope_service.get_stage_state(
                        MicroscopeServiceGetStageStateRequest()
                    )
                )
            except GRPCError as exc:
                if exc.status != Status.FAILED_PRECONDITION:
                    raise
                logger.warning(
                    f"Stage calibration state is unavailable on this microscope: {exc}"
                )
            else:
                if stage_state_response.is_calibrated:
                    logger.info("Stage is already calibrated.")
                else:
                    logger.warning("Stage is not calibrated.")

            return

        logger.info("Microscope is not initialized. Starting initialization...")
        init_response = await microscope_service.start_initialization(
            MicroscopeServiceStartInitializationRequest()
        )
        logger.info(f"Microscope initialization started: {init_response}")


if __name__ == "__main__":
    # create logger

    # run the main function
    asyncio.run(main(sys.argv))

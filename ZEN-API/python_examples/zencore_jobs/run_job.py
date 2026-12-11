# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow direct execution from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio

from zen_api.workflows.v1beta import (
    JobResourcesServiceStub,
)
from zen_api.workflows.v3beta import WorkflowServiceStub

# from Connection import Connection
from zen_api_utils.misc import open_zen_channel, set_logging
from zen_api_utils.workflow import run_job

from python_examples.shared.paths import CONFIG_DIR

#########################
#
# ZEN core job are typically stored here: C:\ProgramData\Carl Zeiss\ZENCore\UserArchive\Templates
#
# ZEN core must run in ZEN API mode !!!
#
#########################


logger = set_logging()


async def main():
    job_template_name = "ZEN-API Job"
    result_path = r"C:\Temp\job_result"

    # job parameters to be modified. Set to None or leave out to run job w/o modification
    params = {"res_image_processing_sigma_x": 50, "res_image_processing_sigma_y": 1}

    # get the gRPC channel and the metadata
    async with open_zen_channel(CONFIG_DIR / "config.ini") as (channel, metadata):
        workflow_service = WorkflowServiceStub(channel=channel, metadata=metadata)
        job_resources_service = JobResourcesServiceStub(
            channel=channel, metadata=metadata
        )

        run_job_task = run_job(
            workflow_service,
            job_template_name,
            job_resources_service,  # optional parameter
            parameters=params,  # optional parameter
            result_path=result_path,  # optional parameter
            verbose=True,  # optional parameter
        )

        # monitor_status_task = monitor_status(workflow_service)
        # await asyncio.gather(monitor_status_task, run_job_task)

        # short version without monitoring
        await asyncio.gather(run_job_task)


if __name__ == "__main__":
    asyncio.run(main())

# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow direct execution from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asyncio

from zen_api.workflows.v3beta import (
    WorkflowServiceLoadJobTemplateRequest,
    WorkflowServiceStartJobRequest,
    WorkflowServiceStub,
    WorkflowServiceWaitJobRequest,
)
from zen_api_utils.misc import open_zen_channel, set_logging
from zen_api_utils.workflow import (
    get_status,
    is_job_running,
    is_job_template_loaded,
    monitor_status,
)

from python_examples.shared.control import run_with_status
from python_examples.shared.paths import CONFIG_DIR

logger = set_logging()


async def start_job(
    workflow_service: WorkflowServiceStub,
    job_template_name: str,
    result_path: str = "",
) -> None:
    # Initial status
    status = await get_status(workflow_service)
    logger.info(f"Initial status: {status}")

    # Load template to sandbox
    loaded = await is_job_template_loaded(workflow_service)
    logger.info(f"Is job template loaded: {loaded}")

    if not result_path:
        logger.info(f"Loading job template: {job_template_name}")
    else:
        logger.info(f'Loading job template "{job_template_name}" with result path "{result_path}"')
    request = WorkflowServiceLoadJobTemplateRequest(job_template_name, result_path)
    await workflow_service.load_job_template(request)

    loaded = await is_job_template_loaded(workflow_service)
    logger.info(f"Is job template loaded: {loaded}")

    status = await get_status(workflow_service)
    logger.info(f"Status after loading the job template: {status}")

    # Run job
    running = await is_job_running(workflow_service)
    logger.info(f"Is job running: {running}")

    logger.info("Starting loaded job template...")
    request = WorkflowServiceStartJobRequest()
    await workflow_service.start_job(request)
    logger.info("Job started")

    loaded = await is_job_template_loaded(workflow_service)
    logger.info(f"Is job template loaded: {loaded}")

    running = await is_job_running(workflow_service)
    logger.info(f"Is job running: {running}")

    status = await get_status(workflow_service)
    logger.info(f"Status after running the loaded job template: {status}")

    # Wait for the job to finish
    logger.info("Waiting for job to finish...")
    request = WorkflowServiceWaitJobRequest()
    await workflow_service.wait_job(request)

    loaded = await is_job_template_loaded(workflow_service)
    logger.info(f"Is job template loaded: {loaded}")

    running = await is_job_running(workflow_service)
    logger.info(f"Is job running: {running}")

    status = await get_status(workflow_service)
    logger.info(f"Status after waiting for the job to finish: {status}")


async def main():
    job_template_name = "ZEN-API Job"
    result_path = r"C:\Temp\job_result"

    # get the gRPC channel and the metadata
    async with open_zen_channel(CONFIG_DIR / "my_config.ini") as (channel, metadata):
        workflow_service = WorkflowServiceStub(channel=channel, metadata=metadata)

        # use the archive
        start_job_task = start_job(workflow_service, job_template_name)
        monitor_status_task = monitor_status(workflow_service)
        await run_with_status(start_job_task, monitor_status_task)

        # use a custom folder
        start_job_task = start_job(workflow_service, job_template_name, result_path)
        monitor_status_task = monitor_status(workflow_service)
        await run_with_status(start_job_task, monitor_status_task)


if __name__ == "__main__":
    asyncio.run(main())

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
    WorkflowServiceStopJobRequest,
    WorkflowServiceStub,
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


async def run_job(
    workflow_service: WorkflowServiceStub, job_template_name: str
) -> None:
    # Initial status
    status = await get_status(workflow_service)
    logger.info(f"Initial status: {status}")

    # Load template to sandbox
    loaded = await is_job_template_loaded(workflow_service)
    logger.info(f"Is job template loaded: {loaded}")

    logger.info(f"Loading job template: {job_template_name}")
    request = WorkflowServiceLoadJobTemplateRequest(job_template_name)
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

    logger.info("Stopping loaded job template...")
    request = WorkflowServiceStopJobRequest()
    await workflow_service.stop_job(request)
    logger.info("Job stopped")

    loaded = await is_job_template_loaded(workflow_service)
    logger.info(f"Is job template loaded: {loaded}")

    running = await is_job_running(workflow_service)
    logger.info(f"Is job running: {running}")

    status = await get_status(workflow_service)
    logger.info(f"Status after waiting for the job to stop: {status}")


async def main():
    job_template_name = "ZEN-API Job"

    # get the gRPC channel and the metadata
    async with open_zen_channel(CONFIG_DIR / "config.ini") as (channel, metadata):
        workflow_service = WorkflowServiceStub(channel=channel, metadata=metadata)

        run_job_task = run_job(workflow_service, job_template_name)
        monitor_status_task = monitor_status(workflow_service)
        await run_with_status(run_job_task, monitor_status_task)


if __name__ == "__main__":
    asyncio.run(main())
